"""Publication artwork from unchanged seed tables, checked against frozen sources."""
from pathlib import Path
import csv
import hashlib
import json

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.ticker import FormatStrFormatter
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evidence"
FIG = ROOT / "figures"
STEMS = [
    "v4_quality_overview", "v4_admission_quality", "v4_recovery_discovery",
    "v4_budget_quality", "v4_system_tradeoffs",
]
INK, MUTED, GRID = "#222222", "#525B64", "#E6E9ED"
BLUE, TEAL, PURPLE = "#1565D8", "#008D78", "#8056CF"
GREY, AMBER, RED = "#59616B", "#ED9400", "#DB4869"
COLORS = {
    "FULL": BLUE, "SP": TEAL, "MLP": AMBER, "CCMO": "#596B8A",
    "C-TAEA": GREY, "MOEA/D-3": PURPLE, "NSGA-II": "#449A40", "MOPSO": RED,
    "Random": GREY, "Objective": AMBER,
}
SEEDS = list(range(2031, 2041))
REPORT = json.loads((DATA / "verified_results.json").read_text(encoding="utf-8"))
V5 = json.loads((DATA / "v5" / "analysis.json").read_text(encoding="utf-8"))
AUDIT = {
    "source_data_unchanged": True, "figures": {},
    "style_reference": {
        "scope": "Compact horizontal seed/mean/range panels with lower subcaptions",
        "reference_hex": [
            "#1769AA", "#E69500", "#5F6B6D", "#8D99AE",
            "#2A9D8F", "#8E77B5", "#C45A84",
        ],
        "method_palette": COLORS,
    },
}
FONT_DIR = Path(r"C:/Windows/Fonts")
if (FONT_DIR / "times.ttf").is_file():
    for name in ["times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"]:
        font_manager.fontManager.addfont(str(FONT_DIR / name))


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


TABLES = {stem: read_csv(DATA / "plot_data" / (stem + ".csv")) for stem in STEMS}
RUNS = {
    (r["stage"], r["arm"], int(r["seed"])): float(r["hv"])
    for r in read_csv(DATA / "run_manifest.csv")
    if r["stage"] in ["V2_main", "V2_E02", "G1", "G2B"]
}


def check_value(row, stage, arm):
    assert float(row["hv"]) == RUNS[stage, arm, int(row["seed"])], row


def verify_observations():
    arms = {
        "FULL": "cap_moe_saea_u300", "SP": "strict_pure", "MLP": "cap_mlp_saea_u300",
        "CCMO": "ccmo_cached", "C-TAEA": "ctaea_cached", "MOEA/D-3": "moead3_cached",
        "NSGA-II": "nsga2_reused", "MOPSO": "mopso_reused",
    }
    for r in TABLES[STEMS[0]]:
        stage = "G1" if r["method"] == "SP" else (
            "V2_main" if r["group"] == "first" else "V2_E02")
        arm = arms[r["method"]]
        if r["group"] == "confirm" and r["method"] in ["NSGA-II", "MOPSO"]:
            arm = arm.replace("_reused", "_fresh")
        check_value(r, stage, arm)
    admission_arms = {
        "Random": "random_admission", "Objective": "objective_only",
        "SP": "strict_pure", "FULL": "full_moe_traj",
    }
    for r in TABLES[STEMS[1]]:
        check_value(r, "G1", admission_arms[r["method"]])
        assert int(r["online"]) == 1700
        assert int(r["offline"]) == (0 if r["method"] == "SP" else 300)
    recovery = {
        (r["variant_short"], r["seed"]): r
        for r in read_csv(DATA / "raw" / "REC" / "derived" / "run_level_metrics.csv")
        if r["scenario"] == "no_feasible_init"
    }
    for r in TABLES[STEMS[2]]:
        original = recovery[r["variant"], r["seed"]]
        assert r["discovered"] == original["feasible_discovered"]
        assert r["first_feasible"] == original["first_feasible_evaluation"]
        assert r["horizon"] == "1700"
    for r in TABLES[STEMS[3]]:
        method, protocol = r["method"], r["protocol"]
        if method == "FULL":
            check_value(r, "G1", "full_moe_traj")
        elif protocol == "A":
            check_value(r, "G1" if method == "SP" else "V2_main", arms[method])
        else:
            check_value(r, "G2B", {
                "SP": "strict_pure_2000", "CCMO": "ccmo_2000", "NSGA-II": "nsga2_2000",
            }[method])
        assert int(r["offline"]) == (300 if method == "FULL" else 0)
        assert int(r["online"]) == (1700 if method == "FULL" or protocol == "A" else 2000)
    full_kpi = read_csv(DATA / "raw" / "V2" / "runs" / "E05" / "representative_kpi_by_seed.csv")
    sp_kpi = read_csv(DATA / "raw" / "V3" / "G3_system" / "g3a_kpi_by_seed.csv")
    kpi = {(r["arm"], r["seed"]): r for r in full_kpi + sp_kpi}
    for r in TABLES[STEMS[4]]:
        arm = {"FULL": "cap_moe", "SP": "strict_pure", "CCMO": "ccmo_cached"}[r["method"]]
        scale = 1e-6 if r["metric"] == "f2_compute_J" else 1
        expected = float(kpi[arm, r["seed"]][r["metric"]]) * scale
        assert float(r["value"]) == expected
    expected_counts = [160, 40, 80, 80, 90]
    assert [len(TABLES[stem]) for stem in STEMS] == expected_counts


def series(stem, field="hv", **filters):
    rows = sorted(
        (r for r in TABLES[stem] if all(r[key] == value for key, value in filters.items())),
        key=lambda r: int(r["seed"]),
    )
    assert len(rows) == 10 and len({r["seed"] for r in rows}) == 10, filters
    values = np.array([float(r[field]) for r in rows])
    assert np.isfinite(values).all()
    return values


def swarm(values, extent=.065, step=.035):
    """Displace category coordinates only; never change a measured value."""
    values = np.asarray(values)
    offsets = np.zeros(len(values))
    placed = []
    for i in np.argsort(values, kind="stable"):
        candidates = [0] + [sign * step * k for k in range(1, 5) for sign in [-1, 1]]
        for offset in candidates:
            if all(abs(values[i] - values[j]) >= extent or abs(offset - offsets[j]) >= step * .99
                   for j in placed):
                offsets[i] = offset
                break
        else:
            raise ValueError("Swarm density exceeds the declared category space")
        placed.append(i)
    return offsets


def clean(ax, axis="x"):
    ax.spines[["top", "right"]].set_visible(False)
    for side in ["bottom", "left"]:
        ax.spines[side].set_visible(True)
        ax.spines[side].set_color("#434A50")
        ax.spines[side].set_linewidth(.6)
    ax.tick_params(axis="both", colors=INK, length=2.5, width=.6, pad=2.5)
    ax.set_axisbelow(True)
    ax.grid(axis=axis, color=GRID, linewidth=.55)


def panel(ax, letter, title, gap=4):
    marker = ax.annotate(
        f"({letter}) {title}", xy=(.5, 0), xycoords=ax.xaxis.label,
        xytext=(0, -gap), textcoords="offset points",
        ha="center", va="top", fontsize=8.2, fontweight="bold",
        annotation_clip=False,
    )
    marker.set_gid("panel-" + letter)


def samples(ax, values, row, color, marker="o", filled=True, interval=None):
    """Use the same marks for observations and means, retaining each interval's meaning."""
    values = np.asarray(values)
    assert len(values) == 10 and np.isfinite(values).all()
    limits = ax.get_xlim()
    assert values.min() >= limits[0] and values.max() <= limits[1], (values, limits)
    if interval is not None:
        assert limits[0] <= interval[0] <= interval[1] <= limits[1], (interval, limits)
        ax.hlines(row, *interval, color=color, linewidth=1.1, zorder=2)
    offsets = swarm(values, extent=(limits[1] - limits[0]) * .015, step=.028)
    ax.scatter(values, row + offsets, s=4, marker=marker,
               facecolors=color if filled else "white", edgecolors=color,
               linewidths=.35, alpha=.42, zorder=3)
    ax.plot(values.mean(), row, marker=marker, ms=4,
            mfc=color if filled else "white", mec=color, mew=.9, zorder=5)
    records = getattr(ax, "_sample_records", [])
    records.append({"values": values.tolist(), "mean": float(values.mean()),
                    "row": float(row), "marker": marker, "filled": filled,
                    "interval": None if interval is None else list(interval)})
    ax._sample_records = records


def save(fig, stem, description, uncertainty):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.get_size_inches()
    canvas = fig.bbox
    for legend in fig.legends:
        bounds = legend.get_window_extent(renderer)
        assert (bounds.x0 >= -1 and bounds.y0 >= -1
                and bounds.x1 <= canvas.x1 + 1 and bounds.y1 <= canvas.y1 + 1), (
                    stem, "legend exceeds canvas", bounds.extents, canvas.extents)
    panel_labels = []
    positions = [ax.get_position().bounds for ax in fig.axes]
    alignment = None
    if stem in [STEMS[0], STEMS[1], STEMS[4]]:
        assert all(np.allclose([p[0], p[2]], [positions[0][0], positions[0][2]],
                               atol=1e-10, rtol=0) for p in positions)
        centers = [ax.yaxis.label.get_window_extent(renderer).x0
                   + ax.yaxis.label.get_window_extent(renderer).width / 2
                   for ax in fig.axes]
        assert max(centers) - min(centers) <= 1.0, (stem, "y-axis titles are not aligned")
        alignment = "Shared left/right plot edges, x-label/subcaption centers and y-title column"
    for ax in fig.axes:
        assert not any(ax.get_title(loc=loc) for loc in ["left", "center", "right"]), (
            stem, "Panel titles must appear only in the lower subcaption")
        bounds = ax.get_tightbbox(renderer)
        assert (bounds.x0 >= -1 and bounds.y0 >= -1
                and bounds.x1 <= canvas.x1 + 1 and bounds.y1 <= canvas.y1 + 1), (
                    stem, bounds.extents, canvas.extents)
        for legend in fig.legends:
            for artist in ax.get_children():
                if isinstance(artist, matplotlib.text.Text) and artist.get_text():
                    assert not legend.get_window_extent(renderer).overlaps(
                        artist.get_window_extent(renderer)), (stem, "legend overlaps annotation")
        for artist in ax.texts:
            if (artist.get_gid() or "").startswith("panel-"):
                bounds = artist.get_window_extent(renderer)
                xlabel = ax.xaxis.label.get_window_extent(renderer)
                assert bounds.y1 < xlabel.y0, (stem, "panel marker is not below x-axis label")
                for other in fig.axes:
                    if other is ax:
                        continue
                    assert not bounds.overlaps(other.get_tightbbox(renderer)), (
                        stem, "panel marker overlaps another panel")
                panel_labels.append({
                    "text": artist.get_text(), "placement": "below_xlabel",
                    "gap_pt": (xlabel.y0 - bounds.y1) * 72 / fig.dpi,
                    "center_offset_pt": abs(bounds.x0 + bounds.width / 2
                                            - (ax.bbox.x0 + ax.bbox.width / 2)) * 72 / fig.dpi,
                })
    for ext in ["pdf", "svg", "png"]:
        metadata = {"CreationDate": None, "ModDate": None} if ext == "pdf" else (
            {"Date": None} if ext == "svg" else None)
        kwargs = {"metadata": metadata} if metadata is not None else {}
        fig.savefig(FIG / (stem + "." + ext), dpi=600, facecolor="white",
                    transparent=False, bbox_inches=None, **kwargs)
    AUDIT["figures"][stem] = {
        "description": description, "width_in": float(width), "height_in": float(height),
        "uncertainty": uncertainty, "seed_rows": len(TABLES[stem]),
        "source_table": f"evidence/plot_data/{stem}.csv",
        "source_sha256": hashlib.sha256((DATA / "plot_data" / (stem + ".csv")).read_bytes()).hexdigest(),
        "assets": [f"figures/{stem}.{ext}" for ext in ["pdf", "svg", "png"]],
        "panel_labels": panel_labels,
        "top_panel_titles": False,
        "visual_grammar": "horizontal observations, larger mean marker, thin interval; categorical y-axis",
        "panel_alignment": alignment,
        "axes": [{
            "xlabel": ax.get_xlabel(), "ylabel": ax.get_ylabel(),
            "xlim": list(ax.get_xlim()), "ylim": list(ax.get_ylim()),
            "position": list(ax.get_position().bounds),
            "xticklabels": [t.get_text() for t in ax.get_xticklabels()],
            "yticklabels": [t.get_text() for t in ax.get_yticklabels()],
            "left_spine_visible": ax.spines["left"].get_visible(),
            "bottom_spine_visible": ax.spines["bottom"].get_visible(),
            "sample_records": getattr(ax, "_sample_records", []),
        } for ax in fig.axes],
    }
    assert all(ax.get_xlabel() and ax.get_ylabel() for ax in fig.axes), stem
    plt.close(fig)


def quality():
    fig = plt.figure(figsize=(3.42 if (FONT_DIR / "times.ttf").exists() else 4.35, 3.55 if (FONT_DIR / "times.ttf").exists() else 3.94))
    left = fig.add_axes([.23, .61, .74, .30])
    right = fig.add_axes([.23, .16, .74, .27])
    for ax in [left, right]:
        ax.yaxis.set_label_coords(-.25, .5)
    methods = ["SP", "FULL", "MLP", "CCMO", "C-TAEA", "MOEA/D-3", "NSGA-II", "MOPSO"]
    groups = [("first", -.16, "o"), ("confirm", .16, "s")]
    left.set_xlim(.4, 1.12)
    for i, method in enumerate(methods):
        color = COLORS[method]
        for group, offset, marker in groups:
            values = series(STEMS[0], group=group, method=method)
            assert min(values) >= .4 and max(values) <= 1.12
            center = i + offset
            samples(left, values, center, color, marker, group == "first",
                    np.quantile(values, [.25, .75]))
    left.set(yticks=range(8), yticklabels=methods, ylim=(7.6, -.6),
             xlim=(.4, 1.12), xlabel="HV (unitless)", ylabel="Method")
    left.set_xticks([.4, .6, .8, 1.0])
    for label, method in zip(left.get_yticklabels(), methods):
        if method in ["FULL", "SP"]:
            label.set_fontweight("bold")
    clean(left)
    panel(left, "a", "Endpoint quality")
    baselines = list(V5["sp_external"]["first"])
    right.set_xlim(-.025, .405)
    for i, baseline in enumerate(baselines):
        color = COLORS[baseline]
        for group, offset, marker in groups:
            r = V5["sp_external"][group][baseline]
            y = i + offset
            values = series(STEMS[0], group=group, method="SP") - series(
                STEMS[0], group=group, method=baseline)
            assert np.array_equal(values, r["differences"]) and np.isclose(values.mean(), r["delta"])
            samples(right, values, y, color, marker, group == "first", r["ci"])
    right.axvline(0, color="#87929D", linestyle=(0, (4, 3)), lw=.65)
    right.set(yticks=range(5), yticklabels=baselines, ylim=(4.65, -.65),
              xlabel="HV gain (unitless)",
              ylabel="Baseline")
    right.set_xticks([0, .1, .2, .3, .4])
    clean(right)
    panel(right, "b", "SP \u2212 external baseline")
    handles = [
        Line2D([], [], marker="o", ms=4.5, color=INK, lw=0, label="Original: 2031\u20132040"),
        Line2D([], [], marker="s", ms=4.5, mfc="white", mec=INK, color=INK, lw=0,
               label="Confirmation: 2051\u20132060"),
    ]
    handles[0].set_label("Original")
    handles[1].set_label("Confirmation")
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.60, 1.015),
               ncol=2, frameon=False, handletextpad=.35, columnspacing=1.2, fontsize=8)
    save(fig, STEMS[0], "Matched horizontal seed/mean/range panels for endpoint quality and paired effects",
         "Panel a: 160 outcomes, IQR bars and means; panel b: 100 existing paired differences and pointwise paired 95% bootstrap CIs")
    AUDIT["figures"][STEMS[0]]["paired_difference_rows"] = 100


def admission():
    fig = plt.figure(figsize=(3.42 if (FONT_DIR / "times.ttf").exists() else 4.35, 2.95 if (FONT_DIR / "times.ttf").exists() else 3.42))
    top = fig.add_axes([.24, .68, .73, .27])
    bottom = fig.add_axes([.24, .17, .73, .25])
    for ax in [top, bottom]:
        ax.yaxis.set_label_coords(-.27, .5)
    methods = ["Random", "Objective", "SP", "FULL"]
    matrix = np.array([series(STEMS[1], method=m) for m in methods])
    top.set(xlim=(.56, 1.07), ylim=(3.45, -.45),
            ylabel="Admission", xlabel="HV (unitless)")
    for y, method in enumerate(methods):
        values = matrix[y]
        color = COLORS[method]
        samples(top, values, y, color, interval=np.quantile(values, [.25, .75]))
    top.set_yticks(range(4), ["Rnd", "Obj", "SP", "FULL"])
    top.set_xticks([.6, .8, 1.0])
    clean(top)
    panel(top, "a", "Admission outcomes", gap=2.5)
    contrasts = [
        (REPORT["admission"]["SP minus Random"], "SP \u2212 Rnd", TEAL, "o"),
        (REPORT["admission"]["SP minus Objective"], "SP \u2212 Obj", TEAL, "o"),
        (REPORT["full_vs_pure"]["Full minus SP: first"], "FULL \u2212 SP (O)", BLUE, "o"),
        (REPORT["full_vs_pure"]["Full minus SP: confirm"], "FULL \u2212 SP (C)", BLUE, "s"),
    ]
    bottom.set(xlim=(-.045, .385), ylim=(3.45, -.45),
               ylabel="Contrast", xlabel="HV gain (unitless)")
    for y, (record, label, color, marker) in enumerate(contrasts):
        if y < 2:
            values = matrix[2] - matrix[y]
        elif y == 2:
            values = matrix[3] - matrix[2]
        else:
            values = series(STEMS[0], group="confirm", method="FULL") - series(
                STEMS[0], group="confirm", method="SP")
        assert np.array_equal(values, record["differences"]) and np.isclose(values.mean(), record["delta"])
        samples(bottom, values, y, color, marker, marker == "o", record["ci"])
    bottom.axvline(0, color="#87929D", lw=.65, linestyle=(0, (4, 3)), zorder=2)
    bottom.set_yticks(range(4), ["SP−Rnd", "SP−Obj", "FULL−SP (O)", "FULL−SP (C)"])
    bottom.tick_params(axis="y", labelsize=7.7)
    bottom.set_xticks([0, .1, .2, .3])
    clean(bottom)
    panel(bottom, "b", "Paired effects", gap=2.5)
    save(fig, STEMS[1], "Matched horizontal outcome and paired-effect panels",
         "Top: original ten seeds, means and IQRs; bottom: 40 existing paired differences and unchanged pointwise paired CIs")
    AUDIT["figures"][STEMS[1]]["paired_difference_rows"] = 40
    AUDIT["figures"][STEMS[1]]["contrast_abbreviations"] = {
        "Rnd": "Random admission", "Obj": "Objective-only", "O": "Original", "C": "Confirmation",
        "definition_location": "Experimental evaluation prose",
    }
    AUDIT["figures"][STEMS[1]]["zero_reference"] = {
        "value": 0, "style": "light dashed vertical line",
        "meaning": "zero mean paired HV difference",
    }


def discovery():
    fig = plt.figure(figsize=(3.42 if (FONT_DIR / "times.ttf").exists() else 4.35, 1.82))
    ax = fig.add_axes([.20, .22, .76, .64])
    configs = [
        ("FULL", "Complete", BLUE, "-", 1.65),
        ("OBJECTIVE-ONLY", "Obj-only", AMBER, (0, (4, 2)), 1.15),
        ("RISK-ONLY", "Primary", TEAL, (0, (4, 1.5, 1, 1.5)), 1.05),
        ("NO-REPAIR", "No-rec.", RED, (0, (1.3, 1.3)), 1.65),
    ]
    handles = []
    for variant, label, color, style, width in configs:
        rows = [r for r in TABLES[STEMS[2]] if r["variant"] == variant]
        assert len(rows) == 20
        hits = sorted(float(r["first_feasible"]) for r in rows if r["discovered"] == "True")
        x = [0] + hits + [1700]
        y = [0] + list(np.arange(1, len(hits) + 1) / 20) + [len(hits) / 20]
        handle, = ax.step(x, y, where="post", label=label, color=color, linestyle=style,
                          lw=width, zorder=5 if variant == "FULL" else 3)
        handles.append(handle)
    ax.text(1655, .94, "18/20", color=BLUE, fontsize=8.6, fontweight="bold", ha="right")
    ax.text(1655, .245, "4/20", color=RED, fontsize=8.6, fontweight="bold", ha="right")
    ax.set(xlim=(0, 1700), ylim=(0, 1.02), ylabel="Feasible discovery (%)",
           xlabel="Complete records (count)")
    ax.set_xticks([0, 500, 1000, 1700])
    ax.set_yticks([0, .25, .5, .75, 1], ["0", "25", "50", "75", "100"])
    clean(ax, axis="y")
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.56, 1.02),
               ncol=4, frameon=False, handlelength=1.45, columnspacing=.75,
               handletextpad=.35, fontsize=7.7)
    save(fig, STEMS[2], "Empirical step curves with direct labels for the main recovery contrast",
         "Observed discovery fractions among twenty paired runs; undiscovered runs remain censored at 1700")
    AUDIT["figures"][STEMS[2]]["legend_rows"] = 1
    AUDIT["figures"][STEMS[2]]["legend_abbreviations"] = {
        "Obj-only": "Objective-only", "Primary": "Primary-only", "No-rec.": "No-recovery",
    }


def budget():
    fig = plt.figure(figsize=(3.42 if (FONT_DIR / "times.ttf").exists() else 4.35, 1.85))
    ax = fig.add_axes([.22, .24, .75, .61])
    methods = ["FULL", "SP", "CCMO", "NSGA-II"]
    ax.set(xlim=(.48, 1.12), ylim=(3.5, -.5))
    for y, method in enumerate(methods):
        a = series(STEMS[3], method=method, protocol="A")
        b = series(STEMS[3], method=method, protocol="B")
        color = COLORS[method]
        for values, offset, marker, filled in [(a, -.16, "o", False), (b, .16, "s", True)]:
            sd = values.std(ddof=1)
            samples(ax, values, y + offset, color, marker, filled,
                    [values.mean() - sd, values.mean() + sd])
    ax.set(yticks=range(4), yticklabels=methods, ylim=(3.45, -.45),
           xlabel="HV (unitless)", ylabel="Method")
    ax.set_xticks([.6, .8, 1.0])
    clean(ax)
    handles = [
        Line2D([], [], marker="o", ms=4.5, color=INK, mfc="white", lw=0, label="A: 1700 online"),
        Line2D([], [], marker="s", ms=4.5, color=INK, lw=0, label="B: 2000 total"),
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.58, 1.02),
               ncol=2, frameon=False, fontsize=8, handletextpad=.35, columnspacing=1.0)
    save(fig, STEMS[3], "Horizontal seed/mean/SD panels under paired budget protocols",
         "80 observed endpoints, means and sample SD; FULL runs reused and protocols defined in prose")


def system():
    fig = plt.figure(figsize=(3.42 if (FONT_DIR / "times.ttf").exists() else 4.35, 3.25))
    axes = [fig.add_axes([.22, bottom, .75, .15]) for bottom in [.82, .49, .16]]
    for ax in axes:
        ax.yaxis.set_label_coords(-.22, .5)
    for letter, ax, (metric, unit, title, limits, ticks) in zip("abc", axes, [
        ("raw_latency_mean_ms", "ms", "Latency", (25, 44), [25, 30, 35, 40]),
        ("f2_compute_J", "MJ", "Compute energy", (.5, 3.3), [1, 2, 3]),
        ("cloud_input_data_MB", "MB", "Cloud input", (5, 17), [5, 10, 15]),
    ]):
        means = {}
        ax.set(xlim=limits, ylim=(2.4, -.4), xlabel=f"{title} ({unit})", ylabel="Method")
        for y, method in enumerate(["FULL", "SP", "CCMO"]):
            values = series(STEMS[4], "value", method=method, metric=metric)
            assert min(values) >= limits[0] and max(values) <= limits[1]
            color = COLORS[method]
            sd = values.std(ddof=1)
            samples(ax, values, y, color, interval=[values.mean() - sd, values.mean() + sd])
            means[method] = float(values.mean())
        change = 100 * (means["FULL"] / means["CCMO"] - 1)
        ax.set(yticks=range(3), yticklabels=["FULL", "SP", "CCMO"])
        ax.set_xticks(ticks)
        clean(ax)
        panel(ax, letter, title, gap=2.5)
    save(fig, STEMS[4], "Aligned horizontal seed/mean/SD panels with distinct physical-unit axes",
         "90 unchanged representative outcomes, arithmetic means and sample SD")


def main():
    verify_observations()
    source_hashes = {
        str(p.relative_to(DATA)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (DATA / "plot_data").glob("*.csv")
    }
    with plt.rc_context({
        "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"] if (FONT_DIR / "times.ttf").exists() else ["DejaVu Serif"],
        "font.size": 8.5, "axes.labelsize": 8.5, "axes.labelcolor": INK,
        "text.color": INK, "xtick.labelsize": 8, "ytick.labelsize": 8.3,
        "axes.unicode_minus": True, "pdf.fonttype": 42, "ps.fonttype": 42,
        "svg.fonttype": "none", "svg.hashsalt": "CAP-axes-layout-20261103",
        "savefig.bbox": None, "figure.facecolor": "white", "axes.facecolor": "white",
        "path.simplify": False,
    }):
        quality()
        admission()
        budget()
    assert source_hashes == {
        str(p.relative_to(DATA)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (DATA / "plot_data").glob("*.csv")
    }
    AUDIT["source_table_sha256"] = source_hashes
    AUDIT["software"] = {"matplotlib": matplotlib.__version__, "numpy": np.__version__}
    AUDIT["main_marker_palette"] = COLORS
    AUDIT["paired_statistics_sha256"] = hashlib.sha256(
        (DATA / "paired_statistics.csv").read_bytes()).hexdigest()
    AUDIT["v5_analysis_sha256"] = hashlib.sha256((DATA / "v5" / "analysis.json").read_bytes()).hexdigest()
    AUDIT["references"] = [
        "https://arxiv.org/abs/1711.07907",
        "https://github.com/K-Dense-AI/scientific-agent-skills/tree/main/skills/scientific-visualization",
        "https://github.com/K-Dense-AI/scientific-agent-skills/tree/main/skills/matplotlib",
    ]
    (DATA / "figure_redesign_manifest.json").write_text(json.dumps(AUDIT, indent=2), encoding="utf-8")
    print("Drew Figures 2, 3 and 5 after checking the plot inputs.")


if __name__ == "__main__":
    main()
