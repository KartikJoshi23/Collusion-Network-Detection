"""Size and speed of the detectors on one machine (OJ-CS version).

For each stored GNN run the report gives the number of parameters, the recorded
training time of its seeds, and the measured time to score every node of the
inference graph once. For each tree baseline it gives the measured time from the
stored graph to the scored test nodes, which covers the features, the training,
and the scoring. The tree times therefore include work that the recorded GNN
training times leave out, so the comparison favors the GNNs.

Wall-clock times depend on the load of the machine. Run this config on an idle one.
"""

from __future__ import annotations

import json
import statistics
import tempfile
import time
from pathlib import Path
from typing import Any

import torch

from collusiongraph.eval import load_config
from collusiongraph.features import apply_zscore
from collusiongraph.models.gnn import make_model
from collusiongraph.schema import GraphStore

from .baseline_run import run_baselines
from .graph_build import build_graph
from .trainer import _feature_frame, _forward


def _timed(fn: Any, repeats: int) -> float:
    """Median wall-clock seconds over ``repeats`` calls."""
    seconds = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        seconds.append(time.perf_counter() - start)
    return statistics.median(seconds)


def run_compute_cost(config: dict[str, Any] | str | Path) -> dict[str, Any]:
    cfg = load_config(config)
    if not cfg.get("compute_cost"):
        raise ValueError("run_compute_cost expects a config with compute_cost: true")
    repeats = int(cfg.get("repeats", 3))
    store = GraphStore(cfg.get("store_root", "data/interim"))
    dataset: str = cfg["dataset"]
    nodes, edges = store.read(dataset, "nodes"), store.read(dataset, "edges")
    labels = store.read(dataset, "labels")
    n_raw = store.read_meta(dataset).get("n_features", 0)

    report: dict[str, Any] = {
        "kind": "compute_cost",
        "dataset": dataset,
        "n_nodes": nodes.height,
        "n_edges": edges.height,
        "repeats": repeats,
        "torch_threads": torch.get_num_threads(),
        "gnn": {},
        "trees": {},
    }
    for name, spec in cfg.get("gnn_runs", {}).items():
        runs = [Path(p) for p in spec]
        records = [json.loads((r / "run.json").read_text(encoding="utf-8")) for r in runs]
        record, run = records[0], runs[0]
        raw, _ = _feature_frame(record["features"], nodes, edges, None, n_raw)
        stats = json.loads((run / "feature_stats.json").read_text(encoding="utf-8"))["stats"]
        data = build_graph(nodes, edges, labels, apply_zscore(raw, stats))
        model = make_model(
            in_dim=data.x.shape[1], num_relations=int(data.num_relations), **record["model"]
        )
        model.load_state_dict(torch.load(run / "model.pt", weights_only=True))
        model.eval()

        def score(model: torch.nn.Module = model, data: Any = data) -> None:
            with torch.no_grad():
                _forward(model, data)

        report["gnn"][name] = {
            "parameters": sum(p.numel() for p in model.parameters()),
            "train_seconds_per_seed": [r["train_seconds"] for r in records],
            "train_seconds_median": statistics.median(r["train_seconds"] for r in records),
            "epochs_median": statistics.median(r["epochs_run"] for r in records),
            "score_seconds": _timed(score, repeats),
        }

    if "trees_config" in cfg:
        src = {**load_config(cfg["trees_config"]), "seed": 0, "per_time_step": False}
        for name in src["baselines"]:
            with tempfile.TemporaryDirectory() as tmp:
                one = {**src, "baselines": [name], "output_dir": tmp}
                report["trees"][name] = {
                    "n_estimators": src.get("xgb", {}).get("n_estimators", 400),
                    "train_and_score_seconds": _timed(lambda one=one: run_baselines(one), repeats),
                }

    out_dir = Path(cfg["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "compute_cost.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report
