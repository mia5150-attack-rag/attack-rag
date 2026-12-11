"""Figure of the main comparison: headline F1 of each condition per use case, with its confidence interval, the
chance line and the label-shuffle line (D16, D15). The final report does not include this figure; it gives the
same comparison as Table 1 (report Section 4.2) and the two reference lines in the text and Appendix E.3.

One point per condition and use case: the mean F1 by capture with its 95% bootstrap interval (D3). Two short
reference lines sit at each point: the expected F1 of a random answer of the same size, and the mean F1 of the same
answers under shuffled labels. A condition shows evidence about a capture only where its point stands clear of both.
Single-technique captures and the LSASS campaigns are drawn in separate panels, as they are reported (D3).

Reads the same pooled scores.json content as eval/report.py. Needs matplotlib (pip install -e ".[report]"), which
is imported only when the figure is drawn, so the rest of the package does not depend on it.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from .report import CHANCE, HEADLINE, check_runs, order_runs, system_name
from .score import COLUMNS

# One colour and one marker shape per condition, so that the conditions can be told apart without colour (print,
# colour-blind readers). The colours were checked for colour-blind separation.
STYLES = {"keyword": ("#2a78d6", "o"), "unguided": ("#eb6834", "s"), "rag": ("#1baf7a", "^")}
OTHER_STYLE = ("#52514e", "D")
PANELS = (("single", "Single-technique captures"), ("LSASS", "LSASS campaigns"))
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"


def main_figure(runs: Sequence[Mapping], set_name: str, out_base: Path, formats: Sequence[str] = ("pdf", "png"),
                width_in: float = 5.5, height_in: float = 2.8) -> list[Path]:
    """Draw the figure and save it as out_base.<format> for each format. Returns the files written.

    runs: the scores.json content of one run per condition. width_in is the text width of the NeurIPS template.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    check_runs(runs, set_name)
    runs = order_runs(runs)
    plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.linewidth": 0.6, "pdf.fonttype": 42})
    uses = {group: [u for g, u in COLUMNS if g == group] for group, _ in PANELS}
    fig, axes = plt.subplots(1, 2, figsize=(width_in, height_in), sharey=True,
                             gridspec_kw={"width_ratios": [len(uses[g]) for g, _ in PANELS], "wspace": 0.06})
    # Conditions sit side by side within each use case.
    step = 0.8 / max(len(runs), 1)
    offsets = [(i - (len(runs) - 1) / 2) * step for i in range(len(runs))]
    for ax, (group, title) in zip(axes, PANELS):
        captures = 0
        for i, s in enumerate(runs):
            result = s["sets"][set_name]
            shuffle = result.get("label_shuffle", {}).get("columns", {})
            colour, marker = STYLES.get(s["system"], OTHER_STYLE)
            for x, use in enumerate(uses[group]):
                col = f"{group} {use}"
                cell = result["views"][HEADLINE][col]
                if not cell["captures"]:
                    continue
                captures = max(captures, cell["captures"])
                at, half = x + offsets[i], step * 0.36
                # Reference lines first, so that the point is drawn over them.
                chance = result["views"][CHANCE][col]
                if chance["captures"]:
                    ax.hlines(chance["mean"], at - half, at + half, colors=MUTED, linewidth=1.0, zorder=2)
                if shuffle.get(col, {}).get("testable"):
                    ax.hlines(shuffle[col]["shuffled_mean"], at - half, at + half, colors=INK, linewidth=1.0,
                              linestyles=(0, (1, 1)), zorder=2)
                ax.errorbar(at, cell["mean"], yerr=[[cell["mean"] - cell["lo"]], [cell["hi"] - cell["mean"]]],
                            color=colour, marker=marker, markersize=4.5, markeredgecolor="white",
                            markeredgewidth=0.5, elinewidth=1.2, capsize=2, zorder=3)
        ax.set_title(f"{title} (n = {captures})" if captures else title, fontsize=8, color=INK)
        ax.set_xticks(range(len(uses[group])), [u.capitalize() for u in uses[group]])
        ax.set_xlim(-0.55, len(uses[group]) - 0.45)
        ax.set_ylim(0, 1)
        ax.yaxis.grid(True, color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, colors=MUTED)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(MUTED)
    axes[0].set_ylabel("F1, sub-technique level", color=INK)
    # Legend: the conditions, then the two reference lines.
    handles = [Line2D([], [], color=STYLES.get(s["system"], OTHER_STYLE)[0], marker=STYLES.get(s["system"], OTHER_STYLE)[1],
                      markersize=4.5, linewidth=1.2, label=system_name(s)) for s in runs]
    handles += [Line2D([], [], color=MUTED, linewidth=1.0, label="Random answer, same size"),
                Line2D([], [], color=INK, linewidth=1.0, linestyle=(0, (1, 1)), label="Shuffled labels, mean")]
    # Two legend rows: the conditions above, the reference lines below. One row is wider than the text width.
    fig.legend(handles=handles[:len(runs)], loc="lower center", ncol=len(runs), frameon=False, fontsize=7,
               handlelength=1.6, columnspacing=1.6, bbox_to_anchor=(0.5, 0.07))
    fig.legend(handles=handles[len(runs):], loc="lower center", ncol=2, frameon=False, fontsize=7,
               handlelength=1.6, columnspacing=1.6, bbox_to_anchor=(0.5, -0.01))
    fig.subplots_adjust(left=0.09, right=0.995, top=0.92, bottom=0.27)
    written = []
    for ext in formats:
        path = Path(f"{out_base}.{ext}")
        fig.savefig(path, dpi=300)
        written.append(path)
    plt.close(fig)
    return written
