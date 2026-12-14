# CAP · Cloud–edge task placement

**Experimental data and analysis scripts** for *CAP: Constraint-Guided Evolutionary Optimization for Cloud–Edge Task Placement under Limited Evaluations*  
Jialiang Lin and Lujie Zhong · Capital Normal University

[Quick start](#quick-start) · [Paper-to-file map](SUPPLEMENTARY_CHECKLIST.md) · [Data guide](DATA_GUIDE.md) · [Statistical protocol](STATISTICS_PROTOCOL.md) · [Citation](CITATION.cff)

CAP ranks candidate placements using constraint information and checks proposed recovery moves against the entire placement. Both operations share a limited budget of complete evaluations. The study asks how admission affects endpoint quality and how recovery affects the discovery of a feasible placement.

![The CAP framework links candidate admission, complete-record acquisition, population updates and feasibility recovery.](docs/cap-framework.png)

*Figure 1. The optional learned branch supplies advisory information. The constraint-only configuration (SP) bypasses learned ranking. GitHub Copilot assisted with the arrangement of components and connectors.*

## What this archive reproduces

Run the analysis to recover statistics, table entries and plots from archived observations. The inputs cover **50 fixed synthetic snapshots**. Latency, energy and cloud-path metrics come from the model. The original optimizer, baseline implementations, training code and scenario generator are outside this distribution. The commands below do not launch new searches.

| Evidence | Where to start |
| --- | --- |
| Scenario inputs and initial placements | [Snapshot index](evidence/snapshots/index.csv) · [Array definitions](DATA_GUIDE.md) |
| Standard initialization | [Summary by method](evidence/main_summary.csv) · [100 paired SP comparisons](evidence/v5/SP_baseline_paired_records.csv) |
| Identical heuristic-enriched starts | [Seed-level endpoints](evidence/v37/run_level.csv) · [12 post-hoc contrasts](evidence/v37/statistics.json) |
| Discovery from infeasible starts | [SP ablation](evidence/v36/recovery_runs.csv) · [Separate learned study](evidence/raw/REC/derived/run_level_metrics.csv) |
| Record budgets and system metrics | [Actual checkpoint counts](evidence/checkpoint_actual_counts.csv) · [Selected placements](evidence/plot_data/v4_system_tradeoffs.csv) |

## Quick start

Use a 64-bit installation of Python 3.12. Start in the directory containing this README. Verify the downloaded files with the Python standard library.

```bash
python reproduce.py --verify-only
```

Create a fresh environment and run the complete analysis. These commands call the environment's interpreter directly.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe reproduce.py
```

**Linux or macOS**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python reproduce.py
```

To skip PDF rendering, install [requirements-tables.txt](requirements-tables.txt) in place of the full requirements and pass `--tables-only` to the driver. Matplotlib is used to derive the plot-data tables. Keep Python assertions enabled.

## Expected results

A successful run ends with **PASS** and a new directory under `build/analysis_*/`. The driver checks 50 initial populations and 6,000 placement keys, then compares **35 derived files**, including 14 TeX fragments and the manuscript macros. The full run also renders six one-page PDF figures. Open `verification.json` in the output directory for the list of checked files. Each step writes its own log there.

| Check | Result | Interpretation |
| --- | --- | --- |
| SP recovery vs. disabled recovery | 18/20 vs. 3/20 | Infeasible starts, first retained feasible solution measured at generation end |
| SP+H minus RND+H | +0.00522 / +0.00638 | Mean paired endpoint hypervolume differences, original / confirmation groups |
| SP+H minus CCMO+H | −0.00259 / −0.00500 | CCMO+H has higher mean hypervolume in both groups |

The two ten-seed groups come from the same generator. The recovery studies use different observation times. See the [statistical protocol](STATISTICS_PROTOCOL.md) for pairing, uncertainty and multiplicity corrections. Matching the number of complete records does not equalize screening effort or elapsed time.

## Archive layout

- [evidence/](evidence/) contains reference data, recorded inputs and derived statistics. Historical directory numbers identify experiment batches.
- [figure_sources/](figure_sources/) contains the analysis, table and figure scripts. Run them through [reproduce.py](reproduce.py) to preserve the reference files.
- [tables/](tables/) contains reference TeX fragments. Their formatting depends on the paper's preamble. No TeX installation is needed for the analysis.
- [SHA256SUMS](SHA256SUMS) records the bytes of each distributed file except the manifest itself.

## Citation and provenance

Cite Lin and Zhong, *CAP: Experimental data and analysis scripts for cloud–edge task placement under limited evaluations*, and identify the version or commit you used. [CITATION.cff](CITATION.cff) contains the dataset metadata. See [third-party notices](THIRD_PARTY_NOTICES.md) for the historical baseline implementations and [CHANGELOG.md](CHANGELOG.md) for archive changes.
