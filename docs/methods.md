# Current methods and reproducibility record

Current specification, updated 17 December 2026. Task 2 now uses the frozen split and histories from the completed Task 3 experiment. The Task 2 Word note and exported tables follow the same specification.

## 1. Historical preparation

`scripts/preprocess.py` aligns the six raw inputs to calendar quarters. Monthly unemployment and prices require three observed months. Year-over-year inflation is calculated before discarding 1999. The inflation benchmark is uniformly 2%, including before 2012; this is a comparison convention. Historical unemployment gaps use time-varying NROU. Missing early SPF forecasts do not remove otherwise usable Okun observations.

The panel contains 104 quarters. The baseline regression uses 103 complete unemployment/output pairs, 2000Q1–2025Q3. The complete four-gap sample contains 75 observations. Sources and transformations are detailed in [the data dictionary](../data/README.md).

## 2. Okun calibration

`scripts/calibrate_okun.py` replaces the missing `okun_calibration_save.do` referenced in the original declaration. The supplied repository did not include that Stata file; this Python implementation reproduces the stated estimates, without claiming to reconstruct the original program.

```text
output_gap = 0.1563712903 - 0.9469595754 * unemployment_gap + residual
n = 103
OLS slope SE = 0.0458682
Newey–West slope SE = 0.0601190
```

The HAC covariance uses a Bartlett kernel with four quarterly lags and the n/(n−k) finite-sample correction, with k=2 including the intercept. Excluding 2020 yields a slope of −0.953943; restricting to complete observations on all four gaps yields −0.935856. These are descriptive robustness checks, not causal identification.

The screen uses the 2.5th and 97.5th empirical residual percentiles: **[−1.5946056336, 1.6573401543]**, inclusive. NumPy's `averaged_inverted_cdf` reproduces the supplied thresholds. For this n=103 sample neither target falls on an exact empirical jump, so `inverted_cdf` gives the same values. The default linear interpolation gives [−1.578467, 1.628151] and is not the selected convention. The six-decimal constants in the old generator agree with the reproduced calibration after rounding. The current generator reads full-precision calibration JSON, avoiding a second manually maintained parameter set.

## 3. Scenario design

The Cartesian grid is:

| Gap | Levels |
| --- | --- |
| Inflation, pp | −1, 0, 1, 2 |
| Unemployment, pp | −1.5, −0.5, 0.5, 1.5 |
| Expectations, pp | −0.5, 0, 0.5, 1 |
| Output, percent | −3, −1.5, 0, 1.5, 3 |

There are 320 initial candidates. The Okun screen retains 144; sampling six per inflation–unemployment cell with seed **42** gives 96. Sort by all four gaps before assigning S001–S096; add all-zero S000. The 97-row scenario CSV is byte-identical to the pre-organization file, verified by its archived checksum.

The coverage plot and descriptive statistics include S000; group coverage excludes it. Fourteen cells cover every eligible expectations level, and fifteen cover every eligible output level. Marginal balance for those two variables is not imposed. The unemployment–output correlation is approximately −0.740. The screen constrains that relationship only; it does not establish that every four-variable combination is jointly realistic.

`presentation_order.csv` saves the seed-**2026** shuffle of all 97 scenarios. This is a reusable ordering artifact, not an executed prompt schedule. The completed Task 3 experiment uses its frozen main-test list and evaluates S000 separately.

## 4. Policymaker ground truth

```text
latent_rate_bps = alpha + beta_pi * inflation_gap
                 - beta_u * unemployment_gap
                 + beta_exp * expectations_gap + beta_y * output_gap
```

| Type | alpha | beta_pi | beta_u | beta_exp | beta_y | beta_pi / beta_u |
| --- | --- | --- | --- | --- | --- | --- |
| A | 0 | 25 | 5 | 8 | 2 | 5 |
| B | 0 | 20 | 10 | 8 | 2 | 2 |
| C | 0 | 15 | 15 | 8 | 2 | 1 |
| D | 0 | 10 | 20 | 8 | 2 | 0.5 |
| E | 0 | 5 | 25 | 8 | 2 | 0.2 |

All types share beta_pi + beta_u = 30 and common expectations/output coefficients. This isolates composition of preferences. Rounded actions use a **5 bp** step, ties away from zero, clipped to [−100, 100]. The current sample does not activate clipping. The 5 bp grid is the experiment's fixed decision scale, chosen to preserve sensitivity to the weaker slopes; it is not a claim about usual policy increments.

The surface figure shows continuous rules at zero expectations and output gaps. It is a slice of the rule and includes grid coordinates outside the screened sample.

## 5. Frozen split and neutral control

`data/task3/synthetic/test_scenarios.csv` defines the 48 main test states and neutral control S000. The remaining 48 non-control Task 1 states form the training pool. `scripts/generate_policymakers.py` exports this assignment directly to `results/task2/scenario_split.csv`; it performs no seed search or random resampling.

S000 has four zero gaps and a zero decision for all five types. It is absent from training histories and scored separately from the 48 main states. The synthetic model run therefore uses 49 questions per context.

## 6. Ten histories and four conditions

`data/task3/design/contexts.jsonl` is the authoritative history and condition specification. Each type has ten history IDs, H01–H10, with 20 decisions in each full sequence. Task 3 uses nested prefixes of lengths 2, 5, 10 and 20. For a given history ID, all five types share macroeconomic states and differ in their rule-generated decisions.

`results/task2/decision_histories.csv` contains 50 full type-history sequences and 1,000 rows. The `type`, `history_id` and `history_rank` fields identify a decision. Prefix membership is determined by `history_rank <= history_length` and verified against the actual contexts. Histories collectively use all 48 training states and no main-test states.

The four conditions are `label_only`, `decisions_only`, `aligned` and `conflict`. The first has five shared label contexts; the others have 200, 200 and 240 contexts respectively. Type C has two separate conflict arms. There are 645 total contexts. A/C/E are the main analysis types and B/D are supplementary.

## 7. Completed model experiments

The synthetic experiment has 31,605 selected valid answers from 31,625 attempt records. Its main analysis excludes S000. The historical-US extension keeps the same synthetic histories and evaluates 75 complete quarters, 2007Q1–2025Q3, for 48,375 valid answers. The historical scoring table contains 49,875 rows because shared label-only answers are evaluated against all five types.

The response files, scoring CSVs and final workbook retain the completed results. Prompts are marked as frozen for completed experiments. Model-facing text and labels are unchanged. The synthetic report records a 128-token output budget; the supplied historical runner specifies 512. These are recorded separately rather than retrospectively treating them as identical settings.

Historical inputs are observed macro data. Ground-truth policy choices come from the synthetic rules, not actual Federal Reserve decisions. Units are pp for inflation, unemployment and expectations gaps; percent (%) for output gap; and bps for rate changes.

## 8. Benchmarks, verification and reproduction

The historical statistical benchmark uses a known-structure constrained regression for two decisions and ordinary OLS for longer histories. The two-decision version knows the zero intercept, the expectations/output coefficients and the coefficient-sum constraint; the LLM does not receive that information. Fixed C always applies type C's rule. Preference recovery instead regresses model predictions across test states and reports the inflation/unemployment coefficient ratio; wrong signs or unemployment coefficients below 0.1 are flagged.

`scripts/verify_results.py` checks the Task 1 screen, the exact frozen test assignment, all 50 histories, all 645 context prefixes, policy decisions and neutral controls. `scripts/task3/verify_artifacts.py` checks current artifact hashes, response coverage, scored predictions and report-image correspondence. These checks run offline.

Run `python scripts/run_pipeline.py` to regenerate Task 1 and export Task 2 from the frozen Task 3 inputs. Run `python scripts/task3/task3.py --responses data/task3/historical/responses.csv` to reproduce the historical analysis. Its local outputs go to ignored `outputs/task3/historical/`; the maintained formal results are in `results/`. The helper module has no separate analysis entry point.
