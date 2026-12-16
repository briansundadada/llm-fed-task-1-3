# Task 3 results

Supplied result tables and workbook values are preserved. The distribution figure has a corrected output-gap unit label (%) and matches the updated report. Local analysis reruns write to `outputs/task3/`, outside this published-results directory.

| File | Purpose |
| --- | --- |
| [`synthetic/group_results.csv`](synthetic/group_results.csv) | 665 group evaluations from the original synthetic experiment; includes shared label-only evaluations |
| [`historical/robustness_results.xlsx`](historical/robustness_results.xlsx) | Final historical experiment workbook, 17 sheets |
| [`historical/empirical_deepseek_scored_by_request.csv`](historical/empirical_deepseek_scored_by_request.csv) | 48,375 unique requests with predictions, macro inputs and type-specific truth |
| [`historical/empirical_deepseek_scored_by_type.csv`](historical/empirical_deepseek_scored_by_type.csv) | 49,875 scoring rows; label-only predictions evaluated against each of five types |
| [`historical/historical_tradeoff_diagnostics.csv`](historical/historical_tradeoff_diagnostics.csv) | Six diagnostics of policy disagreement and clipping in the historical test set |
| [`historical/run_metadata.json`](historical/run_metadata.json) | Run counts and coverage, with the current workbook filename |

There are **48,375 historical model answers**, not 49,875 independent answers. The extra scoring rows evaluate the same 375 label-only predictions against five types instead of one. Synthetic results similarly include 665 group evaluations from 645 model contexts.

## Workbook guide

- `Run status`, `Data quality`, `Design coverage`, `Response coverage`, `Response validation`: sample, design and response completeness.
- `Distribution stats`, `Tradeoff diagnostics`: test distributions and ability to distinguish policy rules.
- `Benchmark by history`, `Benchmark summary`, `DeepSeek vs benchmarks`: regression and fixed-C comparisons.
- `Empirical MAE by group`, `Empirical MAE summary`, `Label-only MAE`: prediction errors.
- `Preference by context`, `Preference summary`: recovered ratios and valid-estimate counts.
- `Label shift by group`, `Label shift summary`: paired prediction changes relative to decisions only.

MAE is first calculated across 75 quarters within a history context. Confidence intervals summarize history groups. Type C's two conflict directions remain separate. Invalid preference recoveries are retained as flagged/missing outcomes in the original analysis.

## Published figures

The following are byte-identical to the five embedded image assets in the [final report](../../docs/task3/historical_robustness.docx):

1. [Input distributions](historical/figures/Robustness_distribution_comparison.png)
2. [Benchmarks](historical/figures/Robustness_benchmark_comparison.png)
3. [Prediction MAE](historical/figures/Robustness_MAE_by_condition.png)
4. [Preference recovery](historical/figures/Robustness_preference_recovery.png)
5. [Label influence](historical/figures/Robustness_label_influence.png)

The [synthetic report](../../docs/task3/synthetic_experiment.docx) and final historical report retain the supplied conclusions. The historical report corrects the output-gap unit and explains the two-decision benchmark's extra information. Reproduction code may generate different figure styling; published images match the current report.
