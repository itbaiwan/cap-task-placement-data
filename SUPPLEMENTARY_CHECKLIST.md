# Paper-to-file map

The archive starts from archived run outcomes. Use [reproduce.py](reproduce.py) from the repository root. Each run builds a fresh directory from the frozen inputs, including the WS+ endpoint records. The reference files stay in place.

## Tables and figures

| Paper item | Inputs or results | Reference table |
| --- | --- | --- |
| Figure 1 | [Schematic source](figure_sources/draw_architecture_v33.py) · [Preview](docs/cap-framework.png) | Conceptual diagram |
| Table 3 and Figure 2 | [Original records](evidence/raw/V2/runs/main_run_level.csv), [E02](evidence/raw/V2/runs/E02/units/), [G1](evidence/raw/V3/G1_mechanisms/units/) | [Quality](tables/v4_main.tex) |
| Table 4 and Figure 2 | [SP paired observations](evidence/v5/SP_baseline_paired_records.csv) · [Summary](evidence/v5/T_SP_vs_baselines.csv) | [SP vs. baselines](tables/v5_sp_external.tex) |
| Table 5 and Figure 3 | [Mechanism runs](evidence/raw/V3/G1_mechanisms/units/) · [Paired statistics](evidence/paired_statistics.csv) | [Admission](tables/v4_mechanisms.tex) |
| Table 6 | [Scale runs](evidence/raw/V3/G3_system/units/) for S1 and S3 only, seeds 2111–2115 | [Scale](tables/v4_scale.tex) |
| Table 7 and Figure 4 | [Historical learned runs](evidence/raw/REC/derived/run_level_metrics.csv) · [SP recovery pairs](evidence/v36/recovery_runs.csv) | [Combined recovery results](tables/v6_recovery.tex) |
| Tables 8–9 | [Corrected units](evidence/raw/V3/unified_1700/units/), [WS+ endpoints](evidence/v37/ws_plus_capped/), [SP endpoints](evidence/v36/run_level_hv.csv) | [Methods](tables/v7_seeded.tex) · [Contrasts](tables/v7_seeded_contrasts.tex) |
| Table 10 and Figure 5 | [Matched total records](evidence/raw/V3/G2_costs/units/) · [Checkpoint counts](evidence/checkpoint_actual_counts.csv) | [Budget](tables/v4_budget.tex) |
| Table 11 and Figure 6 | [Selected solutions](evidence/raw/V2/runs/E05/representative_kpi_by_seed.csv) · [SP metrics](evidence/raw/V3/G3_system/g3a_kpi_by_seed.csv) | [System metrics](tables/v4_kpi.tex) |
| Table 12 | [G1](evidence/raw/V3/G1_mechanisms/units/) online search seconds | [Descriptive timing](tables/v4_cost.tex) |
| Tables S2–S4 | [Run manifest](evidence/run_manifest.csv) · [HV by seed](evidence/plot_data/v4_quality_overview.csv) | [Seed tables](tables/v4_seed_supplement.tex) · [FULL effects](tables/v4_effect_supplement.tex) |
| Table S5 | [Held-out predictions](evidence/raw/V2/runs/E01/units/) for 2031–2040 | `predictor_recomputed` in [verified results](evidence/verified_results.json) |
| Table S7 | [Selected-solution paired effects](evidence/v5/T_representative_paired_tradeoffs.csv) | [Representative solutions](tables/v5_paired_system.tex) |
| Tables S8–S9 | [Endpoint HV](evidence/v37/run_level.csv) · [Recovery records](evidence/v36/recovery_runs.csv) | [Both tables](tables/v7_seed_supplement.tex) |

Tables 1–2 define notation and configuration. Tables S1 and S6 describe admission and adapters. These descriptive tables and the algorithm pseudocode are part of the paper. The 14 TeX fragments cover ten main result tables and six supplementary tables. Table S5 is verified numerically. Figure 1 is drawn from a schematic specification. Figures 2–6 use the archived observations.

## Evidence boundaries

- The older learned recovery study contains 120 rows. The 80 infeasible-start rows support its discovery analysis. The SP ablation has 40 infeasible-start and 40 ordinary-start records. Keep the two observation conventions separate.
- The [diagnostic counters](evidence/raw/V3/G0_diagnostics/g0a_instrumented_counts.json) support the discussion in §S2. See the [data guide](DATA_GUIDE.md) for the observer limitation and excluded measurements.
- The [adapter notes](THIRD_PARTY_NOTICES.md) describe the third-party methods. Original search and instrumentation code are outside the distribution. The input arrays and derived tables cannot by themselves recreate each search trajectory.

## Execution order

The driver runs these scripts in an isolated output directory. Running individual scripts in the archive root can overwrite reference files.

1. `build_v4_evidence.py` checks the original runs, identity partitions, predictor diagnostics and historical recovery estimates.
2. `plot_v4_results.py` exports five plot-data CSV files. `build_v5_analysis.py` uses them for the additional SP and selected-solution comparisons.
3. `build_v36_tables.py` recomputes the SP ablation, reads the learned recovery results, and supplies the SP endpoints and macros to `build_v37_tables.py`. The latter uses the corrected heuristic batch.
4. In full mode, `plot_publication_results.py` renders Figures 2, 3 and 5, `plot_v37_figures.py` renders Figures 4 and 6, and `draw_architecture_v33.py` renders Figure 1.
5. The driver checks 35 files. These comprise 20 CSV or JSON outputs, 14 TeX fragments and [one macro file](v37_numbers.tex). The intermediate `v4_recovery.tex` contains the learned results only. Table 7 uses the combined `v6_recovery.tex`.

The identifiers V2, V3, v5, v36 and v37 distinguish historical analysis batches. They do not indicate the version of the paper or the repository release.
