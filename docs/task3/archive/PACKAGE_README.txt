TASK 3 — HISTORICAL US DATA: CONSOLIDATED HANDOFF PACKAGE

Purpose
This package consolidates the existing completed empirical run, its data, analysis outputs,
code, and the exact report/figure versions used for presentation. The user requested that
the existing conclusions remain unchanged and that no new DeepSeek run be performed.

SOURCE-OF-TRUTH RULES
1. The included FINAL Word report is the approved narrative and conclusion version.
2. The included FINAL Excel is the scored/statistical results workbook from the completed run.
3. The five PNGs in 01_Final_Results/Figures are copied byte-for-byte from the five figures
   embedded in the FINAL Word report. They are the canonical presentation figures.
4. The Python analysis scripts are retained as the analysis/reproduction code. Their plot
   styling/output should not be treated as the authority for the report's final figure artwork
   unless separately regenerated and validated. Use sync_report_figures.py to restore the
   report's exact figure assets after any code run.

IMPORTANT: NO NEW MODEL RUN
- This package does not rerun DeepSeek and does not require an API key for inspecting results.
- The sync_report_figures.py script only extracts the approved figures from the Word report.
- It does not recalculate statistics, modify the workbook, or change conclusions.

COMPLETED RUN METADATA
- Raw macro quarters: 104
- Complete-case macro quarters: 75 (2007Q1–2025Q3)
- Contexts: 645
- Requests created: 48,375
- Responses supplied: True
- See 01_Final_Results/run_metadata.json and the Excel Run status / Response validation sheets
  for the recorded run status and data-quality checks.

FOLDER GUIDE
01_Final_Results/
  Task3_Robustness_Results_FINAL.xlsx: results workbook from the completed run.
  Task3_Historical_US_Robustness_Analysis_FINAL.docx: approved report version.
  Figures/: five canonical figures copied from that report.
  Scored CSVs, diagnostics, and run metadata.

02_Raw_Data/
  DeepSeek raw responses, US macro data, and original Task 3 comparison inputs.

03_Experiment_Design/
  Contexts, prompts, request JSONL, historical scenarios with synthetic-rule truth,
  and response template.

04_Code/
  task3.py, task3_teacher_aligned_analysis.py, deepseek_runner.py,
  requirements.txt, README_Task3.txt, and sync_report_figures.py.

INTERPRETATION NOTE
The test inputs are historical US macroeconomic quarters. The policy-decision ground truth
used for evaluation is generated from the experiment's known synthetic policymaker rules;
it is not a record of actual Federal Reserve decisions.

No API keys or secrets are included.


DATA ALIGNMENT NOTE (2026-11-20)
The workbook summary sheets are the numerical source for the report's plotted series:
- Figure 3 / Empirical MAE summary: mean MAE and confidence intervals by type,
  condition, history length, and conflict direction.
- Figure 4 / Preference summary: median estimated preference ratio and valid/total
  context counts by type, condition, history length, and conflict direction.
- Figure 5 / Label shift summary: mean absolute prediction shift and confidence
  intervals by type, condition, history length, and conflict direction.
The plotting function in task3.py has been updated to keep conflict directions separate,
matching the report's data grouping. This is a local plotting-code update only; it does
not rerun DeepSeek, alter raw responses, recalculate the workbook, or change conclusions.
