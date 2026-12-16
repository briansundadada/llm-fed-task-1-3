TASK 3 — HISTORICAL-DISTRIBUTION ROBUSTNESS

CONTENTS
- task3.py: prepares historical scenarios, benchmark results, request JSONL, plain Excel and figures; later scores actual DeepSeek responses.
- task3_teacher_aligned_analysis.py: shared policy-rule/data helper module required by task3.py.
- deepseek_runner.py: submits prepared requests to DeepSeek API; reads DEEPSEEK_API_KEY from the local environment only.
- macro_quarterly_2000_2025.csv, contexts.jsonl, prompts.json, test_scenarios.csv, DeepSeek_group_results.csv: required input data.
- requirements.txt: Python dependencies.

RUN STAGE 1 (NO API)
Open PowerShell in this folder:
  pip install -r requirements.txt
  python task3.py

This creates robustness_output/ including:
  empirical_robustness_requests.jsonl
  empirical_robustness_response_template.csv
  empirical_test_scenarios_with_truth.csv
  Task3_Robustness_Results.xlsx
  robustness_figures/

RUN A 5-REQUEST DEEPSEEK TEST
Set a NEW API key locally (do not paste it into chat or source files):
  $env:DEEPSEEK_API_KEY="YOUR_NEW_KEY"
Then:
  python deepseek_runner.py --limit 5

If successful, run remaining requests:
  python deepseek_runner.py --all

The runner saves valid outputs incrementally and skips completed request IDs on reruns.
It writes:
  robustness_output/empirical_deepseek_responses.csv

RUN STAGE 2 (AFTER RESPONSES)
  python task3.py --responses robustness_output/empirical_deepseek_responses.csv

This scores the actual model responses and updates the plain-data Excel and figures.

IMPORTANT
- This is a distribution-shift robustness extension: the original synthetic histories are retained, while held-out macroeconomic test situations are replaced with US historical quarters.
- Ground-truth policy decisions are generated from the known synthetic policymaker rules. They are NOT actual Federal Reserve decisions.
- The empirical robustness test is complete only after all 48,375 request IDs have valid unique model predictions.
- Excel output is intentionally plain data only; no custom colors, fonts, sizes, fills or borders.
- Do not use the previously exposed API key. Revoke it and create a new one.
