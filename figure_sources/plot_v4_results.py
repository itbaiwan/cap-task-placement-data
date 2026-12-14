"""Reproduce five result dimensions exclusively from frozen verified evidence."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evidence"
FIG = ROOT / "figures"
FONT = Path(r"C:/Windows/Fonts/times.ttf")
if FONT.exists():
    from matplotlib import font_manager
    for name in ["times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"]:
        font_manager.fontManager.addfont(str(FONT.with_name(name)))
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8.5,
    "xtick.labelsize": 7.5, "ytick.labelsize": 8, "legend.fontsize": 7.3,
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": .65, "lines.linewidth": 1.1,
    "svg.hashsalt": "CAP-V4-feedback-20261102",
})
report = json.loads((DATA / "verified_results.json").read_text(encoding="utf-8"))
PLOT_DATA = DATA / "plot_data"
PLOT_DATA.mkdir(exist_ok=True)
figure_manifest = {}


def save(fig, name):
    if __import__("os").getenv("CAP_TABLES_ONLY"):
        plt.close(fig)
        return
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=.025,
                metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(FIG / f"{name}.svg", bbox_inches="tight", pad_inches=.025,
                metadata={"Date": None})
    fig.savefig(FIG / f"{name}.png", dpi=250, bbox_inches="tight", pad_inches=.025)
    plt.close(fig)


def export(name, data, description):
    with (PLOT_DATA / f"{name}.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    figure_manifest[name] = {
        "description": description, "rows": len(data),
        "data": f"evidence/plot_data/{name}.csv",
        "assets": [f"figures/{name}.{ext}" for ext in ["pdf", "svg", "png"]],
    }


with (DATA / "run_manifest.csv").open(encoding="utf-8") as handle:
    runs = [r for r in csv.DictReader(handle) if r["stage"] in
            ["V2_main", "V2_E02", "G1", "G2B"]]
run_index = {(r["stage"], r["arm"], int(r["seed"])): r for r in runs}
assert len(run_index) == len(runs)


def values(stage, arm, seeds):
    result = np.array([float(run_index[stage, arm, seed]["hv"]) for seed in seeds])
    assert np.isfinite(result).all() and len(result) == 10
    return result


def box(ax, x, data, color, width=.52, jitter=.10):
    ax.boxplot(data, positions=[x], widths=width, patch_artist=True,
               manage_ticks=False, showfliers=False,
               boxprops={"facecolor": color, "edgecolor": color, "alpha": .22},
               medianprops={"color": "#222222", "linewidth": .8},
               whiskerprops={"color": color, "linewidth": .7},
               capprops={"color": color, "linewidth": .7})
    ax.scatter(x + np.linspace(-jitter, jitter, len(data)), data,
               s=7, color=color, alpha=.72, linewidths=0, zorder=3)
    ax.plot(x, np.mean(data), "D", ms=3.1, mfc="white", mec=color, mew=.8, zorder=4)


groups = [
    ("first", "Original (2031–2040)", list(range(2031, 2041)), "#287FB5"),
    ("confirm", "Confirmation (2051–2060)", list(range(2051, 2061)), "#189F94"),
]
methods = [
    ("FULL", "cap_moe_saea_u300", "cap_moe_saea_u300"),
    ("SP", "strict_pure", "strict_pure"),
    ("MLP", "cap_mlp_saea_u300", "cap_mlp_saea_u300"),
    ("CCMO", "ccmo_cached", "ccmo_cached"),
    ("C-TAEA", "ctaea_cached", "ctaea_cached"),
    ("MOEA/D-3", "moead3_cached", "moead3_cached"),
    ("NSGA-II", "nsga2_reused", "nsga2_fresh"),
    ("MOPSO", "mopso_reused", "mopso_fresh"),
]
fig, axes = plt.subplots(1, 2, figsize=(7.05, 2.63), gridspec_kw={"width_ratios": [1.24, 1]})
quality_data = []
for group_index, (tag, group_label, seeds, color) in enumerate(groups):
    for i, (label, original_arm, confirm_arm) in enumerate(methods):
        stage = "G1" if label == "SP" else ("V2_main" if tag == "first" else "V2_E02")
        arm = original_arm if tag == "first" else confirm_arm
        data = values(stage, arm, seeds)
        expected = next(r for r in report["main"] if r["method"] ==
                        ("STRICT-PURE" if label == "SP" else label))
        assert abs(float(data.mean()) - expected[f"{tag}_mean"]) < 1e-12
        box(axes[0], i + (-.17 if group_index == 0 else .17), data,
            color, width=.27, jitter=.07)
        quality_data.extend({"group": tag, "method": label, "seed": seed, "hv": float(v)}
                            for seed, v in zip(seeds, data))
    family = report["main_families"][tag]
    for y, (label, r) in enumerate(family.items()):
        pos = y + (-.15 if group_index == 0 else .15)
        axes[1].hlines(pos, *r["ci"], color=color, linewidth=1.2)
        axes[1].plot(r["delta"], pos, "o", ms=3.4, color=color)
    axes[0].plot([], [], "o", color=color, ms=3, label=group_label)
axes[0].set_xticks(range(len(methods)), [m[0] for m in methods], rotation=36, ha="right")
axes[0].set(xlim=(-.6, 7.6), ylim=(.40, 1.15), ylabel="Endpoint HV")
assert all(.40 < r["hv"] < 1.15 for r in quality_data)
axes[0].set_title("(a) Endpoint quality", loc="left", fontweight="bold")
axes[0].legend(loc="upper left", frameon=False, ncol=2, fontsize=6.7,
               columnspacing=.7, handletextpad=.3, borderaxespad=.2)
axes[0].grid(axis="y", alpha=.14)
axes[1].set_yticks(range(5), list(report["main_families"]["first"]))
axes[1].invert_yaxis()
axes[1].axvline(0, color=".45", linestyle="--", linewidth=.7)
axes[1].set(xlim=(-.01, .34), xlabel="Paired HV difference (FULL − comparator)")
axes[1].set_title("(b) Paired differences", loc="left", fontweight="bold")
axes[1].grid(axis="x", alpha=.14)
fig.subplots_adjust(left=.07, right=.985, bottom=.24, top=.91, wspace=.34)
save(fig, "v4_quality_overview")
export("v4_quality_overview", quality_data, "Protocol A, eight methods and two ten-seed groups")
figure_manifest["v4_quality_overview"]["paired_effects"] = "evidence/paired_statistics.csv"

fig, ax = plt.subplots(figsize=(3.42, 2.35))
admission_data = []
for x, (label, arm, color) in enumerate([
    ("Random", "random_admission", "#777777"),
    ("Objective", "objective_only", "#D69A36"),
    ("SP", "strict_pure", "#189F94"),
    ("FULL", "full_moe_traj", "#287FB5"),
]):
    seeds = groups[0][2]
    data = values("G1", arm, seeds)
    box(ax, x, data, color)
    admission_data.extend({"method": label, "seed": seed, "hv": float(v),
                           "online": 1700, "offline": 0 if label == "SP" else 300}
                          for seed, v in zip(seeds, data))
ax.set_xticks(range(4), ["Random", "Objective", "SP", "FULL"])
ax.set(xlim=(-.6, 3.6), ylabel="Endpoint HV")
ax.grid(axis="y", alpha=.14)
fig.subplots_adjust(left=.16, right=.98, bottom=.15, top=.97)
save(fig, "v4_admission_quality")
export("v4_admission_quality", admission_data, "Admission configurations, original ten paired seeds")

with (DATA / "raw" / "REC" / "derived" / "run_level_metrics.csv").open(encoding="utf-8-sig") as f:
    rows = [r for r in csv.DictReader(f) if r["scenario"] == "no_feasible_init"]
fig, ax = plt.subplots(figsize=(3.42, 2.45))
for variant, label, color, style in [
    ("FULL", "Complete (18/20)", "#287FB5", "-"),
    ("OBJECTIVE-ONLY", "Objective-only (17/20)", "#189F94", "--"),
    ("RISK-ONLY", "Primary-only (18/20)", "#D69A36", "-."),
    ("NO-REPAIR", "No-recovery (4/20)", "#555555", ":"),
]:
    selected = [r for r in rows if r["variant_short"] == variant]
    assert len(selected) == 20
    discovered = sorted(float(r["first_feasible_evaluation"]) for r in selected
                        if r["feasible_discovered"] == "True")
    x = [0] + discovered + [1700]
    y = [0] + [i/20 for i in range(1, len(discovered)+1)] + [len(discovered)/20]
    ax.step(x, y, where="post", label=label, color=color, linestyle=style)
ax.set(xlim=(0, 1700), ylim=(0, 1.02), xlabel="Complete-evaluation acquisitions",
       ylabel="Probability of feasible-record discovery")
ax.set_xticks([0, 400, 800, 1200, 1700])
ax.set_yticks([0, .25, .5, .75, 1])
ax.grid(alpha=.14)
ax.legend(loc="upper left", frameon=False)
fig.subplots_adjust(left=.17, right=.98, bottom=.19, top=.97)
save(fig, "v4_recovery_discovery")
export("v4_recovery_discovery", [
    {"variant": r["variant_short"], "seed": r["seed"],
     "discovered": r["feasible_discovered"], "first_feasible": r["first_feasible_evaluation"],
     "horizon": 1700} for r in rows
], "Separate frozen recovery protocol, four configurations and twenty paired seeds")

fig, ax = plt.subplots(figsize=(3.42, 2.40))
budget_data = []
seeds = groups[0][2]
for x, (label, stage_a, arm_a, arm_b) in enumerate([
    ("FULL", "G1", "full_moe_traj", "full_moe_traj"),
    ("SP", "G1", "strict_pure", "strict_pure_2000"),
    ("CCMO", "V2_main", "ccmo_cached", "ccmo_2000"),
    ("NSGA-II", "V2_main", "nsga2_reused", "nsga2_2000"),
]):
    a = values(stage_a, arm_a, seeds)
    b = a.copy() if label == "FULL" else values("G2B", arm_b, seeds)
    for offset, tag, data, color, marker in [
        (-.13, "A: 1700 online", a, "#287FB5", "o"),
        (.13, "B: 2000 total", b, "#189F94", "D"),
    ]:
        ax.errorbar(x+offset, data.mean(), yerr=data.std(ddof=1),
                    color=color, marker=marker, ms=3.8, capsize=2, elinewidth=.9,
                    linestyle="none", label=tag if x == 0 else None)
        budget_data.extend({"protocol": tag[0], "method": label, "seed": seed, "hv": float(v),
                            "online": 1700 if label == "FULL" or tag[0] == "A" else 2000,
                            "offline": 300 if label == "FULL" else 0}
                           for seed, v in zip(seeds, data))
ax.set_xticks(range(4), ["FULL", "SP", "CCMO", "NSGA-II"])
ax.set(xlim=(-.6, 3.6), ylim=(.45, 1.12), ylabel="Endpoint HV")
ax.legend(loc="upper right", frameon=False, fontsize=7.1)
ax.grid(axis="y", alpha=.14)
fig.subplots_adjust(left=.16, right=.98, bottom=.15, top=.98)
save(fig, "v4_budget_quality")
export("v4_budget_quality", budget_data,
       "Endpoint budgets only; FULL uses the same runs in A and B; bars are sample SD")

with (DATA / "raw" / "V2" / "runs" / "E05" / "representative_kpi_by_seed.csv").open(encoding="utf-8-sig") as f:
    kpi_full = list(csv.DictReader(f))
with (DATA / "raw" / "V3" / "G3_system" / "g3a_kpi_by_seed.csv").open(encoding="utf-8-sig") as f:
    kpi_sp = list(csv.DictReader(f))
fig, axes = plt.subplots(3, 1, figsize=(3.42, 3.65), sharex=True)
system_data = []
for ax, (metric, scale, unit, title) in zip(axes, [
    ("raw_latency_mean_ms", 1, "ms", "(a) Latency"),
    ("f2_compute_J", 1e-6, "MJ", "(b) Compute energy"),
    ("cloud_input_data_MB", 1, "MB", "(c) Cloud input"),
]):
    for x, (label, arm, source, color) in enumerate([
        ("FULL", "cap_moe", kpi_full, "#287FB5"),
        ("SP", "strict_pure", kpi_sp, "#189F94"),
        ("CCMO", "ccmo_cached", kpi_full, "#777777"),
    ]):
        selected = sorted((r for r in source if r["arm"] == arm), key=lambda r: int(r["seed"]))
        assert [int(r["seed"]) for r in selected] == seeds
        data = np.array([float(r[metric])*scale for r in selected])
        assert np.isfinite(data).all()
        assert abs(float(data.mean()) - report["kpi"][label][metric]*scale) < 1e-10
        box(ax, x, data, color)
        system_data.extend({"method": label, "seed": r["seed"], "metric": metric,
                            "unit": unit, "value": float(v)} for r, v in zip(selected, data))
    ax.set_title(title, loc="left", fontweight="bold", pad=3)
    ax.set_ylabel(unit)
    ax.grid(axis="y", alpha=.14)
axes[-1].set_xticks(range(3), ["FULL", "SP", "CCMO"])
axes[-1].set_xlim(-.6, 2.6)
fig.subplots_adjust(left=.17, right=.98, bottom=.08, top=.96, hspace=.47)
save(fig, "v4_system_tradeoffs")
export("v4_system_tradeoffs", system_data, "Same-rule representatives, original ten paired seeds")
(DATA / "figure_manifest.json").write_text(json.dumps(figure_manifest, indent=2), encoding="utf-8")
print("Exported five plot-data CSV files.")
