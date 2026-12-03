"""Figures for the IEEE Open Journal of the Computer Society (OJ-CS) version.

Draws the two figures that the 12-page version adds and copies the figures it
shares with the IEEE and Springer versions, under the file names that the
Computer Society asks for (first author's last name, then the figure number).

* Figure 2: a compact, page-wide system diagram. The full diagram of the other
  versions needs half a page.
* Figure 5: validation against test AUC-PR for the 24 trials of the random
  search (seed 0) and the eight training variants of the noise and
  regularization study (five-seed means).

Like ``paper_figures.py``, every plotted number is read from an artifact under
``eval_outputs/``.

Usage::

    uv run python scripts/paper_figures.py   # if paper/figures/ is out of date
    uv run python scripts/ojcs_figures.py
"""

from __future__ import annotations

import shutil
import statistics
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import paper_figures as pf

OUT = pf.REPO / "paper" / "ojcs" / "figures"
SHARED = {
    "garg-fig1.pdf": "fig2_two_ledgers.pdf",
    "garg-fig3.pdf": "fig3_timestep_crater.pdf",
    "garg-fig4.pdf": "fig4_transfer_lift.pdf",
    "garg-figS1.pdf": "fig6_label_efficiency.pdf",
    "garg-figS2.pdf": "fig5_label_noise.pdf",
}


def _save(fig: plt.Figure, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)
    print(f"  wrote {name}")


# --------------------------------------------------------------------------
# Figure 2 -- the stack on one line
# --------------------------------------------------------------------------
def fig_architecture() -> None:
    fig = plt.figure(figsize=(pf.DOUBLE, 1.95))
    ax = fig.add_axes((0.0, 0.0, 1.0, 1.0))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 27.2)  # about equal units: 0.0716 in per unit on both axes
    ax.axis("off")

    def box(
        x: float, y: float, w: float, h: float, title: str, lines: list[str], fc: str, ec: str
    ) -> None:
        ax.add_patch(
            mpatches.FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0,rounding_size=0.6",
                facecolor=fc,
                edgecolor=ec,
                linewidth=0.8,
                zorder=3,
            )
        )
        top = y + h / 2 + len(lines) * 0.95
        ax.text(
            x + w / 2, top, title, ha="center", va="center", fontsize=8.5, weight="bold", zorder=4
        )
        for i, line in enumerate(lines, 1):
            ax.text(
                x + w / 2, top - 1.95 * i, line, ha="center", va="center", fontsize=8.0, zorder=4
            )

    def arrow(x0: float, y0: float, x1: float, y1: float, dashed: bool = False) -> None:
        ax.annotate(
            "",
            xy=(x1, y1),
            xytext=(x0, y0),
            arrowprops={
                "arrowstyle": "-|>",
                "color": pf.MUTED,
                "lw": 0.9,
                "shrinkA": 0,
                "shrinkB": 0,
                "mutation_scale": 8,
                "linestyle": (0, (3, 2)) if dashed else "-",
            },
            zorder=2,
        )

    blue, green, amber = (pf.FILL_A, pf.NAVY), (pf.FILL_B, pf.TEAL), (pf.FILL_C, pf.AMBER)
    y0, h, mid = 9.6, 11.0, 15.1
    box(0.3, y0, 13.2, h, "Adapters", ["five datasets,", "six graph views,", "checksums"], *blue)
    box(16.3, y0, 14.4, h, "Shared schema", ["nodes, edges,", "labels, as-of", "histories"], *blue)
    box(33.6, 20.0, 20.4, 6.6, "Rules and trees", ["B1 to B4 (yardstick)"], *amber)
    box(33.6, 11.8, 20.4, 6.6, "Supervised GNNs", ["GATv2, SAGE, R-GCN"], *green)
    box(33.6, 3.6, 20.4, 6.6, "Unsupervised", ["DOMINANT, GAE, floor"], *green)
    box(56.9, y0, 12.6, h, "Fusion", ["isotonic", "calibration,", "equal weights"], *blue)
    box(72.3, y0, 12.4, h, "Queue", ["Leiden groups,", "ranked, cut at", "the budget"], *blue)
    box(87.5, 15.4, 12.2, 11.2, "Evidence", ["subgraph,", "motif match,", "red flag"], *blue)
    box(
        87.5,
        0.5,
        12.2,
        11.2,
        "Console",
        ["read-only", "queue, guarded", "assistant"],
        pf.FILL_D,
        pf.PLUM,
    )

    arrow(13.5, mid, 16.3, mid)
    for y in (23.3, 15.1, 6.9):
        arrow(30.7, mid, 33.6, y)
        arrow(54.0, y, 56.9, mid, dashed=y > 20)  # trees join the fusion in one test only
    arrow(69.5, mid, 72.3, mid)
    arrow(84.7, mid, 87.5, 21.0)
    arrow(93.6, 15.4, 93.6, 11.7)

    ax.plot([86.1, 100.0], [13.55, 13.55], color=pf.BRICK, lw=1.1, ls=(0, (4, 2)), zorder=5)
    ax.text(
        85.6,
        5.6,
        "trust\nboundary",
        ha="right",
        va="center",
        fontsize=8.0,
        color=pf.BRICK,
        linespacing=1.0,
    )
    ax.annotate(
        "",
        xy=(87.0, 13.2),
        xytext=(84.0, 7.6),
        arrowprops={"arrowstyle": "-", "color": pf.BRICK, "lw": 0.6, "shrinkA": 0, "shrinkB": 0},
        zorder=2,
    )
    ax.add_patch(
        mpatches.FancyBboxPatch(
            (0.3, 0.5),
            30.4,
            5.6,
            boxstyle="round,pad=0,rounding_size=0.6",
            facecolor="white",
            edgecolor=pf.MUTED,
            linewidth=0.7,
            linestyle=(0, (3, 2)),
            zorder=1,
        )
    )
    ax.text(15.5, 4.3, "Evaluation protocol", ha="center", va="center", fontsize=8.5, weight="bold")
    ax.text(15.5, 2.25, "enforced by tests at every stage", ha="center", va="center", fontsize=8.0)
    _save(fig, "garg-fig2.pdf")


# --------------------------------------------------------------------------
# Figure 5 -- validation against test AUC-PR for every GNN that was trained
# --------------------------------------------------------------------------
def _runs(doc: dict[str, Any]) -> list[dict[str, Any]]:
    runs = doc["per_seed"]
    runs = list(runs.values()) if isinstance(runs, dict) else list(runs)
    return sorted(runs, key=lambda r: int(r["seed"]))


def _arm(path: str) -> tuple[float, float]:
    """Mean validation and test AUC-PR of a five-seed campaign."""
    doc = pf._load(path)
    val = statistics.mean(float(r["best_val_auc_pr"]) for r in _runs(doc))
    return val, float(doc["aggregate"]["auc_pr_mean"])


def fig_selection(search: dict[str, Any] | None = None) -> None:
    search = search or pf._load("elliptic_pp/gnn_search/search.json")
    trees = pf._load("elliptic_pp/baselines_multiseed/baselines_multiseed.json")
    b3 = float(trees["baselines"]["b3_xgb_graph"]["auc_pr_mean"])
    root = "elliptic_pp/gnn_gatv2_focal"
    curve = pf._load("elliptic_pp/label_noise_curve_5seed/noise_curve.json")["curve"]
    variants = [
        _arm(f"{root}{s}_multiseed/multiseed.json") for s in ("", "_do", "_ls", "_wd", "_es")
    ]
    key = "val_auc_pr_flipped_labels_mean"
    variants += [(float(c[key]), float(c["auc_pr_mean"])) for c in curve[1:]]

    fig, axes = plt.subplots(
        1,
        2,
        figsize=(pf.SINGLE, 2.62),
        sharey=True,
        gridspec_kw={"width_ratios": [1, 2.7], "wspace": 0.06},
    )
    marks = {
        "gatv2": {"marker": "o", "color": pf.NAVY, "label": "GATv2, random search"},
        "graphsage": {"marker": "^", "color": pf.TEAL, "label": "GraphSAGE, random search"},
    }
    for ax in axes:
        ax.axhline(b3, color=pf.MUTED, lw=1.1, ls=(0, (5, 2)), zorder=2)
        for model, mark in marks.items():
            pts = [t for t in search["trials"] if t["model"] == model]
            ax.scatter(
                [t["val_auc_pr"] for t in pts],
                [t["test_auc_pr"] for t in pts],
                s=34,
                edgecolors="white",
                linewidths=0.7,
                zorder=4,
                **mark,
            )
        ax.scatter(
            [v for v, _ in variants],
            [s for _, s in variants],
            s=27,
            marker="s",
            facecolors="white",
            edgecolors=pf.BRICK,
            linewidths=1.1,
            zorder=3,
            label="GATv2, training variants",
        )
        pf._tidy(ax, grid="both")
    left, right = axes
    left.set_xlim(0.52, 0.82)
    left.set_xticks([0.6, 0.7, 0.8])
    right.set_xlim(0.86, 0.96)
    right.set_xticks([0.88, 0.90, 0.92, 0.94, 0.96])
    left.set_ylim(0.2, 0.9)
    right.spines["left"].set_visible(False)
    right.tick_params(axis="y", length=0)
    slash = {
        "marker": [(-0.6, -1), (0.6, 1)],
        "ms": 6,
        "ls": "none",
        "color": pf.MUTED,
        "mew": 0.8,
        "clip_on": False,
    }
    left.plot([1], [0], transform=left.transAxes, **slash)
    right.plot([0], [0], transform=right.transAxes, **slash)
    right.text(0.862, b3 + 0.014, f"boosted trees (B3), {b3:.3f}", fontsize=8.0, va="bottom")
    left.text(0.67, 0.655, "label\nnoise", fontsize=8.0, ha="center", va="center", linespacing=1.0)
    notes = {
        "selected": ("picked by\nvalidation", (0.9505, 0.270)),
        "best_on_test": ("best on test", (0.883, 0.618)),
    }
    for key, (text, where) in notes.items():
        point = search["overall"][key]
        right.annotate(
            text,
            xy=(point["val_auc_pr"], point["test_auc_pr"]),
            xytext=where,
            fontsize=8.0,
            ha="center",
            va="center",
            linespacing=1.0,
            arrowprops={
                "arrowstyle": "-",
                "color": pf.INK,
                "lw": 0.6,
                "shrinkA": 1,
                "shrinkB": 3.5,
            },
            zorder=5,
        )
    left.set_ylabel("test AUC-PR")
    fig.supxlabel("validation AUC-PR", fontsize=8.5, y=-0.03)
    handles, names = right.get_legend_handles_labels()
    fig.legend(
        handles,
        names,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.895),
        ncol=2,
        fontsize=8.0,
        handletextpad=0.1,
        columnspacing=1.0,
        labelspacing=0.25,
    )
    _save(fig, "garg-fig5.pdf")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, src in SHARED.items():
        shutil.copy2(pf.OUT / src, OUT / name)
        print(f"  copied {src} -> {name}")
    fig_architecture()
    fig_selection()


if __name__ == "__main__":
    main()
