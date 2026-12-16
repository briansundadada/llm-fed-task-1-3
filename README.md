# LLM-Fed: Learning Policymaker Preferences from Decisions

Research materials for testing whether an LLM can infer a policymaker's inflation–employment preferences from observed decisions, and how verbal descriptions affect predictions when labels agree or conflict with behavior.

The repository contains scenario construction (Task 1), synthetic policymaker rules (Task 2), and completed DeepSeek experiments on synthetic and historical US macroeconomic scenarios (Task 3).

**Start here:** [Task 3 guide / 新增内容说明（中文）](docs/task3/README.md) · [Data dictionary](data/task3/README.md) · [Results guide](results/task3/README.md)

## Research workflow

| Stage | Purpose | Materials |
| --- | --- | --- |
| Task 1 | Calibrate an Okun relationship from US macro data; screen and sample 96 synthetic situations plus neutral control S000 | [Methods](docs/methods.md), [scenarios](results/task1/scenarios.csv) |
| Task 2 | Define five policymakers with inflation/employment weight ratios of 5, 2, 1, 0.5, 0.2; construct histories and test targets | [Rules](results/task2/policymaker_types.csv), [frozen Task 3 materials](results/task2/README.md) |
| Task 3 — synthetic | Compare label only, decisions only, aligned labels, and conflicting labels; vary history length across 2, 5, 10, 20 decisions | [Experiment report](docs/task3/synthetic_experiment.docx), [group results](results/task3/synthetic/group_results.csv) |
| Task 3 — historical | Keep synthetic decision histories and replace test inputs with 75 historical US quarters, 2007Q1–2025Q3 | [Final report](docs/task3/historical_robustness.docx), [results workbook](results/task3/historical/robustness_results.xlsx) |

Historical macroeconomic inputs are observed data. Policy decisions used as ground truth come from the known synthetic rules, not actual Federal Reserve decisions.

## Completed experiments

| Experiment | Contexts | Test situations | Valid answers | Supplied response records |
| --- | ---: | ---: | ---: | ---: |
| Synthetic | 645 | 48 main + S000 | 31,605 | 31,625, including 20 unsuccessful attempts |
| Historical US | 645 | 75 quarters | 48,375 | 48,375 |

The four conditions share five policymaker types and ten histories per type at each history length. Type C has two separate conflict directions. Five label-only contexts are shared across evaluations; they are not independent history replications.

The supplied reports find that more decision history generally improves predictions, while labels continue to influence them. Prediction accuracy and recovery of preference coefficients are separate outcomes. Read the reports and workbook for type-specific results and qualifications.

![DeepSeek prediction error on historical US scenarios](results/task3/historical/figures/Robustness_MAE_by_condition.png)

The five published figures match the current final Word report. The output-gap unit label is corrected to percent (%). Model responses, scored tables and workbook values retain the completed experimental results.

## Repository layout

```text
data/
  raw/                           Task 1 source snapshots
  processed/                     Task 1 quarterly panel
  task3/
    design/                      Frozen contexts, prompts, historical requests and truth
    synthetic/                   Synthetic test states and original response attempts
    historical/                  Historical macro input and completed responses
scripts/
  *.py                           Existing Task 1/2 pipeline
  task3/                         Historical analysis, API runner, artifact verification
results/
  task1/                         Scenario construction and calibration
  task2/                         Rules and frozen Task 3 history/split materials
  task3/
    synthetic/                   Supplied synthetic group results
    historical/                  Final workbook, scored tables and figures/
docs/
  methods.md                     Current Task 1/2 methods aligned to Task 3
  meeting_summary.md             Current Chinese project summary
  task3/                         Task 3 guide, original reports and migration manifest
    archive/                     Earlier report, original handoff notes and source code
requirements.txt                 Existing Task 1/2 environment
requirements-task3.txt           Task 1/2 dependencies plus SciPy and openpyxl
outputs/                         Local reruns; ignored by Git
```

Task 2 and Task 3 use the same frozen split and histories. The Task 2 exporter reads `data/task3/` directly: 48 training states, 48 main-test states, S000 as a separate control, and ten histories per type. The old split-search and single-history scheme have been removed.

## Verify and reproduce

Run commands from the repository root. The offline analysis was checked with Python **3.9.13**, NumPy **2.0.2**, pandas **2.3.3**, Matplotlib **3.9.4**, SciPy **1.13.1**, and openpyxl **3.1.5**.

Check supplied Task 3 files without installing analysis dependencies:

```text
python scripts/task3/verify_artifacts.py
```

Create an environment and reproduce the historical analysis from completed responses:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-task3.txt
.venv\Scripts\python.exe scripts/task3/task3.py --responses data/task3/historical/responses.csv
```

On macOS/Linux, use `.venv/bin/python` instead of `.venv\Scripts\python.exe`.

This makes no API calls and writes to `outputs/task3/historical/`. Omitting `--responses` prepares requests and benchmark outputs only. Reproduced plots can differ in appearance from the published report assets. The original synthetic collection/scoring pipeline was not supplied; its responses, group results, prompt specification and report are included.

To run the existing Task 1/2 pipeline:

```text
python scripts/run_pipeline.py
```

That pipeline regenerates Task 1 and exports Task 2 from the frozen Task 3 inputs. It does not call a model or resample the formal histories. See [Task 1/2 methods](docs/methods.md) and [source data provenance](data/README.md).

New model collection is a separate, explicit operation documented in the [Task 3 guide](docs/task3/README.md). Completed results can be inspected and reproduced offline.

## Preservation and GitHub packaging

All 32 files supplied in the former `新加的内容/` folder are accounted for in the [file manifest](docs/task3/file_manifest.json), which records current hashes and authorized documentation/code updates. One byte-identical group-results duplicate is consolidated. The 166 MB request JSONL is stored as a **3.7 MB lossless gzip** file, which the API runner reads directly. No Git LFS setup is needed for these files.

The [organization record](docs/task3/organization.md) describes path changes and verification results. `.gitattributes` preserves research-artifact bytes across platforms; local outputs, caches, virtual environments and credentials are excluded by `.gitignore`.

No software license has been selected. Data attribution remains in [data/README.md](data/README.md).
