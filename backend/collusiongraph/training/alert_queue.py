"""End-to-end alert queue (§7 step 13 → M2): scores → calibration → Leiden →
roll-up → alerts → alert-level metrics.

Operational framing: the queue covers the TEST window (the batch an
investigator would triage) — communities are detected on the test-period
subgraph, member scores are isotonic-calibrated on the validation pool, and
the harness evaluates the deduplicated queue against test-window labels only
(coverage denominators match the queue's scope; train-period history is not
this queue's job).
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

import polars as pl

from collusiongraph.artifacts.alert_store import build_alerts
from collusiongraph.eval import DEFAULT_MAX_MEMBERS, apply_hit_rule, load_config, run_eval
from collusiongraph.models.rollup import community_scores, isotonic_calibrator, leiden_communities
from collusiongraph.schema import GraphStore, Label

from .labels import load_label_history, resolve_train_labels

_TIME = "time_first_seen"


def queue_reach(
    alerts: pl.DataFrame, labels: pl.DataFrame, hit_cfg: dict[str, Any]
) -> dict[str, Any]:
    """What the whole queue can deliver under any ranking.

    ``n_hits`` is the number of alerts that count as a hit, and ``share`` the part of
    the window's confirmed illicit nodes that belong to some alert. Nodes in a group
    above the size cap, and nodes outside every group, are out of reach. A budget
    above ``n_hits`` therefore cannot have a precision of one.
    """
    hits = apply_hit_rule(
        alerts,
        labels,
        min_confirmed=hit_cfg.get("min_confirmed", 1),
        min_fraction=hit_cfg.get("min_fraction"),
    )["is_hit"]
    illicit = labels.filter(pl.col("label") == Label.ILLICIT.value)["node_id"]
    members = alerts["member_node_ids"].explode(empty_as_null=False).unique()
    inside = int(illicit.is_in(members.implode()).sum())
    return {
        "n_hits": int(hits.sum()),
        "n_illicit": illicit.len(),
        "n_illicit_in_queue": inside,
        "share": inside / illicit.len() if illicit.len() else 0.0,
    }


def build_alert_queue(config: dict[str, Any] | str | Path) -> dict[str, Any]:
    cfg = load_config(config)
    store = GraphStore(cfg.get("store_root", "data/interim"))
    dataset: str = cfg["dataset"]
    run_dir = Path(cfg["scores_dir"])  # a train_gnn / transfer-fold output dir
    out_dir = Path(cfg.get("output_dir", str(run_dir / "alerts")))
    seed: int = cfg.get("seed", 0)

    nodes = store.read(dataset, "nodes")
    edges = store.read(dataset, "edges")
    labels = store.read(dataset, "labels")

    # The triage window is TEMPORAL by default (nodes at/after test_start, and up
    # to test_end where one is given, e.g. for a queue over the validation window). For
    # entity-disjoint LOMO/LOCO datasets (García markets have no post-period
    # test window) a ``test_group`` selects one held-out group by the id's
    # second segment (``firm:Italy:…`` → "Italy") — the isolated market subgraph
    # the LOMO fold already scored. Exactly one selector must be given.
    test_group: str | None = cfg.get("test_group")
    if test_group is not None:
        seg = pl.col("node_id").str.split(":").list.get(1)
        test_nodes = nodes.filter(seg == test_group)
    else:
        test_start: int = cfg["split"]["test_start"]
        test_nodes = nodes.filter(pl.col(_TIME).is_not_null() & (pl.col(_TIME) >= test_start))
        if "test_end" in cfg["split"]:
            test_nodes = test_nodes.filter(pl.col(_TIME) <= cfg["split"]["test_end"])
    kept = test_nodes["node_id"].implode()
    test_edges = edges.filter(pl.col("src").is_in(kept) & pl.col("dst").is_in(kept))

    if test_group is not None and not cfg.get("precalibrated", False):
        raise ValueError(
            "test_group queues require precalibrated scores — a held-out "
            "group has no temporal validation pool to fit a calibrator on"
        )

    if cfg.get("precalibrated", False):
        # e.g. the calibrated-fusion ensemble: scores are already probabilities
        calibrated = pl.read_parquet(run_dir / cfg["scores_file"])
    else:
        # calibrate on the validation pool (never test), apply to test scores;
        # calibration targets obey the same as-of policy as training (F1)
        label_policy = cfg.get("train_label_policy", "static")
        train_end = cfg["split"].get("train_end", test_start - 1)
        train_labels = resolve_train_labels(
            label_policy,
            labels,
            edges,
            train_end,
            load_label_history(store, dataset, label_policy),
        )
        if "scores_file" in cfg:
            # one file for the validation and the test window, as the baselines
            # write it; the validation window starts after ``loss_end``
            window = pl.read_parquet(run_dir / cfg["scores_file"]).join(
                nodes.select("node_id", _TIME), on="node_id", how="inner"
            )
            in_val = (pl.col(_TIME) > cfg["split"]["loss_end"]) & (pl.col(_TIME) <= train_end)
            val_raw = window.filter(in_val).drop(_TIME)
            test_scores = window.filter(pl.col(_TIME) >= test_start).drop(_TIME)
        else:
            val_raw = pl.read_parquet(run_dir / "scores_val.parquet")
            test_scores = pl.read_parquet(run_dir / "scores_test.parquet")
        val_scores = val_raw.join(
            train_labels.filter(
                pl.col("label").is_in([Label.ILLICIT.value, Label.LICIT.value])
            ).select("node_id", (pl.col("label") == Label.ILLICIT.value).cast(pl.Int8).alias("y")),
            on="node_id",
            how="inner",
        )
        calibrator = isotonic_calibrator(val_scores["score"].to_numpy(), val_scores["y"].to_numpy())
        calibrated = test_scores.with_columns(
            pl.Series("score", calibrator.predict(test_scores["score"].to_numpy()))
        )

    communities = leiden_communities(
        test_nodes,
        test_edges,
        seed=seed,
        resolution=cfg.get("resolution", 1.0),
        min_size=cfg.get("min_community_size", 2),
    )
    scored = community_scores(communities, calibrated, top_p=cfg.get("top_p", 0.25))
    max_members = cfg.get("alert_unit", {}).get("max_members", DEFAULT_MAX_MEMBERS)
    alerts = build_alerts(
        scored,
        test_nodes,
        dataset=dataset,
        domain=cfg["domain"],
        model_run_id=cfg.get("model_run_id", "gnn"),
        max_members=max_members,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    if not cfg.get("precalibrated", False):
        calibrated.write_parquet(out_dir / "scores_calibrated.parquet")
    alerts_path = out_dir / "alerts.parquet"
    alerts.write_parquet(alerts_path)
    test_labels_path = out_dir / "labels_test_window.parquet"
    test_labels = labels.filter(pl.col("node_id").is_in(kept))
    test_labels.write_parquet(test_labels_path)

    metrics = run_eval(
        {
            "dataset": dataset,
            "store_root": str(store.root),
            "budgets": cfg["budgets"],
            "alerts": str(alerts_path),
            "labels": str(test_labels_path),
            "alert_unit": cfg.get("alert_unit", {}),
            "hit_rule": cfg.get("hit_rule", {}),
            "output_dir": str(out_dir),
        }
    )
    summary = {
        "dataset": dataset,
        "n_test_nodes": test_nodes.height,
        "n_test_edges": test_edges.height,
        "n_communities": communities.height,
        "n_alerts": alerts.height,
        "n_oversized_excluded": scored.height - alerts.height,  # F11: cap at the artifact
        "median_members": float(statistics.median(alerts["n_members"].to_list())),
        "reach": queue_reach(alerts, test_labels, cfg.get("hit_rule", {})),
        "dedup": metrics.get("dedup"),
        "alert_level": metrics.get("alert_level"),
    }
    (out_dir / "queue_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return summary


def build_alert_queue_multiseed(config: dict[str, Any] | str | Path) -> dict[str, Any]:
    """One queue per model seed over the same communities.

    ``scores_root`` holds a multiseed campaign's ``seed_<s>`` folders. Each model
    seed runs the full single-queue pipeline on its own scores. ``seed`` stays
    the Leiden seed, so every model seed is ranked over identical communities.
    The report holds, per seed, the precision and the illicit coverage at every
    budget, the reach of the whole queue and the number of alerts that share the
    highest risk score.
    """
    cfg = load_config(config)
    seeds: list[int] = list(cfg["seeds"])
    scores_root = Path(cfg["scores_root"])
    out_root = Path(cfg["output_dir"])
    run_id = cfg.get("model_run_id", "gnn")
    base = {k: v for k, v in cfg.items() if k not in ("seeds", "scores_root", "output_dir")}
    per_seed = []
    for s in seeds:
        summary = build_alert_queue(
            {
                **base,
                "scores_dir": str(scores_root / f"seed_{s}"),
                "output_dir": str(out_root / f"seed_{s}"),
                "model_run_id": f"{run_id}_s{s}",
            }
        )
        queue = summary["alert_level"]["queue"]
        risk = pl.read_parquet(out_root / f"seed_{s}" / "alerts.parquet")["risk_score"]
        per_seed.append(
            {
                "seed": s,
                "n_communities": summary["n_communities"],
                "n_alerts": summary["n_alerts"],
                "n_oversized_excluded": summary["n_oversized_excluded"],
                "median_members": summary["median_members"],
                "reach": summary["reach"],
                "n_tied_at_top": int((risk == risk.max()).sum()),
                "precision": {budget: queue[budget]["precision"] for budget in queue},
                "coverage": dict(summary["alert_level"]["illicit_coverage"]),
            }
        )
    aggregate: dict[str, float] = {}
    for metric in ("precision", "coverage"):
        for budget in per_seed[0][metric]:
            values = [row[metric][budget] for row in per_seed]
            aggregate[f"{metric}{budget}_mean"] = statistics.mean(values)
            aggregate[f"{metric}{budget}_std"] = (
                statistics.stdev(values) if len(values) > 1 else 0.0
            )
    report = {
        "kind": "alert_queue_multiseed",
        "dataset": cfg["dataset"],
        "seeds": seeds,
        "leiden_seed": cfg.get("seed", 0),
        "per_seed": per_seed,
        "aggregate": aggregate,
    }
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "queue_multiseed.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


# one resolution ranks the same groups for every source and seed
_SHARED = ("n_communities", "n_alerts", "n_oversized_excluded", "median_members", "reach")


def run_queue_resolution(config: dict[str, Any] | str | Path) -> dict[str, Any]:
    """The queue at several Leiden resolutions, for one or more sources of scores.

    ``sources`` maps a name to the settings that only this source needs, such as
    ``scores_root`` and ``scores_file``. All other settings, among them the size cap,
    are those of ``build_alert_queue_multiseed`` and apply to every queue. The
    resolution sets how finely the graph is divided. It decides how many nodes fall
    into groups above the cap, and therefore how many confirmed illicit nodes a queue
    can reach at all. The report holds one row per resolution with the size and the
    reach of the queue and the aggregate over the model seeds for every source.
    """
    cfg = load_config(config)
    out_root = Path(cfg["output_dir"])
    own = ("resolutions", "sources", "output_dir")
    base = {k: v for k, v in cfg.items() if k not in own}
    rows: list[dict[str, Any]] = []
    for resolution in cfg["resolutions"]:
        shared: dict[str, Any] | None = None
        sources: dict[str, dict[str, float]] = {}
        for name, source in cfg["sources"].items():
            report = build_alert_queue_multiseed(
                {
                    **base,
                    **source,
                    "resolution": float(resolution),
                    "output_dir": str(out_root / f"resolution_{resolution}" / name),
                    "model_run_id": name,
                }
            )
            for row in report["per_seed"]:
                facts = {key: row[key] for key in _SHARED}
                if shared is None:
                    shared = facts
                elif facts != shared:
                    raise ValueError(
                        f"the sources rank different groups at resolution {resolution}: "
                        f"{facts} versus {shared}"
                    )
            sources[name] = report["aggregate"]
        rows.append({"resolution": resolution, **(shared or {}), "sources": sources})
    result = {
        "kind": "queue_resolution",
        "dataset": cfg["dataset"],
        "seeds": list(cfg["seeds"]),
        "leiden_seed": cfg.get("seed", 0),
        "max_members": cfg.get("alert_unit", {}).get("max_members", DEFAULT_MAX_MEMBERS),
        "rows": rows,
    }
    (out_root / "queue_resolution.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return result
