"""Random hyperparameter search for the GNNs, with the usual selection rule.

``run_gnn_search`` draws ``n_trials`` distinct configurations per architecture
from a declared space, trains each one at the first seed, and picks the one with
the highest validation AUC-PR. The picked configuration of each architecture is
then trained on the remaining seeds. The report also names the trial that scores
highest on test data. Nobody could pick that trial in practice. It bounds what
any selection rule could have reached within the trials.

Every trial is an ordinary ``train_gnn`` call under the protocol of the config,
so the splits, the frozen statistics, and the metrics are those of every other
GNN result. The search is resumable: a trial directory with a ``run.json`` is
complete and is loaded, not trained again, provided that the stored parameters
match the drawn ones.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import spearmanr

from collusiongraph.eval import load_config

from .trainer import train_gnn

_OWN_KEYS = {"gnn_search", "n_trials", "search_seed", "seeds", "space", "models", "output_dir"}


def draw_trials(space: dict[str, list[Any]], n_trials: int, seed: str) -> list[dict[str, Any]]:
    """``n_trials`` distinct configurations, reproducible from ``seed``. A larger
    ``n_trials`` extends the list and keeps its beginning."""
    size = int(np.prod([len(v) for v in space.values()]))
    if n_trials > size:
        raise ValueError(f"{n_trials} distinct trials requested from a space of {size}")
    rng = random.Random(seed)
    names = sorted(space)
    trials: list[dict[str, Any]] = []
    while len(trials) < n_trials:
        params = {name: rng.choice(space[name]) for name in names}
        if params not in trials:
            trials.append(params)
    return trials


def trial_config(
    base: dict[str, Any], model: str, params: dict[str, Any], seed: int, out: Path
) -> dict[str, Any]:
    """The ``train_gnn`` config of one trial. ``width`` is the output width of a
    layer, which GATv2 divides among its heads."""
    heads = params.get("heads")
    width: int = params["width"]
    if heads and width % heads:
        raise ValueError(f"width {width} is not divisible by {heads} heads")
    model_cfg: dict[str, Any] = {
        "name": model,
        "hidden_dim": width // heads if heads else width,
        "num_layers": params["num_layers"],
        "dropout": params["dropout"],
        **({"heads": heads} if heads else {}),
    }
    loss = (
        {"name": "focal", "gamma": 2.0} if params["loss"] == "focal" else {"name": params["loss"]}
    )
    return {
        **base,
        **({"features": params["features"]} if "features" in params else {}),
        "model": model_cfg,
        "loss": loss,
        "lr": params["lr"],
        "weight_decay": params["weight_decay"],
        "seed": seed,
        "output_dir": str(out),
    }


def _train_once(
    base: dict[str, Any], model: str, params: dict[str, Any], seed: int, out: Path
) -> dict[str, Any]:
    """Train one configuration, or load it when it is complete."""
    drawn = {"model": model, "seed": seed, "params": params}
    stored = out / "trial.json"
    if (out / "run.json").is_file():
        if not stored.is_file() or json.loads(stored.read_text("utf-8")) != drawn:
            raise ValueError(f"refusing to resume {out}: it holds a different trial")
        return json.loads((out / "run.json").read_text("utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    stored.write_text(json.dumps(drawn, indent=2) + "\n", encoding="utf-8")
    return train_gnn(trial_config(base, model, params, seed, out))


def _metrics(record: dict[str, Any]) -> dict[str, float]:
    """Validation and test AUC-PR of a run and its precision at each budget."""
    level = record["node_level"]
    return {
        "val": record["best_val_auc_pr"],
        "test": level["auc_pr"],
        **{k: v for k, v in level.items() if k.startswith("precision@")},
    }


def _rank(values: list[float], index: int) -> int:
    """1 for the highest value."""
    return 1 + sum(v > values[index] for v in values)


def _summary(trials: list[dict[str, Any]]) -> dict[str, Any]:
    val = [t["val_auc_pr"] for t in trials]
    test = [t["test_auc_pr"] for t in trials]
    picked, best = int(np.argmax(val)), int(np.argmax(test))
    rho, p = spearmanr(val, test) if len(trials) > 2 else (float("nan"), float("nan"))
    return {
        "n_trials": len(trials),
        "selected": {**trials[picked], "rank_on_test": _rank(test, picked)},
        "best_on_test": {**trials[best], "rank_on_validation": _rank(val, best)},
        "median_test_auc_pr": float(np.median(test)),
        "spearman_val_test": float(rho),
        "spearman_p": float(p),
    }


def run_gnn_search(config: dict[str, Any] | str | Path) -> dict[str, Any]:
    cfg = load_config(config)
    seeds = [int(s) for s in cfg["seeds"]]
    if len(set(seeds)) != len(seeds):
        raise ValueError("duplicate entries in seeds")
    root = Path(cfg["output_dir"])
    base = {k: v for k, v in cfg.items() if k not in _OWN_KEYS}
    drawn = {
        model: draw_trials(
            {**cfg["space"], **(extra or {})}, cfg["n_trials"], f"{cfg['search_seed']}:{model}"
        )
        for model, extra in cfg["models"].items()
    }

    trials: list[dict[str, Any]] = []
    first: dict[str, Any] = {}
    for i in range(cfg["n_trials"]):  # architectures take turns, so a partial search is balanced
        for model, params in ((m, d[i]) for m, d in drawn.items()):
            record = _train_once(base, model, params, seeds[0], root / model / f"trial_{i:02d}")
            first = first or record
            trials.append(
                {
                    "model": model,
                    "trial": i,
                    "params": params,
                    "val_auc_pr": record["best_val_auc_pr"],
                    "test_auc_pr": record["node_level"]["auc_pr"],
                    "epochs_run": record["epochs_run"],
                    "train_seconds": record["train_seconds"],
                }
            )

    by_model: dict[str, Any] = {}
    rerun_seconds = 0.0
    for model in drawn:
        summary = _summary([t for t in trials if t["model"] == model])
        picked = summary["selected"]
        trial_dir = root / model / f"trial_{picked['trial']:02d}"
        record = json.loads((trial_dir / "run.json").read_text("utf-8"))
        runs = [{"seed": seeds[0], **_metrics(record)}]
        for seed in seeds[1:]:
            out = root / model / "selected" / f"trial_{picked['trial']:02d}_seed_{seed}"
            record = _train_once(base, model, picked["params"], seed, out)
            rerun_seconds += record["train_seconds"]
            runs.append({"seed": seed, **_metrics(record)})
        spread = {
            f"{name}_{stat}": float(fn([r[name] for r in runs]))
            for name in (k for k in runs[0] if k != "seed")
            for stat, fn in (
                ("mean", np.mean),
                ("std", lambda v: np.std(v, ddof=1) if len(v) > 1 else 0.0),
            )
        }
        by_model[model] = {**summary, "selected_over_seeds": {"per_seed": runs, **spread}}

    report = {
        "kind": "gnn_search",
        "dataset": cfg["dataset"],
        "n_trials_per_model": cfg["n_trials"],
        "search_seed": cfg["search_seed"],
        "seeds": seeds,
        "space": cfg["space"],
        "models": cfg["models"],
        "n_confirmed": first["node_level"]["n_confirmed"],
        "prevalence_baseline": first["node_level"]["prevalence_baseline"],
        "trials": trials,
        "by_model": by_model,
        "overall": _summary(trials),
        "train_hours": round((rerun_seconds + sum(t["train_seconds"] for t in trials)) / 3600, 2),
    }
    (root / "search.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report
