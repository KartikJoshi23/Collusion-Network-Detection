"""Size and speed report (OJ-CS version): counts parameters of stored runs and times
the scoring of a GNN and the full run of a tree baseline."""

import pytest
from collusiongraph.training.cost import run_compute_cost
from collusiongraph.training.trainer import train_gnn

from .test_multiseed import tiny_store


@pytest.mark.integration
def test_report_on_a_tiny_run(tmp_path) -> None:
    store = tiny_store(tmp_path)
    base = {
        "dataset": "toyfin",
        "store_root": str(store.root),
        "split": {"loss_end": 2, "train_end": 3, "test_start": 5},
        "budgets": [4],
    }
    runs = []
    for seed in (0, 1):
        runs.append(str(tmp_path / f"seed_{seed}"))
        train_gnn(
            {
                **base,
                "output_dir": runs[-1],
                "seed": seed,
                "features": "raw",
                "model": {"name": "graphsage", "hidden_dim": 8, "num_layers": 1, "dropout": 0.0},
                "epochs": 3,
                "patience": 2,
            }
        )
    trees = {**base, "domain": "financial", "baselines": ["b2_xgb"], "xgb": {"n_estimators": 4}}
    report = run_compute_cost(
        {
            "compute_cost": True,
            "dataset": "toyfin",
            "store_root": str(store.root),
            "output_dir": str(tmp_path / "cost"),
            "repeats": 2,
            "gnn_runs": {"graphsage": runs},
            "trees_config": trees,
        }
    )
    row = report["gnn"]["graphsage"]
    # one directed layer: self (4*8 + 8) + two aggregations (4*8 + 8) each, then the head (8 + 1)
    assert row["parameters"] == 3 * (4 * 8 + 8) + 9
    assert len(row["train_seconds_per_seed"]) == 2 and row["score_seconds"] > 0
    assert report["trees"]["b2_xgb"]["n_estimators"] == 4
    assert report["trees"]["b2_xgb"]["train_and_score_seconds"] > 0
    assert (tmp_path / "cost" / "compute_cost.json").is_file()


def test_needs_its_flag(tmp_path) -> None:
    with pytest.raises(ValueError, match="compute_cost: true"):
        run_compute_cost({"dataset": "d", "output_dir": str(tmp_path)})
