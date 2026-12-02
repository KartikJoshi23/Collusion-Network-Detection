"""Figures for the IEEE Open Journal of the Computer Society (OJ-CS) version.

Draws the two figures that the 12-page version adds and copies the figures it
shares with the IEEE and Springer versions, under the file names that the
Computer Society asks for (first author's last name, then the figure number).

* Figure 2: a compact, page-wide system diagram. The full diagram of the other
  versions needs half a page.
* Figure 5: validation and test AUC-PR for every training variant of the
  five-seed noise and regularization study, ranked by validation AUC-PR.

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
# Figure 5 -- validation and test for every training variant
# --------------------------------------------------------------------------
def _runs(doc: dict[str, Any]) -> list[dict[str, Any]]:
    runs = doc["per_seed"]
    runs = list(runs.values()) if isinstance(runs, dict) else list(runs)
    return sorted(runs, key=lambda r: int(r["seed"]))


def _arm(path: str) -> dict[str, Any]:
    doc = pf._load(path)
    runs = _runs(doc)
    return {
        "val": statistics.mean(float(r["best_val_auc_pr"]) for r in runs),
        "test": float(doc["aggregate"]["auc_pr_mean"]),
        "sd": float(doc["aggregate"]["auc_pr_std"]),
        "seeds": [float(r["auc_pr"]) for r in runs],
    }


def fig_selection() -> None:
    root = "elliptic_pp/gnn_gatv2_focal"
    curve = pf._load("elliptic_pp/label_noise_curve_5seed/noise_curve.json")["curve"]
    arms = {
        "dropout 0.5": _arm(f"{root}_do_multiseed/multiseed.json"),
        "label smoothing 0.1": _arm(f"{root}_ls_multiseed/multiseed.json"),
        "clean labels (headline)": _arm(f"{root}_multiseed/multiseed.json"),
        "weight decay 0.005": _arm(f"{root}_wd_multiseed/multiseed.json"),
        "stopping patience 5": _arm(f"{root}_es_multiseed/multiseed.json"),
    }
    for c, pct in zip(curve[1:], (5, 10, 20), strict=True):
        arms[f"label noise {pct}%"] = {
            "val": c["val_auc_pr_mean"],
            "test": c["auc_pr_mean"],
            "sd": c["auc_pr_std"],
            "seeds": c.get("auc_pr_per_seed"),
        }
    rows = sorted(arms.items(), key=lambda kv: -kv[1]["val"])
    fig, ax = plt.subplots(figsize=(pf.SINGLE, 2.45))
    for i, (_, a) in enumerate(rows):
        ax.plot([a["test"], a["val"]], [i, i], color=pf.RULE, lw=1.0, zorder=2)
        ax.plot(a["val"], i, "o", ms=5.2, mfc="white", mec=pf.BRICK, mew=1.1, zorder=4)
        ax.errorbar(
            a["test"],
            i,
            xerr=a["sd"],
            fmt="s",
            ms=4.8,
            color=pf.NAVY,
            elinewidth=0.8,
            capsize=2.0,
            capthick=0.8,
            zorder=4,
        )
    ax.set_yticks(range(len(rows)), [name for name, _ in rows])
    ax.tick_params(axis="y", length=0, labelcolor=pf.INK)
    ax.set_ylim(len(rows) - 0.4, -0.6)
    ax.set_xlim(0.33, 1.0)
    ax.set_xlabel("AUC-PR (mean of five seeds)")
    pf._tidy(ax, grid="x")
    ax.plot([], [], "s", ms=4.8, color=pf.NAVY, label="test (± 1 s.d.)")
    ax.plot([], [], "o", ms=5.2, mfc="white", mec=pf.BRICK, mew=1.1, label="validation")
    ax.legend(
        loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=8.0, handletextpad=0.2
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
