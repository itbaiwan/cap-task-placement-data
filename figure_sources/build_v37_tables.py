"""V37 tables and numbers for the corrected heuristic and seeded-search batch.

Inputs (read-only):
  * corrected unified batch: <RAW>/unified_1700/units/<arm>_s<seed>/result.json
  * WS+ under the common record and endpoint rules: evidence/v37/ws_plus_capped/
  * unseeded SP endpoints and the recovery runs archived for V36: evidence/v36/

Outputs: tables/v7_*.tex, v37_numbers.tex, evidence/v37/run_level.csv and
evidence/v37/statistics.json.

    python figure_sources/build_v37_tables.py [RAW]
"""
import csv
import itertools
import json
import math
import random
import re
import statistics
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "evidence/raw/V3"
UNITS = RAW / "unified_1700" / "units"
EVID = PROJECT / "evidence" / "v37"
GROUPS = {"Orig": list(range(2031, 2041)), "Conf": list(range(2051, 2061))}
SEEDS = GROUPS["Orig"] + GROUPS["Conf"]
BUDGET, BOOT_N, BOOT_SEED = 1700, 20000, 91723

# key -> (raw arm, table label)
SEARCH = {"Nsga": ("nsga2", "NSGA-II+H"), "Rnd": ("rand_adm", "RND+H"),
          "NoRec": ("no_rec", "NoRec+H"), "SPH": ("main", "SP+H"),
          "Ccmo": ("ccmo", "CCMO+H")}
CONSTRUCT = {"EDF": ("edf_greedy", "EDF-Greedy"), "WSR": ("wsr_full", "WSR")}
INFEASIBLE = ["min_energy_greedy", "least_loaded", "random_placement"]
CONTRASTS = ["Rnd", "NoRec", "Nsga", "Ccmo", "WSP", "WSR"]
LABEL = {**{k: v[1] for k, v in {**SEARCH, **CONSTRUCT}.items()}, "WSP": "WS+", "SP": "SP"}


def load(arm, seed):
    row = json.loads((UNITS / f"{arm}_s{seed}" / "result.json").read_text(encoding="utf-8-sig"))
    assert (row["arm"], row["seed"], row["status"]) == (arm, seed, "completed"), (arm, seed)
    return row


def percentile(values, q):
    pos = (len(values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def bootstrap_ci(diffs):
    rng = random.Random(BOOT_SEED)
    n = len(diffs)
    means = sorted(sum(rng.choice(diffs) for _ in range(n)) / n for _ in range(BOOT_N))
    return percentile(means, 0.025), percentile(means, 0.975)


def sign_flip_p(diffs):
    observed = abs(sum(diffs))
    hits = sum(abs(sum(d * s for d, s in zip(diffs, signs))) >= observed - 1e-12
               for signs in itertools.product((1.0, -1.0), repeat=len(diffs)))
    return hits / 2 ** len(diffs)


def holm(pvalues):
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    adjusted, running = [0.0] * len(pvalues), 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (len(pvalues) - rank) * pvalues[index]))
        adjusted[index] = running
    return adjusted


def mean_sd(values):
    return f"${statistics.mean(values):.4f}\\pm{statistics.stdev(values):.4f}$"


def main():
    EVID.mkdir(parents=True, exist_ok=True)
    hv, nd, records, env_hash = {}, {}, {}, {}
    for key, (arm, _) in {**SEARCH, **CONSTRUCT}.items():
        rows = {s: load(arm, s) for s in SEEDS}
        hv[key] = {s: float(r["endpoint_hv"]) for s, r in rows.items()}
        nd[key] = {s: int(r["feasible_nd_count"]) for s, r in rows.items()}
        records[key] = {s: (1 if key == "EDF" else int(r["total_records"]))
                        for s, r in rows.items()}
        env_hash[key] = {s: r["environment_hash"] for s, r in rows.items()}
        if key in SEARCH:
            assert set(records[key].values()) == {BUDGET}, key
    main_rows = {s: load("main", s) for s in SEEDS}
    seed_records = {s: int(r["seed_records"]) for s, r in main_rows.items()}
    for s in SEEDS:
        assert len({env_hash[k][s] for k in env_hash}) == 1, s
        assert len({load(arm, s)["initial_population_hash"] for arm, _ in SEARCH.values()}) == 1, s
        assert all(load(arm, s)["sanity_wsr_in_init"] for arm, _ in SEARCH.values()), s
        assert all(load(arm, s)["feasible_nd_count"] == 0 for arm in INFEASIBLE), s

    hv["WSP"], nd["WSP"], records["WSP"] = {}, {}, {}
    for s in SEEDS:
        row = json.loads((EVID / "ws_plus_capped" / f"ws_plus_capped_s{s}.json").read_text(
            encoding="utf-8"))
        assert row["seed"] == s and row["environment_hash"] == env_hash["SPH"][s], s
        assert row["distinct_records_used"] <= BUDGET and row["endpoint_nd_count"] <= 80, s
        hv["WSP"][s], nd["WSP"][s] = float(row["endpoint_hv"]), int(row["endpoint_nd_count"])
        records["WSP"][s] = int(row["distinct_records_used"])

    with (PROJECT / "evidence" / "v36" / "run_level_hv.csv").open(encoding="utf-8") as handle:
        sp_rows = [r for r in csv.DictReader(handle) if r["arm"] == "SP"]
    hv["SP"] = {int(r["seed"]): float(r["hv"]) for r in sp_rows}
    nd["SP"] = {int(r["seed"]): int(r["feasible_nd"]) for r in sp_rows}
    records["SP"] = {s: BUDGET for s in SEEDS}
    assert set(hv["SP"]) == set(SEEDS)
    assert all(nd[k][s] > 0 for k in hv for s in SEEDS), "an arm is infeasible on some snapshot"

    order = ["EDF", "WSR", "WSP", "Nsga", "Rnd", "NoRec", "SPH", "Ccmo", "SP"]
    with (EVID / "run_level.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["arm", "seed", "endpoint_hv", "feasible_nd", "records"])
        for key in order:
            for s in SEEDS:
                writer.writerow([LABEL[key], s, repr(hv[key][s]), nd[key][s], records[key][s]])

    # ------------------------------------------------------------ contrasts
    family = []
    for group, seeds in GROUPS.items():
        for key in CONTRASTS:
            diffs = [hv["SPH"][s] - hv[key][s] for s in seeds]
            lo, hi = bootstrap_ci(diffs)
            family.append({"group": group, "second": key, "mean": statistics.mean(diffs),
                           "ci": [lo, hi], "w": sum(d > 1e-12 for d in diffs),
                           "t": sum(abs(d) <= 1e-12 for d in diffs),
                           "l": sum(d < -1e-12 for d in diffs), "p": sign_flip_p(diffs)})
    for row, adjusted in zip(family, holm([r["p"] for r in family])):
        row["p_holm"] = adjusted
    wsr_vs_sp = [hv["WSR"][s] - hv["SP"][s] for s in SEEDS]
    ws50 = sum(load("ws_greedy_50", s)["feasible_nd_count"] > 0 for s in SEEDS)
    repair = {g: statistics.mean(main_rows[s]["repair_exact_evaluations"] for s in seeds)
              for g, seeds in GROUPS.items()}
    stats = {
        "family": family,
        "group_means": {LABEL[k]: {g: statistics.mean(hv[k][s] for s in seeds)
                                   for g, seeds in GROUPS.items()} for k in order},
        "wsr_minus_unseeded_sp": {"mean": statistics.mean(wsr_vs_sp),
                                  "wins": sum(d > 0 for d in wsr_vs_sp)},
        "ws_greedy_50_feasible_snapshots": ws50,
        "seed_records": [min(seed_records.values()), max(seed_records.values())],
        "ws_plus_records": [min(records["WSP"].values()), max(records["WSP"].values())],
        "sp_h_recovery_records_mean": repair,
    }
    (EVID / "statistics.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")

    # --------------------------------------------------------------- tables
    def span(values):
        lo, hi = min(values), max(values)
        return str(lo) if lo == hi else f"{lo}--{hi}"

    def summary(key):
        cells = [LABEL[key], span(records[key].values())]
        cells += [mean_sd([hv[key][s] for s in seeds]) for seeds in GROUPS.values()]
        cells.append(f"{statistics.mean(nd[key].values()):.1f}")
        return " & ".join(cells) + r" \\"

    body = "\n".join([*map(summary, order[:3]), r"\midrule", *map(summary, order[3:8]),
                      r"\midrule", summary("SP")])
    (PROJECT / "tables" / "v7_seeded.tex").write_text(r"""\begin{table}[!htp]
\centering
\caption{Heuristic constructions and +H searches: complete records,
endpoint HV (mean $\pm$ sample SD), and mean feasible-ND size. All listed
methods are feasible in all 20 snapshots.}
\label{tab:heuristics}
\footnotesize
\setlength{\tabcolsep}{1pt}
\renewcommand{\arraystretch}{1.05}
\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lrrrr@{}}
\toprule
Method & Records & HV: 2031--2040 & HV: 2051--2060 & ND \\
\midrule
""" + body + r"""
\bottomrule
\end{tabular*}
\end{table}
""", encoding="utf-8")

    def contrast(row):
        delta = "0.0000" if abs(row["mean"]) < 5e-5 else f"{row['mean']:+.4f}"
        return (f"SP+H $-$ {LABEL[row['second']]} & {delta} & "
                f"[{row['ci'][0]:+.4f}, {row['ci'][1]:+.4f}] & "
                f"{row['w']}/{row['t']}/{row['l']} & {row['p_holm']:.4f} \\\\")

    blocks = []
    for group, title in (("Orig", "Original: 2031--2040"), ("Conf", "Confirmation: 2051--2060")):
        blocks.append(rf"\multicolumn{{5}}{{@{{}}l}}{{{title}}} \\" + "\n" + "\n".join(
            contrast(r) for r in family if r["group"] == group))
    (PROJECT / "tables" / "v7_seeded_contrasts.tex").write_text(r"""\begin{table}[!htp]
\centering
\caption{Post-hoc paired comparisons of endpoint hypervolume under a budget of up to 1700 complete evaluation records.}
\label{tab:seeding_contrasts}
\footnotesize
\setlength{\tabcolsep}{1pt}
\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lrrrr@{}}
\toprule
Contrast & $\Delta$HV & 95\% CI & W/T/L & $p_H$ \\
\midrule
""" + ("\n" + r"\midrule" + "\n").join(blocks) + r"""
\bottomrule
\end{tabular*}
\end{table}
""", encoding="utf-8")

    seed_cols = order[:8]
    rows = []
    for s in SEEDS:
        if s == GROUPS["Conf"][0]:
            rows.append(r"\midrule")
        rows.append(" & ".join([str(s), *(f"{hv[k][s]:.4f}" for k in seed_cols),
                                str(seed_records[s])]) + r"\\")
    with (PROJECT / "evidence" / "v36" / "recovery_runs.csv").open(encoding="utf-8") as handle:
        rec = [r for r in csv.DictReader(handle) if r["experiment"] == "A"]
    by = {(r["arm"], int(r["seed"])): r for r in rec}
    first = lambda r: r["first_feasible"] if r["discovered"] == "1" else "--"
    rec_rows = []
    for s in range(3101, 3121):
        a, b = by["A_sp", s], by["A_sp_norec", s]
        rec_rows.append(f"{s} & {first(a)} & {a['recovery_records']} & {float(a['hv']):.4f} & "
                        f"{first(b)} & {float(b['hv']):.4f}\\\\")
    (PROJECT / "tables" / "v7_seed_supplement.tex").write_text(
        r"\begin{longtable}{l" + "r" * (len(seed_cols) + 1) + "}\n"
        r"\caption{Seed-level endpoint HV for heuristic constructions and +H searches, "
        r"and the records used to construct the WSR placement.}\label{tab:supp_heuristic_hv}\\" "\n"
        r"\toprule Seed & " + " & ".join(LABEL[k] for k in seed_cols) + r" & WSR rec.\\\midrule"
        "\n" + "\n".join(rows) + "\n" r"\bottomrule\end{longtable}" "\n"
        r"\begin{longtable}{lrrrrr}" "\n"
        r"\caption{Constraint-only recovery ablation from infeasible starts: record count at the end of the first generation retaining a "
        r"feasible placement, recovery records, and endpoint HV.}"
        r"\label{tab:supp_sp_recovery}\\" "\n"
        r"\toprule Seed & SP first & SP rec. records & SP HV & No-rec. first & "
        r"No-rec. HV\\\midrule" "\n" + "\n".join(rec_rows) + "\n"
        r"\bottomrule\end{longtable}" "\n", encoding="utf-8")

    # --------------------------------------------------------------- macros
    macros = {}

    def put(name, value):
        assert re.fullmatch(r"[A-Za-z]+", name) and name not in macros, name
        macros[name] = value

    for key in order:
        tag = "Unseeded" if key == "SP" else key
        for group, seeds in GROUPS.items():
            put(f"vsHV{tag}{group}", f"{statistics.mean(hv[key][s] for s in seeds):.4f}")
        put(f"vsND{tag}", f"{statistics.mean(nd[key].values()):.1f}")
    for row in family:
        tag = row["second"] + row["group"]
        put(f"vsD{tag}", f"{row['mean']:+.4f}")
        put(f"vsLo{tag}", f"{row['ci'][0]:+.4f}")
        put(f"vsHi{tag}", f"{row['ci'][1]:+.4f}")
        put(f"vsW{tag}", f"{row['w']}/{row['t']}/{row['l']}")
        put(f"vsP{tag}", f"{row['p_holm']:.4f}")
    for key in CONTRASTS:
        both = [r for r in family if r["second"] == key]
        put(f"vsWins{key}", str(sum(r["w"] for r in both)))
        put(f"vsLosses{key}", str(sum(r["l"] for r in both)))
    put("vsWSRRecLo", str(min(records["WSR"].values())))
    put("vsWSRRecHi", str(max(records["WSR"].values())))
    put("vsSeedRecLo", str(stats["seed_records"][0]))
    put("vsSeedRecHi", str(stats["seed_records"][1]))
    put("vsWSPRecLo", str(stats["ws_plus_records"][0]))
    put("vsWSPRecHi", str(stats["ws_plus_records"][1]))
    put("vsWSFiftyFeas", str(ws50))
    put("vsWSRvsSPWins", str(stats["wsr_minus_unseeded_sp"]["wins"]))
    put("vsWSRvsSPMean", f"{stats['wsr_minus_unseeded_sp']['mean']:.4f}")
    put("vsRepairOrig", f"{repair['Orig']:.1f}")
    put("vsRepairConf", f"{repair['Conf']:.1f}")

    kept = [line for line in (PROJECT / "v36_numbers.tex").read_text(encoding="utf-8").splitlines()
            if line.startswith(r"\newcommand{\vRec")]
    assert len(kept) == 19, len(kept)
    text = ("% Generated by figure_sources/build_v37_tables.py; do not edit.\n"
            "% \\vRec*: constraint-only recovery ablation, carried over from v36_numbers.tex.\n"
            + "\n".join(kept) + "\n"
            + "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(macros.items())))
    (PROJECT / "v37_numbers.tex").write_text(text, encoding="utf-8")

    for key in order:
        print(f"{LABEL[key]:11s}", span(records[key].values()),
              *(f"{statistics.mean(hv[key][s] for s in seeds):.4f}" for seeds in GROUPS.values()),
              f"ND {statistics.mean(nd[key].values()):.1f}")
    for row in family:
        print(row["group"], "SP+H -", LABEL[row["second"]], f"{row['mean']:+.4f}",
              f"[{row['ci'][0]:+.4f}, {row['ci'][1]:+.4f}]",
              f"{row['w']}/{row['t']}/{row['l']}", f"p={row['p']:.4f} pH={row['p_holm']:.4f}")
    print(json.dumps({k: v for k, v in stats.items() if k not in ("family", "group_means")}))


if __name__ == "__main__":
    main()
