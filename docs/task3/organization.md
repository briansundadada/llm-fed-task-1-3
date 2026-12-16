# Repository alignment record

Updated **17 December 2026** to use the completed Task 3 experiment as the authoritative design.

## Current specification

- Task 2 exports the same 48 training states, 48 main-test states and separate S000 control as Task 3.
- Five types each have ten full histories, totaling 1,000 decision rows. Their 2/5/10/20 prefixes match all 645 frozen contexts.
- The old Task 2 provisional directory, seed-search algorithm and single-history scheme have been removed. The Task 2 Word, methods, meeting notes and data dictionary describe the current design.
- Prompt status is `frozen_completed_experiments`; obsolete pilot-pending notes are removed. Model-facing prompts, labels and messages are unchanged.
- Inflation, unemployment and expectations gaps use pp; output gap uses %. The historical report and distribution chart are corrected consistently.
- `task3.py` is the complete four-condition analysis entry point. `task3_teacher_aligned_analysis.py` supplies shared functions only.
- Model responses, scored CSVs and workbook results retain their completed values. The synthetic declaration's 128-token setting and the supplied historical runner's 512-token setting are documented separately.

## Preservation and packaging

The 32 supplied Task 3 files are recorded in [file_manifest.json](file_manifest.json). Each entry keeps the original source hash and current stored hash. Authorized content updates are identified explicitly; original code copies remain archival references.

The duplicate synthetic group-results file is consolidated. The 166,109,580-byte request JSONL is stored as a 3,665,966-byte lossless gzip. It retains the exact original uncompressed hash and all 48,375 original messages.

## Results and local outputs

`results/` holds the maintained formal artifacts. `outputs/` is generated only by local analysis reruns and is ignored by Git. The temporary outputs created during organization are removed after verification; users can reproduce them with the documented command. Local backups and working files are in ignored `.work/`.

## Verification

`scripts/verify_results.py` checks the exact Task 2/Task 3 split, all histories and prefixes, absence of test overlap, and rule-generated decisions. `scripts/task3/verify_artifacts.py` checks current hashes, request/response coverage, scored values and the correspondence of the five PNGs to the current report.

The updated Task 1/2 pipeline and complete offline historical workflow both passed. All 48,375 request records/messages and all model-facing prompt fields match their frozen sources. Both scored tables and the tradeoff diagnostics agree at `rtol=atol=1e-12`; all 17 workbook sheets agree at `rtol=atol=1e-9`. The 26 protected source/response/result files retain their pre-update SHA-256 hashes. No model calls were made.

Verified environment: Python 3.9.13, NumPy 2.0.2, pandas 2.3.3, Matplotlib 3.9.4, SciPy 1.13.1, openpyxl 3.1.5.
