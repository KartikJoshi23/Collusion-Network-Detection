"""Draw the figures of the article and its supplement as vector PDFs.

Output: ``paper/ojcs/figures/garg-fig1.pdf`` to ``garg-fig5.pdf`` for the
article and ``garg-figS1.pdf`` and ``garg-figS2.pdf`` for the supplement. The
Computer Society asks for file names that start with the first author's last
name.

Each figure is sized for a two-column page (3.45 in single column, 7.16 in
double column) and printed at 100%, so every piece of text is at least 8 pt on
the page. Series are told apart by line style, marker or hatching as well as
color, so the figures stay readable in grayscale. Fonts are embedded as
TrueType (``pdf.fonttype`` 42).

Every plotted number is read from an artifact under ``eval_outputs/``. A
missing artifact stops the script; no value is typed in by hand.

Usage::

    uv run python scripts/ojcs_figures.py          # all figures
    uv run python scripts/ojcs_figures.py fig5     # one figure
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

REPO = Path(__file__).resolve().parents[1]
EVAL = REPO / "eval_outputs"
OUT = REPO / "paper" / "ojcs" / "figures"

# --- house style -----------------------------------------------------------
# Muted, color-blind-safe, and low in saturation, to sit next to body text in Times.
INK = "#1a1a1a"
MUTED = "#6b7280"
RULE = "#c9ccd1"
NAVY = "#24456b"
TEAL = "#1f7a72"
AMBER = "#b07d1e"
BRICK = "#a33b32"
PLUM = "#6b4a7a"
FILL_A = "#eef2f7"
FILL_B = "#eaf4f2"
FILL_C = "#faf3e4"
FILL_D = "#f7ecea"

SINGLE = 3.45
DOUBLE = 7.16

plt.rcParams.update(
    {
        "font.family": "serif",
        "font.serif": ["Times New Roman", "STIXGeneral", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 8.5,
        "axes.titlesize": 8.5,
        "axes.labelsize": 8.5,
        "xtick.labelsize": 8.0,
        "ytick.labelsize": 8.0,
        "legend.fontsize": 8.0,
        "axes.edgecolor": RULE,
        "axes.linewidth": 0.6,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "grid.color": "#e6e8eb",
        "grid.linewidth": 0.5,
        "hatch.color": "white",
        "hatch.linewidth": 0.7,
        "legend.frameon": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
    }
)


def _load(rel: str) -> Any:
    path = EVAL / rel
    if not path.exists():
        raise FileNotFoundError(f"missing artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _tidy(ax: plt.Axes, *, grid: str = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if grid:
        ax.grid(axis=grid, zorder=0)
        ax.set_axisbelow(True)


def _save(fig: plt.Figure, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, facecolor="white", metadata={"CreationDate": None})
    plt.close(fig)
    print(f"  wrote {name}")


# --------------------------------------------------------------------------
# Figure 1 -- five structures that both crimes share
# --------------------------------------------------------------------------
def fig_two_ledgers() -> None:
    fig, ax = plt.subplots(figsize=(DOUBLE, 3.25))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 46)
    ax.axis("off")

    panels = [
        ("Directed cycle", "Laundering cycle", "Bid rotation", "cycle"),
        ("Fan-in star", "Smurfing / structuring", "Cover bidding", "fanin"),
        ("Fan-out star", "Layering dispersal", "Market allocation", "fanout"),
        ("Dense co-attribute", "Shell-company chains", "Shared directors", "clique"),
        ("Tight community", "Pass-through cluster", "Clustered bid prices", "community"),
    ]

    def glyph(cx, cy, kind, scale=1.0):
        r = 5.4 * scale
        dot = {"s": 9, "zorder": 5, "linewidths": 0}

        def edge(p, q, curved=False, arrow=True, shrink_b=2.6):
            style = "arc3,rad=0.22" if curved else "arc3,rad=0"
            ax.annotate(
                "",
                xy=q,
                xytext=p,
                arrowprops={
                    "arrowstyle": "-|>" if arrow else "-",
                    "color": MUTED,
                    "linewidth": 0.55,
                    "connectionstyle": style,
                    "shrinkA": 2.6,
                    "shrinkB": shrink_b,
                },
                zorder=4,
            )

        if kind == "cycle":
            pts = [
                (cx + r * math.cos(a), cy + r * math.sin(a))
                for a in np.linspace(math.pi / 2, math.pi / 2 + 2 * math.pi, 6, endpoint=False)
            ]
            for i in range(len(pts)):
                edge(pts[i], pts[(i + 1) % len(pts)], curved=True)
            ax.scatter(*zip(*pts, strict=False), color=NAVY, **dot)
        elif kind in {"fanin", "fanout"}:
            hub = (cx, cy - r * 0.6) if kind == "fanin" else (cx, cy + r * 0.6)
            leaves = [
                (cx + d, cy + (r * 0.8 if kind == "fanin" else -r * 0.8))
                for d in np.linspace(-r * 1.05, r * 1.05, 5)
            ]
            for lf in leaves:
                if kind == "fanin":
                    edge(lf, hub, shrink_b=5.0)
                else:
                    edge(hub, lf, shrink_b=3.2)
            ax.scatter(*zip(*leaves, strict=False), color=MUTED, **dot)
            ax.scatter([hub[0]], [hub[1]], color=BRICK, s=22, zorder=6, linewidths=0)
        elif kind == "clique":
            pts = [
                (cx + r * math.cos(a), cy + r * math.sin(a))
                for a in np.linspace(math.pi / 2, math.pi / 2 + 2 * math.pi, 5, endpoint=False)
            ]
            for i in range(len(pts)):
                for j in range(i + 1, len(pts)):
                    edge(pts[i], pts[j], arrow=False)
            ax.scatter(*zip(*pts, strict=False), color=PLUM, **dot)
        else:  # community -- two near-cliques joined by a single bridge

            def blob(ox):
                base = [(-1.5, 1.9), (1.6, 2.2), (-1.9, -1.6), (1.5, -2.0)]
                return [(cx + ox + dx, cy + dy) for dx, dy in base]

            left, right = blob(-r * 0.72), blob(r * 0.72)
            for grp in (left, right):
                for i in range(len(grp)):
                    for j in range(i + 1, len(grp)):
                        edge(grp[i], grp[j], arrow=False)
            edge(left[1], right[0], arrow=False)
            edge(left[3], right[2], arrow=False)
            ax.scatter(*zip(*(left + right), strict=False), color=TEAL, **dot)

    for i, (sig, fin, proc, kind) in enumerate(panels):
        cx = 10 + i * 20
        ax.text(cx, 43.6, sig, ha="center", va="center", fontsize=9.0, color=INK)
        ax.plot([cx - 8.4, cx + 8.4], [41.0, 41.0], color=RULE, linewidth=0.6)
        glyph(cx, 29.5, kind)
        ax.text(cx, 17.4, "FINANCIAL", ha="center", va="center", fontsize=8.0, color=NAVY)
        ax.text(cx, 13.5, fin, ha="center", va="center", fontsize=8.0, color=INK)
        ax.text(cx, 7.9, "PROCUREMENT", ha="center", va="center", fontsize=8.0, color=AMBER)
        ax.text(cx, 4.0, proc, ha="center", va="center", fontsize=8.0, color=INK)
        if i:
            ax.plot([cx - 10, cx - 10], [1.5, 41.5], color="#e9ebee", linewidth=0.5)

    _save(fig, "garg-fig1.pdf")


# --------------------------------------------------------------------------
# Figure 2 -- the stack on one line
# --------------------------------------------------------------------------
def fig_architecture() -> None:
    fig = plt.figure(figsize=(DOUBLE, 1.95))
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
                "color": MUTED,
                "lw": 0.9,
                "shrinkA": 0,
                "shrinkB": 0,
                "mutation_scale": 8,
                "linestyle": (0, (3, 2)) if dashed else "-",
            },
            zorder=2,
        )

    blue, green, amber = (FILL_A, NAVY), (FILL_B, TEAL), (FILL_C, AMBER)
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
        FILL_D,
        PLUM,
    )

    arrow(13.5, mid, 16.3, mid)
    for y in (23.3, 15.1, 6.9):
        arrow(30.7, mid, 33.6, y)
        arrow(54.0, y, 56.9, mid, dashed=y > 20)  # trees join the fusion in one test only
    arrow(69.5, mid, 72.3, mid)
    arrow(84.7, mid, 87.5, 21.0)
    arrow(93.6, 15.4, 93.6, 11.7)

    ax.plot([86.1, 100.0], [13.55, 13.55], color=BRICK, lw=1.1, ls=(0, (4, 2)), zorder=5)
    ax.text(
        85.6,
        5.6,
        "trust\nboundary",
        ha="right",
        va="center",
        fontsize=8.0,
        color=BRICK,
        linespacing=1.0,
    )
    ax.annotate(
        "",
        xy=(87.0, 13.2),
        xytext=(84.0, 7.6),
        arrowprops={"arrowstyle": "-", "color": BRICK, "lw": 0.6, "shrinkA": 0, "shrinkB": 0},
        zorder=2,
    )
    ax.add_patch(
        mpatches.FancyBboxPatch(
            (0.3, 0.5),
            30.4,
            5.6,
            boxstyle="round,pad=0,rounding_size=0.6",
            facecolor="white",
            edgecolor=MUTED,
            linewidth=0.7,
            linestyle=(0, (3, 2)),
            zorder=1,
        )
    )
    ax.text(15.5, 4.3, "Evaluation protocol", ha="center", va="center", fontsize=8.5, weight="bold")
    ax.text(15.5, 2.25, "enforced by tests at every stage", ha="center", va="center", fontsize=8.0)
    _save(fig, "garg-fig2.pdf")


# --------------------------------------------------------------------------
# Figure 3 -- AUC-PR per time step, before and after the closure of the market
# --------------------------------------------------------------------------
def fig_timestep() -> None:
    per_seed: list[dict[str, dict[str, float]]] = []
    for s in range(5):
        m = _load(f"elliptic_pp/gnn_gatv2_focal_multiseed/seed_{s}/metrics.json")
        per_seed.append(m["node_level"]["per_time_step"])
    trees = _load("elliptic_pp/baselines_multiseed/baselines_multiseed.json")
    b3 = trees["baselines"]["b3_xgb_graph"]["per_time_step"]

    steps = sorted({int(k) for d in per_seed for k in d})
    g_mean, g_sd, b_mean, b_sd, prev = [], [], [], [], []
    for st in steps:
        vals = [d[str(st)]["auc_pr"] for d in per_seed if str(st) in d]
        g_mean.append(float(np.mean(vals)))
        g_sd.append(float(np.std(vals, ddof=1)))  # sample SD, as in the tables
        b_mean.append(float(b3[str(st)]["auc_pr_mean"]))
        b_sd.append(float(b3[str(st)]["auc_pr_std"]))
        prev.append(float(b3[str(st)]["prevalence_baseline"]))
    g_mean_a, g_sd_a = np.array(g_mean), np.array(g_sd)
    b_mean_a, b_sd_a = np.array(b_mean), np.array(b_sd)

    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    ax.axvspan(42.5, max(steps) + 0.5, color=BRICK, alpha=0.06, linewidth=0)
    ax.fill_between(
        steps, b_mean_a - b_sd_a, b_mean_a + b_sd_a, color=TEAL, alpha=0.18, linewidth=0
    )
    ax.fill_between(
        steps, g_mean_a - g_sd_a, g_mean_a + g_sd_a, color=NAVY, alpha=0.15, linewidth=0
    )
    ax.plot(
        steps,
        b_mean,
        color=TEAL,
        linewidth=1.15,
        linestyle=(0, (4, 1.6)),
        marker="s",
        markersize=2.6,
        label="B3 XGBoost + graph (5-seed mean $\\pm$ 1 s.d.)",
    )
    ax.plot(
        steps,
        g_mean,
        color=NAVY,
        linewidth=1.15,
        marker="o",
        markersize=2.6,
        label="GATv2-focal (5-seed mean $\\pm$ 1 s.d.)",
    )
    ax.plot(steps, prev, color=MUTED, linewidth=0.9, linestyle=(0, (1, 1.4)), label="prevalence")
    ax.text(
        46.0,
        0.62,
        "dark-market\nshutdown at $t{=}43$",
        fontsize=8,
        color=BRICK,
        ha="center",
        va="center",
        linespacing=1.3,
    )
    ax.set_xlabel("Elliptic++ time step (test window)")
    ax.set_ylabel("AUC-PR")
    ax.set_ylim(0, 1.03)
    ax.set_xlim(min(steps) - 0.4, max(steps) + 0.4)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), handlelength=2.2, ncol=1)
    _tidy(ax)
    _save(fig, "garg-fig3.pdf")


# --------------------------------------------------------------------------
# Figure 4 -- transfer lift per held-out market, with bootstrap 95% intervals
# --------------------------------------------------------------------------
def fig_transfer() -> None:
    pooled = _load("transfer_pooled/transfer_pooled.json")["matrices"]
    mend = pooled["mendeley_loco"]["folds"]
    garc = pooled["garcia_lomo"]["folds"]
    largest = max(mend, key=lambda f: f["n_confirmed_test"])

    fig, ax = plt.subplots(figsize=(SINGLE, 2.25))
    xs: list[float] = []
    labels: list[str] = []
    for i, f in enumerate(mend):
        x = float(i)
        xs.append(x)
        labels.append(str(f["test_group"]).replace("country_", "C"))
        colour = BRICK if f is largest else NAVY
        ax.bar(x, f["lift_mean"], width=0.66, color=colour, linewidth=0, zorder=3)
    for j, f in enumerate(garc):
        x = len(mend) + 0.8 + j
        xs.append(x)
        # the publisher's README describes the "America" file as the USA market
        labels.append(str(f["test_group"]).replace("America", "USA"))
        ax.bar(
            x,
            f["lift_mean"],
            width=0.66,
            color=TEAL,
            hatch="////",
            edgecolor="white",
            linewidth=0,
            zorder=3,
        )
    folds = mend + garc
    lifts = np.array([f["lift_mean"] for f in folds])
    lo = np.array([f["lift_ci_low"] for f in folds])
    hi = np.array([f["lift_ci_high"] for f in folds])
    ax.errorbar(
        xs,
        lifts,
        yerr=[lifts - lo, hi - lifts],
        fmt="none",
        ecolor=INK,
        elinewidth=0.6,
        capsize=1.6,
        capthick=0.6,
        zorder=4,
    )
    ax.axhline(1.0, color=MUTED, linewidth=0.8, linestyle=(0, (3, 2)), zorder=2)
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=45, ha="right", rotation_mode="anchor")
    ax.set_ylabel("lift over fold prevalence")
    ax.set_ylim(0, max(2.5, float(hi.max()) + 0.1))
    ax.set_xlim(xs[0] - 0.6, xs[-1] + 0.6)
    ax.legend(
        handles=[
            mpatches.Patch(color=NAVY, label="Mendeley EU, leave one country out"),
            mpatches.Patch(color=BRICK, label="largest Mendeley fold"),
            mpatches.Patch(
                facecolor=TEAL,
                hatch="////",
                edgecolor="white",
                label="García, leave one market out",
            ),
            Line2D(
                [],
                [],
                color=MUTED,
                linewidth=0.8,
                linestyle=(0, (3, 2)),
                label="base rate (lift 1)",
            ),
        ],
        loc="lower left",
        bbox_to_anchor=(-0.02, 1.0),
        handlelength=1.3,
        ncol=1,
    )
    _tidy(ax)
    _save(fig, "garg-fig4.pdf")


# --------------------------------------------------------------------------
# Figure 5 -- validation against test AUC-PR: the random search and eight variants
# --------------------------------------------------------------------------
def _arm(path: str) -> tuple[float, float]:
    """Mean validation and test AUC-PR of a five-seed campaign."""
    doc = _load(path)
    runs = doc["per_seed"]
    runs = list(runs.values()) if isinstance(runs, dict) else list(runs)
    val = statistics.mean(float(r["best_val_auc_pr"]) for r in runs)
    return val, float(doc["aggregate"]["auc_pr_mean"])


def fig_selection() -> None:
    search = _load("elliptic_pp/gnn_search/search.json")
    trees = _load("elliptic_pp/baselines_multiseed/baselines_multiseed.json")
    b3 = float(trees["baselines"]["b3_xgb_graph"]["auc_pr_mean"])
    root = "elliptic_pp/gnn_gatv2_focal"
    curve = _load("elliptic_pp/label_noise_curve_5seed/noise_curve.json")["curve"]
    variants = [
        _arm(f"{root}{s}_multiseed/multiseed.json") for s in ("", "_do", "_ls", "_wd", "_es")
    ]
    # with label noise, validation counts on the original labels
    variants += [
        (float(c["val_auc_pr_original_labels_mean"]), float(c["auc_pr_mean"])) for c in curve[1:]
    ]

    fig, ax = plt.subplots(figsize=(SINGLE, 2.3))
    ax.axhline(b3, color=MUTED, lw=1.1, ls=(0, (5, 2)), zorder=2)
    marks = {
        "gatv2": {"marker": "o", "color": NAVY, "label": "GATv2, random search"},
        "graphsage": {"marker": "^", "color": TEAL, "label": "GraphSAGE, random search"},
    }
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
        edgecolors=BRICK,
        linewidths=1.1,
        zorder=3,
        label="GATv2, training variants",
    )
    _tidy(ax, grid="both")
    ax.set_xlim(0.853, 0.957)
    ax.set_xticks([0.86, 0.88, 0.90, 0.92, 0.94])
    ax.set_ylim(0.2, 0.9)
    ax.text(0.8545, b3 + 0.014, f"boosted trees (B3), {b3:.3f}", fontsize=8.0, va="bottom")
    notes = {
        "selected": ("picked by\nvalidation", (0.9445, 0.272)),
        "best_on_test": ("best on test", (0.884, 0.64)),
    }
    for key, (text, where) in notes.items():
        point = search["overall"][key]
        ax.annotate(
            text,
            xy=(point["val_auc_pr"], point["test_auc_pr"]),
            xytext=where,
            fontsize=8.0,
            ha="center",
            va="center",
            linespacing=1.0,
            arrowprops={
                "arrowstyle": "-",
                "color": INK,
                "lw": 0.6,
                "shrinkA": 1,
                "shrinkB": 3.5,
            },
            zorder=5,
        )
    ax.set_xlabel("validation AUC-PR")
    ax.set_ylabel("test AUC-PR")
    ax.legend(
        loc="lower center",
        bbox_to_anchor=(0.46, 1.0),
        ncol=2,
        fontsize=8.0,
        handletextpad=0.1,
        columnspacing=1.0,
        labelspacing=0.25,
    )
    _save(fig, "garg-fig5.pdf")


# --------------------------------------------------------------------------
# Figure S1 -- transfer between crimes with few labels, both directions
# --------------------------------------------------------------------------
def fig_label_efficiency() -> None:
    doc = _load("cross_domain/multiseed/cross_domain_multiseed.json")["directions"]
    specs = (
        ("proc2fin", "procurement $\\rightarrow$ financial"),
        ("fin2proc", "financial $\\rightarrow$ procurement"),
    )
    trained: dict[str, Any] = {"color": NAVY, "linewidth": 0}
    untrained: dict[str, Any] = {
        "color": MUTED,
        "hatch": "////",
        "edgecolor": "white",
        "linewidth": 0,
    }
    fig, axes = plt.subplots(2, 1, figsize=(SINGLE, 3.9))
    for ax, (key, title) in zip(axes, specs, strict=True):
        block = doc[key]
        rows = block["few_labels"]
        template = block["auc_pr"]["structural_probe"]["per_seed"]
        xs = list(range(len(rows)))
        x_full = (len(rows) + 0.25, len(rows) + 0.95)
        bars = [
            (x, r["transfer_gain"]["mean"], r["transfer_gain"]["std"], trained)
            for x, r in zip(xs, rows, strict=True)
        ]
        for x, name, style in zip(
            x_full, ("frozen_probe", "untrained_probe"), (trained, untrained), strict=True
        ):
            per_seed = block["auc_pr"][name]["per_seed"]
            gain = [a - b for a, b in zip(per_seed, template, strict=True)]
            bars.append((x, statistics.mean(gain), statistics.stdev(gain), style))
        for x, mean, std, style in bars:
            ax.bar(x, mean, width=0.62, zorder=3, **style)
            ax.errorbar(
                [x],
                [mean],
                yerr=[std],
                fmt="none",
                ecolor=INK,
                elinewidth=0.6,
                capsize=1.8,
                capthick=0.6,
                zorder=4,
            )
        ax.axhline(0, color=MUTED, linewidth=0.7, zorder=4)
        ax.set_xticks([*xs, sum(x_full) / 2])
        n_full = int(block["n_probe_train"])
        ax.set_xticklabels([f"{r['k']:,}" for r in rows] + [f"all\n({n_full:,})"])
        ax.set_title(title, pad=3)
        ax.set_ylabel("gain in AUC-PR")
        _tidy(ax)
    axes[1].set_xlabel("target labels")
    fig.tight_layout(h_pad=0.8, rect=(0, 0, 1, 0.945))
    fig.legend(
        handles=[
            mpatches.Patch(**trained, label="encoder trained on the source"),
            mpatches.Patch(
                facecolor=MUTED,
                hatch="////",
                edgecolor="white",
                linewidth=0,
                label="untrained encoder",
            ),
        ],
        loc="upper center",
        bbox_to_anchor=(0.54, 1.01),
        ncol=2,
        handlelength=1.6,
        columnspacing=1.2,
    )
    _save(fig, "garg-figS1.pdf")


# --------------------------------------------------------------------------
# Figure S2 -- label noise, with validation on the original labels
# --------------------------------------------------------------------------
def fig_label_noise() -> None:
    doc = _load("elliptic_pp/label_noise_curve_5seed/noise_curve.json")
    curve, n_seeds = doc["curve"], len(doc["seeds"])
    rates = [c["rate"] * 100 for c in curve]
    val = [c["val_auc_pr_original_labels_per_seed"] for c in curve]

    fig, ax = plt.subplots(figsize=(SINGLE, 2.6))
    series = (
        (
            "validation",
            [statistics.mean(v) for v in val],
            [statistics.stdev(v) for v in val],
            {"color": BRICK, "marker": "s", "linestyle": (0, (4, 2))},
        ),
        (
            "test",
            [c["auc_pr_mean"] for c in curve],
            [c["auc_pr_std"] for c in curve],
            {"color": NAVY, "marker": "o", "linestyle": "-"},
        ),
    )
    for name, means, sds, look in series:
        ax.errorbar(
            rates,
            means,
            yerr=sds,
            linewidth=1.15,
            markersize=3.1,
            capsize=2.0,
            elinewidth=0.6,
            capthick=0.6,
            label=f"{name} AUC-PR ({n_seeds}-seed mean $\\pm$ 1 s.d.)",
            zorder=4,
            **look,
        )
    ax.set_xlabel("labels of the training and validation steps flipped (%)")
    ax.set_ylabel("AUC-PR")
    ax.set_xticks(rates)
    ax.set_xticklabels([f"{r:g}" for r in rates])
    ax.set_ylim(0.3, 1.02)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), handlelength=2.6, ncol=1)
    _tidy(ax)
    _save(fig, "garg-figS2.pdf")


FIGURES = {
    "fig1": fig_two_ledgers,
    "fig2": fig_architecture,
    "fig3": fig_timestep,
    "fig4": fig_transfer,
    "fig5": fig_selection,
    "figS1": fig_label_efficiency,
    "figS2": fig_label_noise,
}


def main() -> None:
    names = sys.argv[1:] or list(FIGURES)
    unknown = [n for n in names if n not in FIGURES]
    if unknown:
        raise SystemExit(f"unknown figure: {', '.join(unknown)} (choose from {', '.join(FIGURES)})")
    for name in names:
        FIGURES[name]()


if __name__ == "__main__":
    main()
