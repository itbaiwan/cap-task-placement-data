"""V37 figures: two-panel recovery discovery (Figure 4) and system trade-offs (Figure 6).

Reads only archived plot data inside the project; run from any directory:
    python figure_sources/plot_v37_figures.py
"""
import csv
from pathlib import Path
from statistics import mean, stdev

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator

PROJECT = Path(__file__).resolve().parents[1]
FIGURES = PROJECT / "figures"
HORIZON = 1700
INK, GRID, AXIS = "#222222", "#E6E9ED", "#3B424A"
BLUE, AMBER, TEAL, RED = "#1565D8", "#ED9400", "#008D78", "#DB4869"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save(fig, stem):
    for ext in ("pdf", "png"):
        fig.savefig(FIGURES / f"{stem}.{ext}", dpi=360, facecolor="white")
    plt.close(fig)


def recovery():
    seeds = set(range(3101, 3121))
    learned = read_csv(PROJECT / "evidence" / "plot_data" / "v4_recovery_discovery.csv")
    pure = [r for r in read_csv(PROJECT / "evidence" / "v36" / "recovery_runs.csv")
            if r["experiment"] == "A"]
    dotted = (0, (1.3, 1.3))
    panels = [
        ("(a) Learned configuration", learned, "variant", "True", [
            ("FULL", "Complete", BLUE, "-", 1.65, 18),
            ("OBJECTIVE-ONLY", "Obj-only", AMBER, (0, (4, 2)), 1.15, None),
            ("RISK-ONLY", "Primary", TEAL, (0, (4, 1.5, 1, 1.5)), 1.05, None),
            ("NO-REPAIR", "No-rec.", RED, dotted, 1.65, 4)]),
        ("(b) Constraint-only configuration", pure, "arm", "1", [
            ("A_sp", "SP", BLUE, "-", 1.65, 18),
            ("A_sp_norec", "SP No-rec.", RED, dotted, 1.65, 3)]),
    ]
    fig, axes = plt.subplots(2, 1, figsize=(3.35, 3.35) if Path("C:/Windows/Fonts/times.ttf").exists() else (4.1, 3.9), sharex=True, sharey=True)
    fig.subplots_adjust(left=.16, right=.925, bottom=.135, top=.85, hspace=.62)
    for ax, (title, rows, key, flag, styles) in zip(axes, panels):
        handles = []
        for arm, label, color, dash, width, expected in styles:
            selected = [r for r in rows if r[key] == arm]
            assert {int(r["seed"]) for r in selected} == seeds and len(selected) == 20, arm
            hits = sorted(float(r["first_feasible"]) for r in selected if r["discovered"] == flag)
            assert all(0 <= h <= HORIZON for h in hits)
            assert expected is None or len(hits) == expected, (arm, len(hits))
            levels = [100 * k / 20 for k in range(len(hits) + 1)]
            line, = ax.step([0, *hits, HORIZON], [*levels, levels[-1]], where="post",
                            label=label, color=color, linestyle=dash, lw=width,
                            zorder=5 if dash == "-" else 3)
            handles.append(line)
            if expected is not None:
                ax.text(1655, levels[-1] + 3.2, f"{len(hits)}/20", color=color,
                        fontsize=8.6, fontweight="bold", ha="right", va="bottom")
        ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, 1.0),
                  ncol=len(handles), frameon=False, handlelength=1.45, columnspacing=.75,
                  handletextpad=.35, fontsize=7.7, borderaxespad=0)
        ax.set(xlim=(0, HORIZON), ylim=(0, 103), xticks=[0, 500, 1000, HORIZON],
               yticks=[0, 25, 50, 75, 100])
        ax.grid(axis="y", color=GRID, linewidth=.65)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(length=2.5, width=.6, pad=2)
        ax.text(.5, 1.25, title, transform=ax.transAxes, ha="center", va="bottom",
                fontsize=8.4)
    axes[-1].set_xlabel("Complete records (count)")
    fig.text(.045, .4825, "Feasible discovery (%)", rotation=90, ha="center", va="center")
    save(fig, "v7_recovery_discovery")


def system():
    rows = read_csv(PROJECT / "evidence" / "plot_data" / "v4_system_tradeoffs.csv")
    methods = ["FULL", "SP", "CCMO"]
    colors = ["#0878E8", "#009970", "#DA6400"]
    fills = ["#EDF6FF", "#E8FAF2", "#FFF2E5"]
    hatches = ["///", "\\\\\\", "xxx"]
    metrics = [
        ("raw_latency_mean_ms", "ms", "Mean latency", [0, 10, 20, 30, 40, 50]),
        ("f2_compute_J", "MJ", "Compute energy", [0, 1, 2, 3]),
        ("cloud_input_data_MB", "MB", "Cloud input", [0, 4, 8, 12, 16]),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 1.95) if Path("C:/Windows/Fonts/times.ttf").exists() else (8.4, 2.25), sharey=True)
    fig.subplots_adjust(left=.085, right=.985, bottom=.235, top=.80, wspace=.16)
    for i, (ax, (metric, unit, title, ticks)) in enumerate(zip(axes, metrics)):
        upper = 0
        for y, (method, color, fill, hatch) in enumerate(zip(methods, colors, fills, hatches)):
            matched = [r for r in rows if r["metric"] == metric and r["method"] == method]
            assert {int(r["seed"]) for r in matched} == set(range(2031, 2041)), (metric, method)
            assert len(matched) == 10 and {r["unit"] for r in matched} == {unit}
            values = [float(r["value"]) for r in matched]
            m, s = mean(values), stdev(values)
            upper = max(upper, m + s)
            ax.barh(y, m, xerr=s, height=.54, facecolor=fill, edgecolor=color, hatch=hatch,
                    linewidth=.85, zorder=3,
                    error_kw={"ecolor": "#343C44", "elinewidth": .8, "capsize": 2.2})
        ax.set(xlim=(0, max(upper * 1.08, ticks[-1] * 1.04)), ylim=(2.65, -.65),
               xlabel=f"({chr(97 + i)}) {title} ({unit})", yticks=range(3), yticklabels=methods)
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.grid(axis="x", color=GRID, linewidth=.65)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.tick_params(axis="x", length=2.5, width=.6, pad=2)
    fig.legend(handles=[Patch(label=m, facecolor=f, edgecolor=c, hatch=h)
                        for m, c, f, h in zip(methods, colors, fills, hatches)],
               loc="upper center", bbox_to_anchor=(.535, 1.0), ncols=3, frameon=False,
               handlelength=2.1, columnspacing=1.6)
    save(fig, "v7_system_tradeoffs")


def configure():
    for name in ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"):
        font = Path(r"C:/Windows/Fonts") / name
        if font.is_file():
            font_manager.fontManager.addfont(str(font))
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
        "font.size": 8.6, "pdf.fonttype": 42, "axes.edgecolor": AXIS, "axes.linewidth": .65,
        "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
        "hatch.linewidth": .7,
    })


if __name__ == "__main__":
    configure()
    recovery()
    system()
