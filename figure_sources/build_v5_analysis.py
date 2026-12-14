"""Add explicitly post-hoc SP comparisons without overwriting frozen statistics."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from build_v4_evidence import comparison, adjust

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evidence"
OUT = DATA / "v5"
BASELINES = {
    "CCMO": ("ccmo_cached", "ccmo_cached"),
    "C-TAEA": ("ctaea_cached", "ctaea_cached"),
    "MOEA/D-3": ("moead3_cached", "moead3_cached"),
    "NSGA-II": ("nsga2_reused", "nsga2_fresh"),
    "MOPSO": ("mopso_reused", "mopso_fresh"),
}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write(name, rows):
    with (OUT / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUT.mkdir(exist_ok=True)
    assert "ten-test Holm family" in (ROOT / "STATISTICS_PROTOCOL.md").read_text(encoding="utf-8")
    inputs = json.loads((DATA / "input_hashes.json").read_text(encoding="utf-8"))
    for relative, expected in inputs.items():
        assert hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() == expected["sha256"]
    plot = {(r["method"], int(r["seed"])): float(r["hv"])
            for r in read(DATA / "plot_data" / "v4_quality_overview.csv")}
    originals = {(r["arm"], int(r["seed"])): r
                 for r in read(DATA / "raw" / "V2" / "runs" / "main_run_level.csv")}
    later = {}
    for path in sorted((DATA / "raw" / "V2" / "runs" / "E02" / "units").glob("*/result.json")):
        item = json.loads(path.read_text(encoding="utf-8"))
        later[item["arm"], int(item["seed"])] = (item, path)
    family, differences = {}, []
    for group, seeds, arm_index in [
        ("first", range(2031, 2041), 0), ("confirm", range(2051, 2061), 1),
    ]:
        sp_values = []
        for seed in seeds:
            path = DATA / "raw" / "V3" / "G1_mechanisms" / "units" / f"strict_pure_s{seed}" / "result.json"
            sp = json.loads(path.read_text(encoding="utf-8"))
            assert sp["online_unique"] == 1700 and sp["offline_full_calls"] == 0
            sp_values.append(float(sp["canonical_hv"]))
            assert sp_values[-1] == plot["SP", seed]
        for method, arms in BASELINES.items():
            values = []
            for seed, sp_hv in zip(seeds, sp_values):
                if group == "first":
                    record = originals[arms[arm_index], seed]
                    source = DATA / "raw" / "V2" / "runs" / "main_run_level.csv"
                else:
                    record, source = later[arms[arm_index], seed]
                hv = float(record["canonical_hv"])
                assert hv == plot[method, seed]
                values.append(hv)
                differences.append({
                    "group": group, "baseline": method, "seed": seed,
                    "sp_hv": sp_hv, "baseline_hv": hv, "paired_difference": sp_hv - hv,
                    "sp_source": f"evidence/raw/V3/G1_mechanisms/units/strict_pure_s{seed}/result.json",
                    "baseline_source": source.relative_to(ROOT).as_posix(),
                })
            family[group + ":" + method] = comparison(sp_values, values)
    assert len(differences) == 100 and len(family) == 10
    adjust(family)
    summary = []
    grouped = {"first": {}, "confirm": {}}
    for key, record in family.items():
        group, baseline = key.split(":")
        grouped[group][baseline] = record
        summary.append({
            "analysis_family": "V5_posthoc_SP_external_10", "group": group,
            "baseline": baseline, "n": record["n"], "mean_delta_hv": record["delta"],
            "ci_low": record["ci"][0], "ci_high": record["ci"][1],
            "wins": record["wtl"][0], "ties": record["wtl"][1], "losses": record["wtl"][2],
            "p_raw": record["p_raw"], "p_holm": record["p_holm"],
        })
    write("T_SP_vs_baselines.csv", summary)
    write("SP_baseline_paired_records.csv", differences)

    system = read(DATA / "plot_data" / "v4_system_tradeoffs.csv")
    metrics, kpi_rows = {}, []
    for metric, unit in [
        ("raw_latency_mean_ms", "ms"), ("f2_compute_J", "MJ"), ("cloud_input_data_MB", "decimal MB"),
    ]:
        pairs = {(r["method"], int(r["seed"])): float(r["value"])
                 for r in system if r["metric"] == metric}
        a = [pairs["FULL", seed] for seed in range(2031, 2041)]
        b = [pairs["CCMO", seed] for seed in range(2031, 2041)]
        result = comparison(a, b)
        metrics[metric] = {
            "unit": unit, "n": 10, "delta": result["delta"], "ci": result["ci"],
            "differences": result["differences"], "inference": "DESCRIPTIVE_NO_P_TEST",
        }
        kpi_rows.append({
            "metric": metric, "unit": unit, "n": 10, "delta_FULL_minus_CCMO": result["delta"],
            "ci_low": result["ci"][0], "ci_high": result["ci"][1],
        })
    write("T_representative_paired_tradeoffs.csv", kpi_rows)
    (OUT / "analysis.json").write_text(json.dumps({
        "sp_external": grouped, "system_descriptive": metrics,
        "status": "POSTHOC_NOT_ORIGINAL_CONFIRMATORY_PROTOCOL",
        "bootstrap": {"resamples": 20000, "random_state_seed": 91723},
        "original_statistics_sha256": hashlib.sha256((DATA / "paired_statistics.csv").read_bytes()).hexdigest(),
    }, indent=2), encoding="utf-8")
    lines = [
        r"\ifdim\columnwidth<\textwidth", r"\begin{table}[H]", r"\else", r"\begin{table}[!htbp]", r"\fi", r"\centering",
        r"\caption{Post-hoc SP--baseline paired HV contrasts under Protocol A.}",
        r"\label{tab:sp_external}", r"\footnotesize",
        r"\setlength{\tabcolsep}{1pt}",
        r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lrrrr@{}}",
        r"\toprule", r"Baseline & $\Delta$HV & 95\% CI & W/T/L & $p_H$ \\",
    ]
    for group in ["first", "confirm"]:
        lines += [r"\midrule", rf"\multicolumn{{5}}{{l}}{{{'Original: 2031--2040' if group == 'first' else 'Confirmation: 2051--2060'}}} \\"]
        for name, record in grouped[group].items():
            lo, hi = record["ci"]
            lines.append(f"{name} & {record['delta']:+.4f} & "
                         f"[{lo:+.4f}, {hi:+.4f}] & "
                         f"{'/'.join(map(str, record['wtl']))} & {record['p_holm']:.4f}" + r" \\")
    lines += [
        r"\bottomrule", r"\end{tabular*}",
        r"\end{table}",
    ]
    (ROOT / "tables" / "v5_sp_external.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    lines = [
        r"\begin{table}[H]", r"\centering",
        r"\caption{Descriptive paired representative-solution differences: FULL minus CCMO.}",
        r"\label{tab:paired_system}", r"\small",
        r"\begin{tabularx}{\columnwidth}{@{}Yrr@{}}", r"\toprule",
        r"Metric & Mean difference & Pointwise 95\% CI \\", r"\midrule",
    ]
    for name, label in [
        ("raw_latency_mean_ms", "Raw latency (ms)"),
        ("f2_compute_J", "Compute energy (MJ)"), ("cloud_input_data_MB", "Cloud input (decimal MB)"),
    ]:
        record = metrics[name]
        lines.append(f"{label} & {record['delta']:+.4f} & "
                     f"[{record['ci'][0]:+.4f}, {record['ci'][1]:+.4f}]" + r" \\")
    lines += [
        r"\bottomrule", r"\end{tabularx}",
        r"\end{table}",
    ]
    (ROOT / "tables" / "v5_paired_system.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"sp_external": summary, "system_descriptive": kpi_rows}, indent=2))


if __name__ == "__main__":
    main()
