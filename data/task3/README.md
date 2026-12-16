# Task 3 data

These are the frozen inputs and supplied model-response records for the completed Task 3 experiments. The [Task 3 guide](../../docs/task3/README.md) explains the experimental conditions; [upstream macro provenance](../README.md) documents the economic series.

## Files

| Path | Contents | Rows / records |
| --- | --- | ---: |
| `design/contexts.jsonl` | Frozen history examples, labels, conditions, target types and history lengths | 645 |
| `design/prompts.json` | Frozen English system prompt, user template and five label texts | JSON specification |
| `design/historical_requests.jsonl.gz` | Complete historical request metadata and model messages; lossless gzip | 48,375 |
| `design/historical_response_template.csv` | Expected request IDs and condition metadata | 48,375 |
| `design/historical_scenarios_with_truth.csv` | Complete historical macro inputs and five synthetic-rule decisions | 75 |
| `synthetic/test_scenarios.csv` | Frozen Task 3 synthetic test set, including S000 | 49 |
| `synthetic/responses.csv` | Original attempts, response/parse status, selection flags and scoring fields | 31,625 |
| `historical/macro_quarterly_2000_2025.csv` | Supplied quarterly macro snapshot | 104 |
| `historical/responses.csv` | Completed historical DeepSeek responses | 48,375 |

The two response CSVs are different experiments and have different schemas. Preserve failed synthetic attempts; `selected_for_analysis` identifies the 31,605 selected answers. Historical responses already contain 48,375 unique successful request IDs.

## Variables and identifiers

| Field | Meaning |
| --- | --- |
| `inflation_gap` | Inflation minus target, percentage points |
| `unemployment_gap` | Unemployment minus reference rate, percentage points |
| `expectations_gap` | Expected inflation minus target, percentage points |
| `expected_inflation_gap` | Name used for the same expectations variable in the macro source CSV |
| `output_gap` | 100 × (real GDP / potential GDP − 1), percent |
| `rate_decision_bps`, `predicted_bps` | Decision or model prediction in basis points; 5 bp steps within [−100, 100] |
| `true_A_bps` … `true_E_bps` | Evaluation answers from the five synthetic rules |
| `context_id` | A label/history/condition combination |
| `request_id` | Context ID + `__` + test-scenario ID |
| `history_id`, `history_length` | Shared history identifier and nested prefix length |
| `conflict_direction` | Separate conflict arm, including the two Type C directions |

Model messages expose the description, four macro gaps and historical decisions. Researcher metadata and test truth remain outside the messages. S000 is a separate neutral control in the synthetic experiment; the main synthetic analysis uses 48 states.

## Reuse and provenance

The macro snapshot is numerically equal to the existing processed Task 1 panel in this checkout. It is retained as the exact Task 3 input file. Task 2 exports the same frozen Task 3 split and histories directly from these saved contexts and tests.

The compressed request file expands to the exact original 166,109,580 bytes. The runner reads it directly; Python can inspect it with `gzip.open(path, 'rt', encoding='utf-8')`. [verify_artifacts.py](../../scripts/task3/verify_artifacts.py) checks its decompressed SHA-256 against the [original-file manifest](../../docs/task3/file_manifest.json).
