"""Read frozen experimental observations and generate tables."""
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / "evidence"
TABLES = PROJECT / "tables"
manifest = {}


def source(category, relative):
    dest = DATA / "raw" / category / relative
    content = dest.read_bytes()
    original_name = (Path(category) / relative).as_posix()
    manifest[dest.relative_to(PROJECT).as_posix()] = {
        "original": original_name,
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
    }
    return dest


def rows(category, relative):
    with source(category, relative).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def units(category, folder):
    base = DATA / "raw" / category
    result = []
    for path in sorted((base / folder).glob("*/result.json")):
        if path.parent.name.endswith("_dump"):
            continue
        relative = path.relative_to(base)
        result.append(json.loads(source(category, relative).read_text(encoding="utf-8")))
    return result


def mean(values):
    return float(np.mean(values))


def sd(values):
    return float(np.std(values, ddof=1))


def rank_correlation(a, b):
    def ranks(values):
        _, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
        ends = counts.cumsum()
        return (ends - (counts - 1) / 2)[inverse]

    return float(np.corrcoef(ranks(a), ranks(b))[0, 1])


def comparison(a, b):
    diffs = np.asarray(a, float) - np.asarray(b, float)
    assert np.isfinite(diffs).all()
    rng = np.random.RandomState(91723)
    boot = diffs[rng.randint(0, len(diffs), (20000, len(diffs)))].mean(axis=1)
    signs = np.asarray(list(itertools.product([-1.0, 1.0], repeat=len(diffs))))
    return {
        "n": len(diffs), "delta": mean(diffs),
        "ci": np.percentile(boot, [2.5, 97.5]).tolist(),
        "p_raw": float(np.mean(np.abs(signs @ diffs) >= abs(diffs.sum()) - 1e-12)),
        "wtl": [int((diffs > 1e-12).sum()), int((abs(diffs) <= 1e-12).sum()),
                int((diffs < -1e-12).sum())],
        "differences": diffs.tolist(),
    }


def adjust(family):
    running = 0.0
    for rank, (_, r) in enumerate(sorted(family.items(), key=lambda x: x[1]["p_raw"])):
        running = max(running, (len(family) - rank) * r["p_raw"])
        r["p_holm"] = min(1.0, running)
    return family


def write_csv(name, content):
    path = DATA / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(content[0]))
        writer.writeheader()
        writer.writerows(content)


def table(name, caption, label, columns, header, body, note="", wide=False):
    compact = name in ["v4_main.tex", "v4_mechanisms.tex", "v4_budget.tex"]
    if compact:
        wide = False
        columns = r">{\raggedright\arraybackslash}p{.25\columnwidth}rrrr"
    env = "table*" if wide else "table"
    placement = "t" if wide else "H"
    if name == "v4_scale.tex": placement = "!htp"
    if name == "v4_mechanisms.tex": placement = "!htbp"
    if name == "v4_kpi.tex": placement = "!htp"
    if name == "v4_cost.tex": placement = "!htp"
    if name == "v4_budget.tex": placement = "!htp"
    text = [
        rf"\begin{{{env}}}[{placement}]", r"\centering",
        rf"\caption{{{caption}}}", rf"\label{{{label}}}",
        (r"\fontsize{8.5}{10.2}\selectfont" if name == "v4_budget.tex" else r"\footnotesize"),
        rf"\setlength{{\tabcolsep}}{{{1 if compact else 3}pt}}",
        r"\renewcommand{\arraystretch}{1.05}",
        rf"\begin{{tabular*}}{{\{'textwidth' if wide else 'columnwidth'}}}{{@{{\extracolsep{{\fill}}}}{columns}@{{}}}}",
        r"\toprule", header + r" \\", r"\midrule",
    ]
    text += [r + r" \\" for r in body]
    text += [r"\bottomrule", r"\end{tabular*}"]
    # Legacy note arguments are documented in manuscript prose, outside table floats.
    text += [rf"\end{{{env}}}", ""]
    (TABLES / name).write_text("\n".join(text), encoding="utf-8")


def effect_row(label, r):
    return (f"{label} & {r['delta']:+.4f} & "
            f"[{r['ci'][0]:+.4f}, {r['ci'][1]:+.4f}] & "
            f"{r['wtl'][0]}/{r['wtl'][1]}/{r['wtl'][2]} & {r['p_holm']:.4f}")


def main():
    DATA.mkdir(exist_ok=True)
    TABLES.mkdir(exist_ok=True)
    diagnostic_path = source("V3", Path("G0_diagnostics") / "g0a_instrumented_counts.json")
    diagnostics = json.loads(diagnostic_path.read_text(encoding="utf-8"))
    original = rows("V2", Path("runs") / "main_run_level.csv")
    e2 = units("V2", Path("runs") / "E02" / "units")
    g1 = units("V3", Path("G1_mechanisms") / "units")
    g2 = units("V3", Path("G2_costs") / "units")
    g3 = units("V3", Path("G3_system") / "units")
    assert len(g1) == 60 and len(g2) == 30 and len(g3) == 60
    for data, budget in [(g1, 1700), (g2, 2000), (g3, 1700)]:
        assert all(r["status"] == "completed" and r["online_unique"] == budget for r in data)
    index = {(r["arm"], int(r["seed"])): r for r in original}
    for r in e2:
        key = r["arm"], int(r["seed"])
        if key in index:
            assert float(index[key]["canonical_hv"]) == float(r["canonical_hv"])
        index[key] = r
    one = {(r["arm"], r["seed"]): r for r in g1}
    two = {(r["arm"], r["seed"]): r for r in g2}
    assert len(one) == len(g1) and len(two) == len(g2)
    assert {arm: sum(r["arm"] == arm for r in g1) for arm in
            ["strict_pure", "full_moe_traj", "objective_only", "random_admission"]} == {
                "strict_pure": 20, "full_moe_traj": 20,
                "objective_only": 10, "random_admission": 10,
            }
    first, confirm = list(range(2031, 2041)), list(range(2051, 2061))
    for s in first + confirm:
        assert one["strict_pure", s]["offline_full_calls"] == 0
        assert one["full_moe_traj", s]["offline_full_calls"] == 300
        assert one["strict_pure", s]["initial_population_hash"] == one["full_moe_traj", s]["initial_population_hash"]
    for s in first:
        assert float(index["cap_moe_saea_u300", s]["canonical_hv"]) == one["full_moe_traj", s]["canonical_hv"]

    def vals(idx, arm, seeds, field="canonical_hv"):
        return [float(idx[arm, s][field]) for s in seeds]

    mapping = [
        ("FULL", "cap_moe_saea_u300", "cap_moe_saea_u300"),
        ("STRICT-PURE", "strict_pure", "strict_pure"),
        ("MLP", "cap_mlp_saea_u300", "cap_mlp_saea_u300"),
        ("CCMO", "ccmo_cached", "ccmo_cached"),
        ("C-TAEA", "ctaea_cached", "ctaea_cached"),
        ("MOEA/D-3", "moead3_cached", "moead3_cached"),
        ("NSGA-II", "nsga2_reused", "nsga2_fresh"),
        ("MOPSO", "mopso_reused", "mopso_fresh"),
    ]
    main_rows, summary = [], []
    for label, a, b in mapping:
        idx = one if label == "STRICT-PURE" else index
        h1, h2 = vals(idx, a, first), vals(idx, b, confirm)
        n1, n2 = vals(idx, a, first, "feasible_nd_count"), vals(idx, b, confirm, "feasible_nd_count")
        main_rows.append(f"{'SP' if label == 'STRICT-PURE' else label} & ${mean(h1):.4f}\\pm{sd(h1):.4f}$ & {mean(n1):.1f}"
                         f" & ${mean(h2):.4f}\\pm{sd(h2):.4f}$ & {mean(n2):.1f}")
        summary.append({"method": label, "first_mean": mean(h1), "first_sd": sd(h1),
                        "first_nd_mean": mean(n1), "confirm_mean": mean(h2),
                        "confirm_sd": sd(h2), "confirm_nd_mean": mean(n2)})
    table("v4_main.tex", "Endpoint quality under Protocol A (1700 online identities).",
          "tab:main", "lcccc",
          r"Method & HV: 2031--2040 & ND & HV: 2051--2060 & ND", main_rows,
          "HV is mean $\\pm$ sample SD; ND is the arithmetic mean feasible-ND count. "
          "Each group contains ten paired runs. FULL and MLP additionally use 300 offline evaluations; "
          "STRICT-PURE and non-CAP baselines use none. FULL and STRICT-PURE are separate configurations.",
          wide=True)
    families = {}
    effects = []
    for seeds, tag in [(first, "first"), (confirm, "confirm")]:
        fam = {}
        for label, a, b in mapping[3:]:
            fam[label] = comparison(vals(one, "full_moe_traj", seeds),
                                    vals(index, a if tag == "first" else b, seeds))
        families[tag] = adjust(fam)
        for label, result in fam.items():
            effects.append({"group": tag, "comparator": label, **result})
    adm = adjust({
        "SP minus Random": comparison(vals(one, "strict_pure", first), vals(one, "random_admission", first)),
        "SP minus Objective": comparison(vals(one, "strict_pure", first), vals(one, "objective_only", first)),
        "Full minus Objective": comparison(vals(one, "full_moe_traj", first), vals(one, "objective_only", first)),
    })
    fp = adjust({
        "Full minus SP: first": comparison(vals(one, "full_moe_traj", first), vals(one, "strict_pure", first)),
        "Full minus SP: confirm": comparison(vals(one, "full_moe_traj", confirm), vals(one, "strict_pure", confirm)),
    })
    labels = [r"SP $-$ Random", r"SP $-$ Objective", r"FULL $-$ Objective",
              r"FULL $-$ SP (original)", r"FULL $-$ SP (confirm.)"]
    table("v4_mechanisms.tex", "Admission and optional-predictor contrasts.",
          "tab:mechanisms", "lrrrr", r"Contrast & $\Delta$HV & 95\% CI & W/T/L & $p_H$",
          [effect_row(label, r) for label, r in zip(labels, list(adm.values()) + list(fp.values()))],
          r"SP denotes STRICT-PURE. Admission and FULL--SP contrasts form separate Holm families "
          r"(three and two tests). Each contrast has ten pairs. These are configuration-level contrasts.",
          wide=True)
    budget = adjust({
        "CCMO2000 minus CCMO1700": comparison(vals(two, "ccmo_2000", first), vals(index, "ccmo_cached", first)),
        "NSGA2000 minus NSGA1700": comparison(vals(two, "nsga2_2000", first), vals(index, "nsga2_reused", first)),
        "FULL minus CCMO2000": comparison(vals(one, "full_moe_traj", first), vals(two, "ccmo_2000", first)),
        "FULL minus NSGA2000": comparison(vals(one, "full_moe_traj", first), vals(two, "nsga2_2000", first)),
        "SP2000 minus CCMO2000": comparison(vals(two, "strict_pure_2000", first), vals(two, "ccmo_2000", first)),
    })
    table("v4_budget.tex", "Budget sensitivity and matched-total-record comparisons.",
          "tab:budget", "lrrrr", r"Contrast & $\Delta$HV & 95\% CI & W/T/L & $p_H$",
          [effect_row(l, r) for l, r in zip(
              [r"\shortstack[l]{CCMO:\\2000 $-$ 1700}", r"\shortstack[l]{NSGA-II:\\2000 $-$ 1700}",
               r"\shortstack[l]{FULL $-$\\CCMO@2000}", r"\shortstack[l]{FULL $-$\\NSGA-II@2000}",
               r"\shortstack[l]{SP@2000 $-$\\CCMO@2000}"],
              budget.values())],
          "Ten original seeds; one five-test Holm family. FULL spends 300 evaluations offline "
          "and 1700 online; SP and the baselines spend 2000 online. The sum is an expenditure "
          "across stages, not a claim of global cross-stage deduplication.", wide=True)
    # Verify each UNIQUE300 partition by identity, not merely by row count.
    for s in first + confirm:
        split = rows("V2", Path("runs") / "E01" / "units" / f"seed_{s}" / "split_keys_UNIQUE300.csv")
        assert len(split) == len({r["identity_key"] for r in split}) == 300
        groups = {g: {r["identity_key"] for r in split if r["split"] == g}
                  for g in ["train", "val", "test"]}
        assert [len(groups[g]) for g in ["train", "val", "test"]] == [210, 45, 45]
        assert all(not groups[a] & groups[b] for a, b in itertools.combinations(groups, 2))
    rec = rows("REC", Path("derived") / "run_level_metrics.csv")
    rec = [r for r in rec if r["scenario"] == "no_feasible_init"]
    assert len(rec) == 80
    rec_index = {(r["variant_short"], int(r["seed"])): r for r in rec}
    variants = sorted({r["variant_short"] for r in rec})
    successes = {v: sum(rec_index[v, s]["feasible_discovered"] == "True"
                        for s in range(3101, 3121)) for v in variants}
    rmst = rows("REC", Path("statistics") / "rmst_paired_bootstrap.csv")
    mc = rows("REC", Path("statistics") / "mcnemar_exact_holm.csv")
    recovery_checks = {}
    full_success = np.array([rec_index["FULL", s]["feasible_discovered"] == "True"
                             for s in range(3101, 3121)])
    full_times = np.array([min(float(rec_index["FULL", s]["first_feasible_evaluation"]), 1700)
                           if rec_index["FULL", s]["feasible_discovered"] == "True" else 1700
                           for s in range(3101, 3121)])
    expected_order = ["OBJECTIVE-ONLY", "RISK-ONLY", "NO-REPAIR"]
    assert [r["comparison"] for r in rmst] == [f"FULL vs {v}" for v in expected_order]
    assert [r["comparison"] for r in mc] == [r["comparison"] for r in rmst]
    # With only administrative censoring at the horizon, KM RMST equals capped mean time.
    for variant, archived, paired, seed in zip(expected_order, rmst, mc, range(20260906, 20260909)):
        comp_success = np.array([rec_index[variant, s]["feasible_discovered"] == "True"
                                 for s in range(3101, 3121)])
        comp_times = np.array([min(float(rec_index[variant, s]["first_feasible_evaluation"]), 1700)
                               if rec_index[variant, s]["feasible_discovered"] == "True" else 1700
                               for s in range(3101, 3121)])
        diff = full_times - comp_times
        assert int(archived["bootstrap_resamples"]) == 10000
        assert int(archived["bootstrap_seed"]) == seed
        rng = np.random.RandomState(seed)
        boot = diff[rng.randint(0, 20, (10000, 20))].mean(axis=1)
        ci = np.percentile(boot, [2.5, 97.5])
        assert abs(diff.mean() - float(archived["RMST_difference_FULL_minus_comparator"])) < 1e-8
        assert np.allclose(ci, [float(archived["paired_bootstrap_ci95_low"]),
                                float(archived["paired_bootstrap_ci95_high"])], atol=1e-8, rtol=0)
        wins = int((full_success & ~comp_success).sum())
        losses = int((~full_success & comp_success).sum())
        n = wins + losses
        p = min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses)+1)) / 2**n)
        assert wins == int(paired["FULL_success_comparator_failure"])
        assert losses == int(paired["FULL_failure_comparator_success"])
        assert p == float(paired["raw_p"])
        recovery_checks[variant] = {"p_raw": p, "rmst_delta": mean(diff), "ci": ci.tolist()}
    adjust(recovery_checks)
    for variant, archived in zip(expected_order, mc):
        assert recovery_checks[variant]["p_holm"] == float(archived["holm_adjusted_p"])
    rec_body = []
    for label, variant, r in zip(["Objective-only", "Primary-only", "No-recovery"], expected_order, rmst):
        success = successes[variant]
        rec_body.append(f"{label} & {successes['FULL']}/{success} & {float(r['RMST_difference_FULL_minus_comparator']):+.1f}"
                        f" & [{float(r['paired_bootstrap_ci95_low']):+.1f}, "
                        f"{float(r['paired_bootstrap_ci95_high']):+.1f}]")
    table("v4_recovery.tex", "Recovery evidence under the frozen infeasible-start protocol.",
          "tab:recovery", "lrrr", r"Comparator & Successes & $\Delta$RMST & 95\% CI",
          rec_body,
          "Successes are complete/comparator out of 20 pairs. RMST differences are complete-evaluation "
          "acquisitions, truncated at 1700, not seconds. This historical experiment uses the original "
          "predictor preparation; it is not a UNIQUE300 or STRICT-PURE recovery ablation.")
    kpi_full = rows("V2", Path("runs") / "E05" / "representative_kpi_by_seed.csv")
    kpi_sp = rows("V3", Path("G3_system") / "g3a_kpi_by_seed.csv")
    kpi = {}
    for label, data, arm in [("FULL", kpi_full, "cap_moe"),
                              ("SP", kpi_sp, "strict_pure"), ("CCMO", kpi_full, "ccmo_cached")]:
        sel = [r for r in data if r["arm"] == arm]
        assert len(sel) == 10 and all(r["representative"] == "OK" for r in sel)
        assert all(float(r["deadline_slack_min_ms"]) > 0 and
                   float(r["max_node_occupancy"]) <= 0.90 for r in sel)
        kpi[label] = {key: mean([float(r[key]) for r in sel]) for key in
                      ["raw_latency_mean_ms", "raw_latency_p95_ms", "deadline_slack_p05_ms",
                       "deadline_slack_min_ms", "f2_compute_J", "f2_upload_J",
                       "cloud_task_fraction", "cloud_input_data_MB", "max_node_occupancy"]}
    metrics = [
        ("Mean latency (ms)", "raw_latency_mean_ms", 1, 2),
        ("P95 latency (ms)", "raw_latency_p95_ms", 1, 2),
        ("P05 deadline slack (ms)", "deadline_slack_p05_ms", 1, 2),
        ("Minimum slack (ms)", "deadline_slack_min_ms", 1, 2),
        ("Compute energy (MJ)", "f2_compute_J", 1e-6, 3),
        ("Upload energy (J)", "f2_upload_J", 1, 2),
        ("Cloud task fraction", "cloud_task_fraction", 1, 3),
        ("Cloud input (MB)", "cloud_input_data_MB", 1, 2),
        ("Maximum occupancy", "max_node_occupancy", 1, 3),
    ]
    table("v4_kpi.tex", "Model-based system trade-offs of selected feasible representatives.",
          "tab:kpi", "lrrr", "Metric & FULL & SP & CCMO",
          [label + " & " + " & ".join(f"{kpi[a][key]*scale:.{digits}f}" for a in ["FULL", "SP", "CCMO"])
           for label, key, scale, digits in metrics],
          "Arithmetic means of ten representative-solution metrics, not all-front guarantees. "
          "Cloud input is data volume in decimal MB; it is not the optimized rate proxy.")
    scales = {}
    scale_body = []
    for scen, n in [("S1", 100), ("S3", 500)]:
        ix = {(r["arm"], r["seed"]): r for r in g3 if r["scenario"] == scen}
        out = {}
        for arm in ["full", "strict_pure", "ccmo"]:
            hv = vals(ix, arm, range(2111, 2116))
            out[arm] = {"mean": mean(hv), "sd": sd(hv)}
        fd = np.asarray(vals(ix, "full", range(2111, 2116))) - vals(ix, "ccmo", range(2111, 2116))
        pd = np.asarray(vals(ix, "strict_pure", range(2111, 2116))) - vals(ix, "ccmo", range(2111, 2116))
        scale_body.append(f"{n} & {out['full']['mean']:.4f} & {out['strict_pure']['mean']:.4f}"
                          f" & {out['ccmo']['mean']:.4f} & {mean(fd):+.4f}/{mean(pd):+.4f}")
        scales[scen] = {"summary": out, "full_ccmo": fd.tolist(), "sp_ccmo": pd.tolist()}
    table("v4_scale.tex", "Exploratory scale results (five paired seeds per scale).",
          "tab:scale", "rrrrr", r"Tasks & FULL & SP & CCMO & $\Delta$ vs CCMO",
          scale_body, "Entries are mean HV; the last column lists FULL/SP paired gains over CCMO.")
    timing = {}
    time_body = []
    for arm, label in [("full_moe_traj", "FULL"), ("strict_pure", "SP")]:
        t = [r["online_search_seconds"] for r in g1 if r["arm"] == arm]
        timing[label] = {"n": len(t), "mean": mean(t), "sd": sd(t), "min": min(t), "max": max(t)}
        time_body.append(f"{label} & {len(t)} & {mean(t):.1f} & [{min(t):.1f}, {max(t):.1f}]"
                         f" & {300 if label == 'FULL' else 0}")
    table("v4_cost.tex", "Descriptive online wall times from the mechanism batch.",
          "tab:cost", "lrrrr", r"Arm & $n$ & Mean (s) & Range (s) & Offline calls", time_body,
          "Runs were collected under concurrent machine load, not a controlled serial benchmark. "
          "Offline calls are accounted separately and their generation/training time is not included "
          "in this wall-time column. No speed ratio or cold-start comparison is inferred.")
    model = adjust({
        "FULL minus MLP": comparison(vals(index, "cap_moe_saea_u300", first), vals(index, "cap_mlp_saea_u300", first)),
        "FULL minus NoLearned": comparison(vals(index, "cap_moe_saea_u300", first),
                                          vals(index, "no_learned_surrogate", first)),
    })
    # Snapshot summaries retained for diagnostics, not used as causal leakage estimates.
    accuracy = rows("V2", Path("paper_tables") / "T_surrogate_accuracy.csv")
    ranks = rows("V2", Path("paper_tables") / "T_surrogate_rank_quality.csv")
    predictor_checks = []
    for seed in first:
        metrics = rows("V2", Path("runs") / "E01" / "units" / f"seed_{seed}" / "metrics_UNIQUE300.csv")
        preds = rows("V2", Path("runs") / "E01" / "units" / f"seed_{seed}" / "test_predictions_UNIQUE300.csv")
        for metric in metrics:
            data = [r for r in preds if r["model"] == metric["model"]]
            assert len(data) == 45
            actual = np.array([float(r["f1_true_ms"]) for r in data])
            predicted = np.array([float(r["f1_pred_ms"]) for r in data])
            mae = mean(abs(actual-predicted))
            r2 = 1-float(np.sum((actual-predicted)**2)/np.sum((actual-actual.mean())**2))
            assert abs(mae-float(metric["f1_latency_ms_MAE"])) < 5.1e-7
            assert abs(r2-float(metric["f1_latency_ms_R2"])) < 5.1e-7
            predictor_checks.append({
                "seed": seed, "model": metric["model"], "mae": mae, "r2": r2,
                "rank_f1": rank_correlation(actual, predicted),
                "rank_f2": rank_correlation([float(r["f2_true_J"]) for r in data],
                                            [float(r["f2_pred_J"]) for r in data]),
            })
    for model_name in ["moe", "mlp"]:
        data = [r for r in predictor_checks if r["model"] == model_name]
        saved_accuracy = next(r for r in accuracy if r["protocol"] == "UNIQUE300" and r["model"] == model_name)
        saved_ranks = next(r for r in ranks if r["protocol"] == "UNIQUE300" and r["model"] == model_name)
        assert abs(mean([r["mae"] for r in data])-float(saved_accuracy["f1_latency_ms_MAE_mean"])) < 5.1e-7
        assert abs(mean([r["r2"] for r in data])-float(saved_accuracy["f1_latency_ms_R2_mean"])) < 5.1e-7
        for key in ["f1", "f2"]:
            assert abs(mean([r[f"rank_{key}"] for r in data])-float(saved_ranks[f"spearman_{key}_mean"])) < 5.1e-5
    checkpoints = []
    for r in g1:
        if r["arm"] not in ("strict_pure", "full_moe_traj"):
            continue
        trajectory = rows("V3", Path("G1_mechanisms") / "units" /
                          f"{r['arm']}_s{r['seed']}" / "trajectory.csv")
        for cp in [300, 700, 1100, 1400, 1700]:
            hit = next(x for x in trajectory if int(x["cache_misses"]) >= cp)
            checkpoints.append({"arm": r["arm"], "seed": r["seed"], "threshold": cp,
                                "actual_evaluations": int(hit["cache_misses"]),
                                "hv": hit["canonical_hv"]})
    write_csv("checkpoint_actual_counts.csv", checkpoints)
    supplemental = [r"\begin{longtable}{lrrrrrrrr}",
                    r"\caption{Original seed-level endpoint HV (Protocol A).}\label{tab:supp_original_hv}\\",
                    r"\toprule Seed & FULL & SP & MLP & CCMO & CTA & MO/D & NSGA & PSO\\\midrule"]
    for seeds, tag in [(first, "original"), (confirm, "confirmation")]:
        if tag == "confirmation":
            supplemental += [r"\bottomrule\end{longtable}",
                             r"\begin{longtable}{lrrrrrrrr}",
                             r"\caption{Confirmation seed-level endpoint HV (Protocol A).}\label{tab:supp_confirmation_hv}\\",
                             r"\toprule Seed & FULL & SP & MLP & CCMO & CTA & MO/D & NSGA & PSO\\\midrule"]
        for s in seeds:
            row = [str(s)]
            for label, a, b in mapping:
                idx = one if label == "STRICT-PURE" else index
                row.append(f"{float(idx[a if tag == 'original' else b, s]['canonical_hv']):.4f}")
            supplemental.append(" & ".join(row) + r"\\")
    supplemental += [r"\bottomrule\end{longtable}"]
    (TABLES / "v4_seed_supplement.tex").write_text("\n".join(supplemental), encoding="utf-8")
    supplemental = [
        r"\begin{longtable}{llrrrr}",
        r"\caption{FULL minus baseline paired effects; distinct main families.}\label{tab:supp_full_effects}\\",
        r"\toprule Group & Comparator & $\Delta$HV & 95\% CI & W/T/L & $p_H$\\\midrule",
        r"\endfirsthead",
        r"\multicolumn{6}{l}{Table~\ref{tab:supp_full_effects} continued: FULL minus baseline paired effects.}\\",
        r"\toprule Group & Comparator & $\Delta$HV & 95\% CI & W/T/L & $p_H$\\\midrule",
        r"\endhead",
    ]
    for tag, fam in families.items():
        for label, r in fam.items():
            supplemental.append(("Original" if tag == "first" else "Confirm.") +
                                " & " + effect_row(label, r) + r"\\")
    supplemental += [r"\bottomrule\end{longtable}"]
    (TABLES / "v4_effect_supplement.tex").write_text("\n".join(supplemental), encoding="utf-8")
    report = {
        "scope": "Manuscript-only reconstruction; original experiment outputs unchanged.",
        "readiness": "Frozen observations with explicit exclusions",
        "unit_counts": {"G1": len(g1), "G2B": len(g2), "G3B": len(g3)},
        "main": summary, "main_families": families, "admission": adm,
        "full_vs_pure": fp, "budget": budget, "model": model,
        "recovery_successes": successes, "recovery_rmst_frozen": rmst,
        "recovery_mcnemar_frozen": mc, "kpi": kpi, "scales": scales, "timing": timing,
        "surrogate_accuracy": accuracy, "surrogate_ranks": ranks,
        "recovery_recomputed": recovery_checks, "predictor_recomputed": predictor_checks,
        "baseline_diagnostics": diagnostics,
        "excluded": [
            "S2: inconsistent environment construction across methods",
            "G2-A additive phase timing: nested wrappers and negative residual",
            "Old-PURE as a substitute for STRICT-PURE",
            "Overshooting checkpoints as exact-budget evidence",
            "Historical runtime paired with new UNIQUE300 quality",
        ],
    }
    (DATA / "verified_results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    frozen_runs = []
    for stage, data in [("V2_main", original), ("V2_E02", e2), ("G1", g1), ("G2B", g2), ("G3B", g3)]:
        for r in data:
            frozen_runs.append({
                "stage": stage, "arm": r["arm"], "seed": r["seed"],
                "scenario": r.get("scenario", "main300"),
                "hv": r["canonical_hv"], "online_unique": r.get("online_unique", ""),
                "offline_calls": r.get("offline_full_calls", ""),
                "used": "excluded_S2" if r.get("scenario") == "S2" else "available",
            })
    write_csv("run_manifest.csv", frozen_runs)
    write_csv("main_summary.csv", summary)
    write_csv("paired_statistics.csv", [
        {"family": fam, "comparison": label, "n": r["n"], "delta": r["delta"],
         "ci_low": r["ci"][0], "ci_high": r["ci"][1], "p_raw": r["p_raw"],
         "p_holm": r["p_holm"], "W_T_L": "/".join(map(str, r["wtl"]))}
        for fam, data in {**families, "admission": adm, "full_pure": fp, "budget": budget, "model": model}.items()
        for label, r in data.items()
    ])
    (DATA / "input_hashes.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"input_files": len(manifest), "unit_counts": report["unit_counts"],
                      "main": summary, "recovery": successes, "readiness": report["readiness"]}, indent=2))


if __name__ == "__main__":
    main()
