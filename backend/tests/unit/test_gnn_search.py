"""Random hyperparameter search (OJ-CS version): the draw, the selection rule,
the resume guard, and one tiny real search."""

import json
from pathlib import Path

import pytest
from collusiongraph.training import search
from collusiongraph.training.search import draw_trials, run_gnn_search, trial_config

from .test_multiseed import tiny_store

SPACE = {
    "width": [8, 16],
    "num_layers": [1, 2],
    "dropout": [0.0],
    "lr": [0.01, 0.05],
    "weight_decay": [0.0, 0.0005],
    "loss": ["focal", "weighted_ce"],
}


class TestDraw:
    def test_distinct_reproducible_and_extendable(self) -> None:
        first = draw_trials(SPACE, 6, "0:gatv2")
        assert first == draw_trials(SPACE, 6, "0:gatv2")
        assert draw_trials(SPACE, 9, "0:gatv2")[:6] == first
        assert len({json.dumps(t, sort_keys=True) for t in first}) == 6
        assert first != draw_trials(SPACE, 6, "1:gatv2")
        assert all(t[k] in SPACE[k] for t in first for k in SPACE)

    def test_refuses_more_trials_than_configurations(self) -> None:
        assert len(draw_trials(SPACE, 32, "0:m")) == 32
        with pytest.raises(ValueError, match="space of 32"):
            draw_trials(SPACE, 33, "0:m")

    def test_width_is_divided_among_the_heads(self) -> None:
        params = {**{k: v[0] for k, v in SPACE.items()}, "width": 16, "heads": 4}
        cfg = trial_config({"dataset": "d"}, "gatv2", params, 3, Path("out"))
        assert cfg["model"] == {
            "name": "gatv2",
            "hidden_dim": 4,
            "num_layers": 1,
            "dropout": 0.0,
            "heads": 4,
        }
        assert cfg["loss"] == {"name": "focal", "gamma": 2.0} and cfg["seed"] == 3
        sage = trial_config(
            {}, "graphsage", {**params, "heads": None, "loss": "weighted_ce"}, 0, Path("out")
        )
        assert sage["model"]["hidden_dim"] == 16 and "heads" not in sage["model"]
        assert sage["loss"] == {"name": "weighted_ce"}
        with pytest.raises(ValueError, match="not divisible"):
            trial_config({}, "gatv2", {**params, "width": 10}, 0, Path("out"))


def _script(monkeypatch, calls: list[str], scores: dict[int, tuple[float, float]]) -> None:
    """Replace ``train_gnn`` by a fake: trial i returns ``scores[i]`` at seed 0."""

    def fake(cfg: dict) -> dict:
        out = Path(cfg["output_dir"])
        calls.append(
            out.relative_to(out.parents[1] if "seed" not in out.name else out.parents[2]).as_posix()
        )
        trial = int(out.name.split("_")[1])
        val, test = scores[trial]
        record = {
            "best_val_auc_pr": val + 0.001 * cfg["seed"],
            "epochs_run": 5,
            "train_seconds": 1.0,
            "node_level": {
                "auc_pr": test + 0.01 * cfg["seed"],
                "precision@4": 0.5 + 0.1 * cfg["seed"],
                "n_confirmed": 12,
                "prevalence_baseline": 0.25,
            },
        }
        (out / "run.json").write_text(json.dumps(record), encoding="utf-8")
        return record

    monkeypatch.setattr(search, "train_gnn", fake)


def _cfg(tmp_path, **extra) -> dict:
    return {
        "gnn_search": True,
        "dataset": "toyfin",
        "output_dir": str(tmp_path / "search"),
        "n_trials": 3,
        "search_seed": 0,
        "seeds": [0, 1, 2],
        "space": SPACE,
        "models": {"graphsage": {}},
        "budgets": [4],
        **extra,
    }


class TestSelection:
    def test_validation_selects_and_test_only_bounds(self, tmp_path, monkeypatch) -> None:
        calls: list[str] = []
        _script(monkeypatch, calls, {0: (0.90, 0.30), 1: (0.70, 0.60), 2: (0.80, 0.40)})
        report = run_gnn_search(_cfg(tmp_path))
        picked = report["by_model"]["graphsage"]["selected"]
        best = report["by_model"]["graphsage"]["best_on_test"]
        assert (picked["trial"], picked["rank_on_test"]) == (0, 3)
        assert (best["trial"], best["rank_on_validation"]) == (1, 3)
        # only the selected trial is trained on the remaining seeds
        assert calls[3:] == [
            "graphsage/selected/trial_00_seed_1",
            "graphsage/selected/trial_00_seed_2",
        ]
        spread = report["by_model"]["graphsage"]["selected_over_seeds"]
        assert spread["test_mean"] == pytest.approx(0.31)
        assert spread["test_std"] == pytest.approx(0.01)
        assert spread["precision@4_mean"] == pytest.approx(0.6)
        assert report["train_hours"] == 0.0  # five runs of one second
        # validation ranks the trials 0 > 2 > 1, test ranks them 1 > 2 > 0
        assert report["overall"]["spearman_val_test"] == pytest.approx(-1.0)
        assert report["overall"]["median_test_auc_pr"] == pytest.approx(0.40)

    def test_architectures_take_turns(self, tmp_path, monkeypatch) -> None:
        calls: list[str] = []
        _script(monkeypatch, calls, dict.fromkeys(range(3), (0.5, 0.5)))
        run_gnn_search(
            _cfg(tmp_path, models={"gatv2": {"heads": [2, 4]}, "graphsage": {}}, seeds=[0])
        )
        assert calls[:4] == [
            "gatv2/trial_00",
            "graphsage/trial_00",
            "gatv2/trial_01",
            "graphsage/trial_01",
        ]

    def test_resume_loads_complete_trials_and_rejects_others(self, tmp_path, monkeypatch) -> None:
        calls: list[str] = []
        _script(monkeypatch, calls, dict.fromkeys(range(4), (0.5, 0.5)))
        first = run_gnn_search(_cfg(tmp_path))
        n = len(calls)
        again = run_gnn_search(_cfg(tmp_path))
        assert len(calls) == n and again == first
        with pytest.raises(ValueError, match="different trial"):
            run_gnn_search(_cfg(tmp_path, search_seed=1))


@pytest.mark.integration
def test_real_search(tmp_path) -> None:
    store = tiny_store(tmp_path)
    report = run_gnn_search(
        _cfg(
            tmp_path,
            store_root=str(store.root),
            n_trials=2,
            seeds=[0, 1],
            models={"gatv2": {"heads": [2]}, "graphsage": {}},
            features="raw",
            split={"loss_end": 2, "train_end": 3, "test_start": 5},
            epochs=4,
            patience=2,
        )
    )
    assert len(report["trials"]) == 4 and report["overall"]["n_trials"] == 4
    for model in ("gatv2", "graphsage"):
        runs = report["by_model"][model]["selected_over_seeds"]["per_seed"]
        assert [r["seed"] for r in runs] == [0, 1]
    assert (tmp_path / "search" / "search.json").is_file()


def test_cli_dispatch() -> None:
    from collusiongraph.cli import select_train_runner

    assert select_train_runner({"gnn_search": True, "models": {}}) == "gnn_search"
