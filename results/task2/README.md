# Task 2: frozen Task 3 materials

The current Task 2 exports use the completed Task 3 experiment's split and histories. Run `python scripts/generate_policymakers.py` from the repository root to rebuild them from frozen inputs.

| File | Contents |
| --- | --- |
| `policymaker_types.csv` | Five rule definitions and true preference ratios |
| `true_policy_surfaces.png` | Continuous rules at zero expectations and output gaps |
| `scenario_split.csv` | 48 training and 48 main-test states; exact Task 3 membership |
| `decision_histories.csv` | Five types × ten histories × 20 decisions = 1,000 rows |
| `context_index.csv` | All 645 frozen contexts, conditions, labels and history lengths |
| `test_targets.csv` | Five types × 48 main-test states = 240 answers |
| `neutral_control.csv` | Five zero decisions for S000 |
| `run_metadata.json` | Frozen source hashes and export specification |
| `check_report.txt` | Export validation |

Sources: [Task 3 test scenarios](../../data/task3/synthetic/test_scenarios.csv) and [contexts](../../data/task3/design/contexts.jsonl). The exporter performs no random split search or history resampling. For each history ID, types share macro states; histories of lengths 2, 5, 10 and 20 are prefixes of the supplied full sequence.

See the [current Task 2 Word note](../../docs/task2_progress_note.docx) and [methods](../../docs/methods.md). The end-to-end saved-table check is `python scripts/verify_results.py`.
