"""Config-driven baseline runs (§7 step 10 → Milestone M1).

One YAML = one reproducible baseline sweep on one dataset: strict-inductive
temporal split → feature assembly under the §9.1b as-of discipline → B1–B4
scores on the test queue → the §4.5 harness per baseline → ``scoreboard.json``.

Split discipline: training-side features (rule thresholds, XGBoost inputs,
neighborhood aggregates) are computed on the graph as of ``train_end`` — the
train-induced subgraph. Test rows are featurized on the full inference graph
(the model may see the graph as it exists at test time; §4.3 D1). Only
confirmed nodes train; unknowns are scored but never evaluated (the harness
drops them). A ``fence_after`` removes everything later from the features and
from the labels of the test side as well, not only from the node sets.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from collusiongraph.eval import load_config, run_eval
from collusiongraph.features import (
    award_screens,
    financial_features,
    precomputed_screens,
    restrict_as_of,
    structural_features,
)
from collusiongraph.models.baselines import (
    Rule,
    RulesEngine,
    neighbor_mean_features,
    screens_composite_scores,
    xgb_scores,
)
from collusiongraph.schema import GraphStore, Label
from collusiongraph.splits import strict_temporal_split

from .labels import load_label_history, resolve_train_labels


def raw_feature_frame(nodes: pl.DataFrame, n_features: int) -> pl.DataFrame:
    """Unpack ``nodes.raw_features`` (list<f32>) into wide columns raw_0..raw_{n-1}."""
    return nodes.select(
        "node_id",
        *[pl.col("raw_features").list.get(i).alias(f"raw_{i}") for i in range(n_features)],
    )


def raw_features_as_of(
    nodes: pl.DataFrame, store: GraphStore, dataset: str, as_of: int
) -> pl.DataFrame:
    """``nodes`` without the raw features that cover activity after ``as_of``.

    Most sources describe a node by what is known when it appears. The wallets of
    Elliptic++ are described by totals over their whole life instead, so the
    features of a wallet that stays active after the cutoff contain the future.
    The adapter then writes the pack ``raw_feature_horizon`` (``complete_at`` = the
    last time step that the features cover). The release holds no earlier version
    of the values, so they become null, which is the training mean after
    standardization. Datasets without the pack pass through unchanged."""
    if not store.has_features(dataset, "raw_feature_horizon"):
        return nodes
    horizon = store.read_features(dataset, "raw_feature_horizon")
    late = horizon.filter(pl.col("complete_at") > as_of)["node_id"].implode()
    return nodes.with_columns(
        pl.when(pl.col("node_id").is_in(late))
        .then(None)
        .otherwise(pl.col("raw_features"))
        .alias("raw_features")
    )


# Weber et al. (2019) split Elliptic's 166 features into 94 "local" ones (the
# time step plus 93 per-transaction attributes) and 72 one-hop aggregates.
# Elliptic++ keeps those names and appends 17 more columns.
LOCAL_FEATURE_PREFIXES: tuple[str, ...] = ("Time step", "Local_feature_")


def local_raw_columns(
    feature_names: list[str] | None, prefixes: tuple[str, ...] = LOCAL_FEATURE_PREFIXES
) -> list[str]:
    """The ``raw_i`` columns whose dataset feature name is a local feature.

    Raises when the dataset carries no feature names or none match, so a
    "local" run can never silently fall back to the full feature set."""
    if not feature_names:
        raise ValueError("feature_set 'local' needs the dataset's feature_names in meta")
    cols = [
        f"raw_{i}"
        for i, name in enumerate(feature_names)
        if any(str(name).startswith(p) for p in prefixes)
    ]
    if not cols:
        raise ValueError(f"no raw feature matches the local prefixes {prefixes}")
    return cols


def assemble_features(
    domain: str,
    nodes: pl.DataFrame,
    edges: pl.DataFrame,
    as_of: int | None,
    n_raw_features: int = 0,
    feature_set: str = "full",
    feature_names: list[str] | None = None,
) -> tuple[pl.DataFrame, dict[str, list[str]]]:
    """Per-node feature table + the column groups the baselines select from.

    ``tabular`` — per-node attributes only (B2's world): raw dataset features
    (financial) / award-tier screens (procurement).
    ``graph`` — structural template + GADBench neighborhood means (B3 adds these).
    ``precomputed`` — the datasets' OWN precomputed screens from edge raw_attrs
    (procurement only; ledger 2026-07-16 deferred item). Deliberately NOT part
    of ``tabular``: B2/B3 inputs stay byte-identical to the published M1 runs —
    B4 configs (and future ablations) opt in by naming ``pc_*`` columns.

    ``feature_set="local"`` (financial only) restricts
    ``tabular`` to the local raw columns. Everything derived from edges moves
    to ``graph``: the money-flow pack, the structural template, and the
    neighbour means, which are taken over the local columns only. The default
    ``"full"`` leaves every published input unchanged.
    """
    if feature_set not in ("full", "local"):
        raise ValueError(f"unknown feature_set {feature_set!r} (expected 'full' or 'local')")
    if feature_set == "local" and domain != "financial":
        raise ValueError("feature_set 'local' is defined for the financial domain only")
    structural = structural_features(nodes, edges, as_of=as_of)
    struct_cols = [c for c in structural.columns if c != "node_id"]

    precomputed = None
    money_flow_cols: list[str] = []
    if domain == "financial" and feature_set == "local":
        local_cols = local_raw_columns(feature_names)
        raw_local = raw_feature_frame(nodes, n_raw_features).select(["node_id", *local_cols])
        money_flow = financial_features(nodes, edges, as_of=as_of)
        money_flow_cols = [c for c in money_flow.columns if c != "node_id"]
        tabular = raw_local.join(money_flow, on="node_id", how="left")
        neighbor_base = raw_local
    elif domain == "financial":
        tabular = raw_feature_frame(nodes, n_raw_features)
        tabular = tabular.join(
            financial_features(nodes, edges, as_of=as_of), on="node_id", how="left"
        )
        neighbor_base = raw_feature_frame(nodes, n_raw_features)
    elif domain == "procurement":
        tabular = nodes.select("node_id").join(
            award_screens(nodes, edges, as_of=as_of), on="node_id", how="left"
        )
        precomputed = precomputed_screens(nodes, edges, as_of=as_of)
        neighbor_base = structural
    else:
        raise ValueError(f"unknown domain {domain!r}")

    neighbors = neighbor_mean_features(nodes, edges, neighbor_base, as_of=as_of)
    features = (
        nodes.select("node_id")
        .join(tabular, on="node_id", how="left")
        .join(structural, on="node_id", how="left")
        .join(neighbors, on="node_id", how="left")
    )
    pc_cols: list[str] = []
    if precomputed is not None:
        features = features.join(precomputed, on="node_id", how="left")
        pc_cols = [c for c in precomputed.columns if c != "node_id"]
    tabular_cols = [c for c in tabular.columns if c != "node_id" and c not in money_flow_cols]
    nbr_cols = [c for c in neighbors.columns if c != "node_id"]
    return features, {
        "tabular": tabular_cols,
        "graph": struct_cols + money_flow_cols + nbr_cols,
        "precomputed": pc_cols,
    }


def _binary_labels(labels: pl.DataFrame) -> pl.DataFrame:
    """Confirmed nodes only, illicit=1 / licit=0 (loss on labeled nodes only)."""
    return labels.filter(pl.col("label").is_in([Label.ILLICIT.value, Label.LICIT.value])).select(
        "node_id", (pl.col("label") == Label.ILLICIT.value).cast(pl.Int8).alias("y")
    )


def run_baselines(config: dict[str, Any] | str | Path) -> dict[str, Any]:
    cfg = load_config(config)
    store = GraphStore(cfg.get("store_root", "data/interim"))
    dataset: str = cfg["dataset"]
    domain: str = cfg["domain"]
    seed: int = cfg.get("seed", 0)
    out_dir = Path(cfg.get("output_dir", f"eval_outputs/{dataset}/baselines"))

    nodes = store.read(dataset, "nodes")
    edges = store.read(dataset, "edges")
    labels = store.read(dataset, "labels")
    meta = store.read_meta(dataset)

    split_cfg = cfg["split"]
    fence = split_cfg.get("fence_after")
    split = strict_temporal_split(
        nodes,
        edges,
        train_end=split_cfg["train_end"],
        test_start=split_cfg.get("test_start"),
        fence_after=fence,
    )
    if fence is not None:
        # the split took the whole record, so its report counts what the fence removes
        nodes, edges = restrict_as_of(nodes, edges, fence)

    n_raw = meta.get("n_features", 0)
    feature_set = cfg.get("feature_set", "full")
    feature_names = meta.get("feature_names")
    # see trainer.py: a control that measures the leak of lifetime features
    lifetime_features = bool(cfg.get("lifetime_features", False))
    train_view, groups = assemble_features(
        domain,
        (
            nodes
            if lifetime_features
            else raw_features_as_of(nodes, store, dataset, split_cfg["train_end"])
        ),
        edges,
        as_of=split_cfg["train_end"],
        n_raw_features=n_raw,
        feature_set=feature_set,
        feature_names=feature_names,
    )
    test_view, _ = assemble_features(
        domain,
        nodes,
        edges,
        as_of=None,
        n_raw_features=n_raw,
        feature_set=feature_set,
        feature_names=feature_names,
    )

    node_type = cfg.get("node_type")
    prefix = f"{node_type}:" if node_type else ""
    train_ids = split.train_nodes.filter(pl.col("node_id").str.starts_with(prefix))["node_id"]
    test_ids = split.test_nodes.filter(pl.col("node_id").str.starts_with(prefix))["node_id"]

    train_features = train_view.filter(pl.col("node_id").is_in(train_ids.implode()))
    test_features = test_view.filter(pl.col("node_id").is_in(test_ids.implode()))
    # training targets: what a supervisor could have known at train_end (F1) —
    # test evaluation (inside run_eval) keeps the stored full-knowledge labels
    label_policy = cfg.get("train_label_policy", "static")
    history = load_label_history(store, dataset, label_policy)
    train_labels = resolve_train_labels(
        label_policy, labels, edges, split_cfg["train_end"], history
    )
    # `node_type` is a node-id PREFIX, and on most datasets it differs from the
    # nodes.node_type column value (amlworld `acct:` vs "account"; elliptic
    # `tx:` vs "transaction"). Writing the column value selects zero nodes and
    # used to surface as the misleading "lacks both classes" below.
    if node_type and train_ids.len() == 0:
        available = sorted({str(i).split(":", 1)[0] for i in nodes["node_id"].head(5000)})
        raise ValueError(
            f"node_type={node_type!r} matched no nodes — it is used as a node-id "
            f"PREFIX, not the nodes.node_type column. Prefixes present: {available}"
        )
    train_labeled = train_features.join(_binary_labels(train_labels), on="node_id", how="inner")
    if train_labeled["y"].n_unique() < 2:
        raise ValueError(
            "training split lacks both classes — check the split boundaries "
            f"(train_end={split_cfg['train_end']}, "
            f"{train_labeled.height} labeled training nodes)"
        )

    def matrix(frame: pl.DataFrame, cols: list[str]) -> Any:
        return frame.select(cols).cast(pl.Float64).to_numpy()

    scores_dir = out_dir / "scores"
    scores_dir.mkdir(parents=True, exist_ok=True)
    eval_labels: dict[str, str] = {}
    if fence is not None:
        # rolled-up labels must not count what the fence removes
        labels_path = out_dir / "labels_test.parquet"
        resolve_train_labels(label_policy, labels, edges, fence, history).write_parquet(labels_path)
        eval_labels = {"labels": str(labels_path)}
    scoreboard: dict[str, Any] = {
        "dataset": dataset,
        "domain": domain,
        "node_type": node_type,
        "seed": seed,
        "split": split.report,
        "n_train_labeled": train_labeled.height,
        "n_train_illicit": int(train_labeled["y"].sum()),
        "n_test_scored": test_features.height,
        "feature_set": feature_set,
        **({"lifetime_features": True} if lifetime_features else {}),
        "baselines": {},
    }

    # §7 step-32 −screens-as-features ablation knob: opt the datasets'
    # precomputed screens into the learned baselines' inputs. Published
    # configs don't set it — B2/B3 columns stay byte-identical by default.
    extra_cols: list[str] = groups["precomputed"] if cfg.get("include_precomputed") else []
    scoreboard["include_precomputed"] = bool(cfg.get("include_precomputed"))

    for name in cfg["baselines"]:
        if name == "b1_rules":
            engine = RulesEngine([Rule(**r) for r in cfg["rules"]]).fit(train_features)
            scored = engine.score(test_features)
        elif name == "b2_xgb":
            cols = groups["tabular"] + extra_cols
            preds = xgb_scores(
                matrix(train_labeled, cols),
                train_labeled["y"].to_numpy(),
                matrix(test_features, cols),
                seed=seed,
                **cfg.get("xgb", {}),
            )
            scored = test_features.select("node_id").with_columns(pl.Series("score", preds))
        elif name == "b3_xgb_graph":
            cols = groups["tabular"] + groups["graph"] + extra_cols
            preds = xgb_scores(
                matrix(train_labeled, cols),
                train_labeled["y"].to_numpy(),
                matrix(test_features, cols),
                seed=seed,
                **cfg.get("xgb", {}),
            )
            scored = test_features.select("node_id").with_columns(pl.Series("score", preds))
        elif name == "b4_screens":
            screens_cfg = cfg["screens"]
            scored = screens_composite_scores(
                test_features,
                columns=screens_cfg["columns"],
                low_risk_columns=screens_cfg.get("low_risk_columns"),
            )
        else:
            raise ValueError(f"unknown baseline {name!r}")

        scores_path = scores_dir / f"{name}.parquet"
        scored.write_parquet(scores_path)
        metrics = run_eval(
            {
                "dataset": dataset,
                "store_root": str(store.root),
                "budgets": cfg["budgets"],
                "node_scores": str(scores_path),
                "per_time_step": cfg.get("per_time_step", False),
                "output_dir": str(out_dir / name),
                **eval_labels,
            }
        )
        scoreboard["baselines"][name] = metrics["node_level"]

    (out_dir / "scoreboard.json").write_text(
        json.dumps(scoreboard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return scoreboard
