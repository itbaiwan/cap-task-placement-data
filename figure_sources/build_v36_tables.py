"""Recompute only the recovery analysis and standard SP rows used by CAP."""
import csv
import itertools
import json
import math
import random
import re
import statistics
import sys
from math import comb
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
RAW = PROJECT / "evidence/raw/V3/G1_mechanisms"
EVID = PROJECT / "evidence" / "v36"
ORIG = list(range(2031, 2041))
CONF = list(range(2051, 2061))
MAIN = ORIG + CONF
REC = list(range(3101, 3121))
HORIZON = 1700
BOOT_N, BOOT_SEED = 20000, 91723

ARMS = {
    "SP": ("units", "strict_pure", "canonical_hv", "feasible_nd_count"),
}
def load(sub, prefix, seed):
    path = RAW / sub / f"{prefix}_s{seed}" / "result.json"
    row = json.loads(path.read_text(encoding="utf-8"))
    assert row.get("status", "completed") == "completed", path
    return row


def percentile(sorted_values, q):
    pos = (len(sorted_values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def bootstrap_ci(diffs):
    rng = random.Random(BOOT_SEED)
    n = len(diffs)
    means = sorted(sum(rng.choice(diffs) for _ in range(n)) / n for _ in range(BOOT_N))
    return percentile(means, 0.025), percentile(means, 0.975)


def sign_flip_p(diffs):
    n = len(diffs)
    observed = abs(sum(diffs))
    count = 0
    for signs in itertools.product((1.0, -1.0), repeat=n):
        if abs(sum(d * s for d, s in zip(diffs, signs))) >= observed - 1e-12:
            count += 1
    return count / 2 ** n


def holm(pvalues):
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    adjusted, running = [0.0] * len(pvalues), 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (len(pvalues) - rank) * pvalues[index]))
        adjusted[index] = running
    return adjusted


def paired(first, second, seeds, test=True):
    diffs = [first[s] - second[s] for s in seeds]
    lo, hi = bootstrap_ci(diffs)
    return {"n": len(diffs), "mean": statistics.mean(diffs), "ci": [lo, hi],
            "w": sum(d > 1e-12 for d in diffs), "t": sum(abs(d) <= 1e-12 for d in diffs),
            "l": sum(d < -1e-12 for d in diffs),
            "p": sign_flip_p(diffs) if test else None}


def s4(x):
    return f"{x:+.4f}"


def ci4(ci):
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def main():
    EVID.mkdir(parents=True, exist_ok=True)
    stats, macros = {}, {}

    # ------------------------------------------------------------ snapshots
    hv, nd, feasible, records = {}, {}, {}, {}
    for key, (sub, prefix, hv_field, nd_field) in ARMS.items():
        hv[key], nd[key], feasible[key], records[key] = {}, {}, {}, {}
        for seed in MAIN:
            row = load(sub, prefix, seed)
            hv[key][seed] = float(row[hv_field])
            if key == "WSR":
                feasible[key][seed] = bool(row["final_feasible"])
                nd[key][seed] = 1 if feasible[key][seed] else 0
                records[key][seed] = 50 + int(row["recovery_evals"])
            else:
                nd[key][seed] = int(row[nd_field])
                feasible[key][seed] = nd[key][seed] > 0
                records[key][seed] = int(row.get("records_used", row.get(
                    "online_unique", row.get("sp_online_unique", 0))))
    with (EVID / "run_level_hv.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["arm", "seed", "hv", "feasible_nd", "feasible", "records"])
        for key in ARMS:
            for seed in MAIN:
                writer.writerow([key, seed, repr(hv[key][seed]), nd[key][seed],
                                 int(feasible[key][seed]), records[key][seed]])

    rec = {arm: {s: load("recovery_ablation", arm, s) for s in REC}
           for arm in ("A_sp", "A_sp_norec")}
    norec_main = {s: load("recovery_ablation", "B_sp_norec", s) for s in MAIN}
    sp_main = {s: load("units", "strict_pure", s) for s in MAIN}
    with (EVID / "recovery_runs.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["experiment", "arm", "seed", "discovered", "first_feasible",
                         "hv", "recovery_records", "online_records", "initial_hash"])
        for arm, rows in rec.items():
            for s, r in rows.items():
                writer.writerow(["A", arm, s, int(bool(r["feasible_discovered"])),
                                 r["first_feasible_count"], repr(r["canonical_hv"]),
                                 r["repair_exact_evaluations"], r["online_unique"],
                                 r["initial_population_hash"]])
        for s in MAIN:
            for arm, r in (("B_sp", sp_main[s]), ("B_sp_norec", norec_main[s])):
                writer.writerow(["B", arm, s, int(r["feasible_nd_count"] > 0), "",
                                 repr(r["canonical_hv"]), r["repair_exact_evaluations"],
                                 r["online_unique"], r["initial_population_hash"]])

    # ------------------------------------------------- recovery, experiment A
    with_rec, without = rec["A_sp"], rec["A_sp_norec"]
    for s in REC:
        assert with_rec[s]["initial_population_hash"] == without[s]["initial_population_hash"]
        assert with_rec[s]["online_unique"] == without[s]["online_unique"] == HORIZON
        assert without[s]["repair_exact_evaluations"] == 0
    found = {a: {s: bool(r[s]["feasible_discovered"]) for s in REC} for a, r in rec.items()}
    b = sum(found["A_sp"][s] and not found["A_sp_norec"][s] for s in REC)
    c = sum(found["A_sp_norec"][s] and not found["A_sp"][s] for s in REC)
    mcnemar = min(1.0, 2 * sum(comb(b + c, i) for i in range(min(b, c) + 1)) / 2 ** (b + c))

    def restricted(row):
        return min(row["first_feasible_count"], HORIZON) if row["feasible_discovered"] else HORIZON
    rmst = {a: {s: restricted(r[s]) for s in REC} for a, r in rec.items()}
    rmst_diff = [rmst["A_sp"][s] - rmst["A_sp_norec"][s] for s in REC]
    rmst_ci = bootstrap_ci(rmst_diff)
    cost = statistics.mean(with_rec[s]["repair_exact_evaluations"] for s in REC)
    stats["recovery_A"] = {
        "discovered_sp": sum(found["A_sp"].values()),
        "discovered_norec": sum(found["A_sp_norec"].values()),
        "discordant_b": b, "discordant_c": c, "mcnemar_p": mcnemar,
        "rmst_sp": statistics.mean(rmst["A_sp"].values()),
        "rmst_norec": statistics.mean(rmst["A_sp_norec"].values()),
        "rmst_diff": statistics.mean(rmst_diff), "rmst_ci": list(rmst_ci),
        "recovery_records_mean": cost,
        "hv_sp": statistics.mean(with_rec[s]["canonical_hv"] for s in REC),
        "hv_norec": statistics.mean(without[s]["canonical_hv"] for s in REC),
    }

    # ------------------------------------------------- recovery, experiment B
    for s in MAIN:
        assert sp_main[s]["initial_population_hash"] == norec_main[s]["initial_population_hash"]
        assert norec_main[s]["repair_exact_evaluations"] == 0
    hv_norec = {s: float(norec_main[s]["canonical_hv"]) for s in MAIN}
    exp_b = paired(hv["SP"], hv_norec, MAIN)
    exp_b["hv_sp"] = statistics.mean(hv["SP"][s] for s in MAIN)
    exp_b["hv_norec"] = statistics.mean(hv_norec.values())
    exp_b["both_feasible"] = sum(hv_norec[s] > 0 and hv["SP"][s] > 0 for s in MAIN)
    stats["recovery_B"] = exp_b

    (EVID / "statistics.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    learned = (PROJECT / "tables/v4_recovery.tex").read_text(encoding="utf-8")
    learned_rows = "\n".join(line for line in learned.splitlines() if line.startswith(("Objective-only &", "Primary-only &", "No-recovery &")))
    assert len(learned_rows.splitlines()) == 3
    a = stats["recovery_A"]
    (PROJECT / "tables" / "v6_recovery.tex").write_text(rf"""\begin{{table}}[!b]
\centering
\caption{{Discovery and record requirements. SP discovery is recorded at generation end.}}
\label{{tab:recovery}}
\footnotesize
\setlength{{\tabcolsep}}{{3pt}}
\renewcommand{{\arraystretch}}{{1.05}}
\begin{{tabular*}}{{\columnwidth}}{{@{{\extracolsep{{\fill}}}}lrrr@{{}}}}
\toprule
Comparator & Successes & $\Delta$RMST & 95\% CI \\
\midrule
\multicolumn{{4}}{{@{{}}l}}{{Learned configuration: complete versus}} \\
{learned_rows}
\midrule
\multicolumn{{4}}{{@{{}}l}}{{Constraint-only configuration: SP versus}} \\
No-recovery & {a['discovered_sp']}/{a['discovered_norec']} & {a['rmst_diff']:+.1f} & [{a['rmst_ci'][0]:+.1f}, {a['rmst_ci'][1]:+.1f}] \\
\bottomrule
\end{{tabular*}}
\end{{table}}
""".replace("+-", "-"), encoding="utf-8")
    # ------------------------------------------------------------- macros
    def put(name, value):
        assert re.fullmatch(r"[A-Za-z]+", name), name
        macros[name] = value

    mant, expo = f"{a['mcnemar_p']:.1e}".split("e")
    put("vRecSPSucc", str(a["discovered_sp"]))
    put("vRecSPNoRecSucc", str(a["discovered_norec"]))
    put("vRecSPDiscordant", str(a["discordant_b"]))
    put("vRecSPReverse", str(a["discordant_c"]))
    put("vRecSPMcNemar", rf"{mant}\times10^{{{int(expo)}}}")
    put("vRecSPRmstDiff", f"{abs(a['rmst_diff']):.1f}")
    put("vRecSPRmstLo", f"{abs(a['rmst_ci'][1]):.1f}")
    put("vRecSPRmstHi", f"{abs(a['rmst_ci'][0]):.1f}")
    put("vRecSPCost", f"{a['recovery_records_mean']:.1f}")
    put("vRecSPCostPct", f"{100 * a['recovery_records_mean'] / HORIZON:.1f}")
    put("vRecSPHV", f"{a['hv_sp']:.4f}")
    put("vRecSPNoRecHV", f"{a['hv_norec']:.4f}")
    put("vRecBDiff", f"{exp_b['mean']:.4f}")
    put("vRecBLo", f"{exp_b['ci'][0]:.4f}")
    put("vRecBHi", f"{exp_b['ci'][1]:.4f}")
    put("vRecBWTL", f"{exp_b['w']}/{exp_b['t']}/{exp_b['l']}")
    put("vRecBP", f"{exp_b['p']:.4f}")
    put("vRecBSP", f"{exp_b['hv_sp']:.4f}")
    put("vRecBNoRec", f"{exp_b['hv_norec']:.4f}")
    text = "% Generated by figure_sources/build_v36_tables.py; do not edit.\n" + "".join(
        f"\\newcommand{{\\{name}}}{{{value}}}\n" for name, value in sorted(macros.items()))
    (PROJECT / "v36_numbers.tex").write_text(text, encoding="utf-8")

if __name__ == "__main__":
    main()
