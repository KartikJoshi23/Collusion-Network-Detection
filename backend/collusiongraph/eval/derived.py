"""Derived numbers the paper quotes, computed from stored artifacts.

Every number in the paper comes from a committed config, and nothing is
computed by hand. This module covers the few derived quantities:
a Wilson score interval for a proportion (the copilot's grounding rate),
differences and ratios of stored values (for example, a difference of
multi-seed means or a lift over prevalence), AUC-PR over a window of time
steps pooled from stored score files (the pre/post-step-43 table),
the effect of breaking risk-score ties by stored rank on a queue's
precision (the protocol table of the article), the precision of nodes and of
groups under the same treatment of unlabeled items, common classification
metrics over the stored seeds of a model, the degrees of the two classes, and a
Holm correction over stored p values.

An input is either a literal number or a reference ``{file, key}``. ``key``
is a dotted path into the JSON file; integer segments index lists.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import polars as pl
from sklearn.metrics import precision_recall_fscore_support, roc_auc_score

from collusiongraph.schema import GraphStore

from .alert_unit import apply_hit_rule
from .metrics import alert_queue_metrics, auc_pr, confirmed_node_vectors, precision_at_k
from .report import load_config


def window_auc_pr(spec: dict[str, Any]) -> dict[str, Any]:
    """AUC-PR over the confirmed nodes whose time step lies in ``[lo, hi]``,
    one value per seed's score file, with mean ± std (ddof=1) over seeds."""
    store = GraphStore(spec.get("store_root", "data/interim"))
    nodes = store.read(spec["dataset"], "nodes").select("node_id", "time_first_seen")
    labels = store.read(spec["dataset"], "labels")
    lo, hi = int(spec["steps"][0]), int(spec["steps"][1])
    in_window = nodes.filter(pl.col("time_first_seen").is_between(lo, hi))["node_id"]
    seeds = spec.get("seeds")
    templates = (
        [str(spec["scores"])]
        if seeds is None
        else [str(spec["scores"]).format(seed=s) for s in seeds]
    )
    values: list[float] = []
    prevalence = float("nan")
    n_confirmed = 0
    for path in templates:
        frame = pl.read_parquet(path).filter(pl.col("node_id").is_in(in_window.implode()))
        y, s = confirmed_node_vectors(frame, labels)
        point = auc_pr(y, s)
        values.append(point["auc_pr"])
        prevalence, n_confirmed = point["prevalence_baseline"], int(y.size)
    return {
        "op": "window_auc_pr",
        "steps": [lo, hi],
        "auc_pr_per_seed": values,
        "auc_pr_mean": float(np.mean(values)),
        "auc_pr_std": float(np.std(values, ddof=1)) if len(values) > 1 else 0.0,
        "prevalence": prevalence,
        "n_confirmed": n_confirmed,
    }


def classification_metrics(spec: dict[str, Any]) -> dict[str, Any]:
    """ROC-AUC, AUC-PR, and the precision, recall and F1 of the illicit class at a
    fixed threshold, over the confirmed nodes of each seed's score file, with
    mean ± std (ddof=1) over seeds. ``scores`` is a template with ``{seed}`` or a
    list of files, one per seed. ``budgets`` adds the tie-aware precision among
    the k highest scores."""
    labels = GraphStore(spec.get("store_root", "data/interim")).read(spec["dataset"], "labels")
    threshold = float(spec.get("threshold", 0.5))
    budgets = [int(k) for k in spec.get("budgets", [])]
    scores = spec["scores"]
    paths = (
        [str(p) for p in scores]
        if isinstance(scores, list)
        else [str(scores).format(seed=s) for s in spec["seeds"]]
    )
    rows: list[dict[str, float]] = []
    for path in paths:
        y, s = confirmed_node_vectors(pl.read_parquet(path), labels)
        precision, recall, f1, _ = precision_recall_fscore_support(
            y, s >= threshold, average="binary", zero_division=0.0
        )
        rows.append(
            {
                "roc_auc": float(roc_auc_score(y, s)),
                "auc_pr": auc_pr(y, s)["auc_pr"],
                "precision": float(precision),
                "recall": float(recall),
                "f1": float(f1),
                **{f"precision@{k}": precision_at_k(y, s, k) for k in budgets},
            }
        )
    out: dict[str, Any] = {
        "op": "classification_metrics",
        "threshold": threshold,
        "n_seeds": len(rows),
        "n_confirmed": int(y.size),
    }
    for key in rows[0]:
        values = [r[key] for r in rows]
        out[f"{key}_mean"] = float(np.mean(values))
        out[f"{key}_std"] = float(np.std(values, ddof=1)) if len(values) > 1 else 0.0
    return out


def degree_by_label(spec: dict[str, Any]) -> dict[str, Any]:
    """Mean in-degree and out-degree of the confirmed illicit and licit nodes
    whose time step lies in ``[lo, hi]``, and the ROC-AUC of each degree as a
    score for the illicit class. A node's degree counts its edges in the whole
    graph."""
    store = GraphStore(spec.get("store_root", "data/interim"))
    lo, hi = int(spec["steps"][0]), int(spec["steps"][1])
    labels = store.read(spec["dataset"], "labels").select("node_id", "label")
    edges = store.read(spec["dataset"], "edges")
    window = (
        store.read(spec["dataset"], "nodes")
        .filter(pl.col("time_first_seen").is_between(lo, hi))
        .select("node_id")
        .join(labels, on="node_id")
        .filter(pl.col("label").is_in(["illicit", "licit"]))
    )
    illicit = pl.col("label") == "illicit"
    out: dict[str, Any] = {
        "op": "degree_by_label",
        "steps": [lo, hi],
        "n_illicit": window.filter(illicit).height,
        "n_licit": window.filter(~illicit).height,
    }
    for name, side in (("in", "dst"), ("out", "src")):
        counts = edges.group_by(side).agg(pl.len().alias("degree"))
        frame = window.join(counts, left_on="node_id", right_on=side, how="left").with_columns(
            pl.col("degree").fill_null(0)
        )
        out[f"{name}_degree"] = {
            "illicit_mean": float(frame.filter(illicit)["degree"].to_numpy().mean()),
            "licit_mean": float(frame.filter(~illicit)["degree"].to_numpy().mean()),
            "roc_auc": float(
                roc_auc_score(frame.select(illicit).to_series().to_numpy(), frame["degree"])
            ),
        }
    return out


def holm_adjusted(p_values: list[float]) -> list[float]:
    """Holm step-down adjusted p values, in the order of the input."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted = [0.0] * len(p_values)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def holm(spec: dict[str, Any]) -> dict[str, Any]:
    """Holm correction over stored p values. Each entry of ``p_values`` is a
    ``{file, key}`` reference; a key that points to a list or a mapping of records
    takes ``field`` from each of them."""
    values: list[float] = []
    for ref in spec["p_values"]:
        node: Any = json.loads(Path(ref["file"]).read_text(encoding="utf-8"))
        for part in str(ref["key"]).split("."):
            node = node[int(part)] if isinstance(node, list) else node[part]
        if "field" in ref:
            records = node.values() if isinstance(node, dict) else node
            values += [float(r[ref["field"]]) for r in records]
        else:
            values.append(float(node))
    adjusted = holm_adjusted(values)
    return {
        "op": "holm",
        "n_tests": len(values),
        "max_p": max(values),
        "max_adjusted_p": max(adjusted),
    }


def queue_tie_effect(spec: dict[str, Any]) -> dict[str, Any]:
    """Precision at each budget of one stored queue, with tied risk scores
    broken by the stored rank (which falls back to the community id) and with
    the tie-aware expectation that the paper reports."""
    alerts = pl.read_parquet(spec["alerts"])
    labels = pl.read_parquet(spec["labels"])
    labeled = apply_hit_rule(alerts, labels).sort("rank")
    budgets = {}
    for k in [int(b) for b in spec["budgets"]]:
        budgets[f"@{k}"] = {
            "by_rank": float(
                labeled.head(k).select(pl.col("is_hit").cast(pl.Float64).mean()).item()
            ),
            "tie_aware": alert_queue_metrics(labeled, [k])[f"@{k}"]["precision"],
        }
    top = labeled["risk_score"].max()
    return {
        "op": "queue_tie_effect",
        "n_alerts": labeled.height,
        "n_tied_at_top": labeled.filter(pl.col("risk_score") == top).height,
        "budgets": budgets,
    }


def unit_precision(spec: dict[str, Any]) -> dict[str, Any]:
    """Tie-aware precision at each budget for single nodes and for the groups of
    the queue that is built from the same scores, with mean ± std (ddof=1) over
    seeds.

    The usual node metric leaves unlabeled nodes out, whereas the queue counts a
    group without a labeled member as a miss. The two numbers therefore differ in
    the unit and in the treatment of unlabeled items. This function reports both
    units under both treatments: ``nodes_labeled`` and ``groups_labeled`` leave
    unlabeled items out, ``nodes_all`` and ``groups_all`` count them as misses.
    ``groups_all`` is the precision of the queue. ``nodes_labeled_share`` and
    ``groups_labeled_share`` are the expected shares of labeled nodes, and of groups
    with a labeled member, among the first k.

    ``scores``, ``alerts`` and ``labels`` are path templates with ``{seed}``;
    ``labels`` holds every node of the scored window, also the unlabeled ones."""
    budgets = [int(k) for k in spec["budgets"]]
    rows: list[dict[str, float]] = []
    counts: list[dict[str, int]] = []
    for seed in spec["seeds"]:
        labels = pl.read_parquet(str(spec["labels"]).format(seed=seed)).select("node_id", "label")
        scores = pl.read_parquet(str(spec["scores"]).format(seed=seed)).join(
            labels, on="node_id", how="inner"
        )
        node_hit = (scores["label"] == "illicit").cast(pl.Int8).to_numpy()
        node_known = scores["label"].is_in(["illicit", "licit"]).to_numpy()
        node_score = scores["score"].to_numpy()
        groups = apply_hit_rule(pl.read_parquet(str(spec["alerts"]).format(seed=seed)), labels)
        group_hit = groups["is_hit"].cast(pl.Int8).to_numpy()
        group_known = (groups["n_confirmed_members"] > 0).to_numpy()
        group_score = groups["risk_score"].to_numpy()
        row: dict[str, float] = {}
        for k in budgets:
            row[f"nodes_labeled@{k}"] = precision_at_k(
                node_hit[node_known], node_score[node_known], k
            )
            row[f"nodes_all@{k}"] = precision_at_k(node_hit, node_score, k)
            row[f"nodes_labeled_share@{k}"] = precision_at_k(
                node_known.astype(np.int8), node_score, k
            )
            row[f"groups_labeled@{k}"] = precision_at_k(
                group_hit[group_known], group_score[group_known], k
            )
            row[f"groups_all@{k}"] = precision_at_k(group_hit, group_score, k)
            row[f"groups_labeled_share@{k}"] = precision_at_k(
                group_known.astype(np.int8), group_score, k
            )
        rows.append(row)
        counts.append(
            {
                "n_nodes": len(node_hit),
                "n_nodes_labeled": int(node_known.sum()),
                "n_groups": len(group_hit),
                "n_groups_labeled": int(group_known.sum()),
                "n_groups_hit": int(group_hit.sum()),
            }
        )
    if any(c != counts[0] for c in counts):
        raise ValueError(f"the seeds do not score the same nodes and groups: {counts}")
    out: dict[str, Any] = {"op": "unit_precision", "n_seeds": len(rows), **counts[0]}
    for key in rows[0]:
        values = [r[key] for r in rows]
        out[f"{key}_mean"] = float(np.mean(values))
        out[f"{key}_std"] = float(np.std(values, ddof=1)) if len(values) > 1 else 0.0
    return out


def lookup(ref: Any) -> float:
    """Resolve a literal or a ``{file, key}`` reference to a float."""
    if isinstance(ref, (int, float)):
        return float(ref)
    node: Any = json.loads(Path(ref["file"]).read_text(encoding="utf-8"))
    for part in str(ref["key"]).split("."):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return float(node)


def wilson_interval(successes: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n <= 0 or not 0 <= successes <= n:
        raise ValueError(f"need 0 <= successes <= n and n > 0 (got {successes}/{n})")
    z = NormalDist().inv_cdf(1.0 - alpha / 2.0)
    p = successes / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    return centre - half, centre + half


def compute_item(spec: dict[str, Any]) -> dict[str, Any]:
    op = spec["op"]
    if op == "wilson":
        n = round(lookup(spec["n"]))
        if "successes" in spec:
            k = round(lookup(spec["successes"]))
        else:
            k = round(lookup(spec["rate"]) * n)
        alpha = float(spec.get("alpha", 0.05))
        lo, hi = wilson_interval(k, n, alpha)
        return {"op": op, "successes": k, "n": n, "proportion": k / n, "ci_low": lo, "ci_high": hi}
    if op in ("difference", "ratio"):
        a, b = lookup(spec["a"]), lookup(spec["b"])
        value = a - b if op == "difference" else a / b
        return {"op": op, "a": a, "b": b, "value": value}
    if op == "window_auc_pr":
        return window_auc_pr(spec)
    if op == "queue_tie_effect":
        return queue_tie_effect(spec)
    if op == "unit_precision":
        return unit_precision(spec)
    if op == "classification_metrics":
        return classification_metrics(spec)
    if op == "degree_by_label":
        return degree_by_label(spec)
    if op == "holm":
        return holm(spec)
    raise ValueError(
        f"unknown op {op!r} (expected wilson, difference, ratio, window_auc_pr, "
        "queue_tie_effect, unit_precision, classification_metrics, degree_by_label or holm)"
    )


def run_derived_numbers(config: dict[str, Any] | str | Path) -> dict[str, Any]:
    cfg = load_config(config)
    if not cfg.get("derived_numbers"):
        raise ValueError("run_derived_numbers expects a config with derived_numbers: true")
    report = {
        "kind": "derived_numbers",
        "items": {name: compute_item(spec) for name, spec in cfg["items"].items()},
    }
    out_dir = Path(cfg["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "derived_numbers.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report
