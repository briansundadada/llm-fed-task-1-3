# Historical references

`preprocess_new.py.txt` is the supplied alternate preprocessing script, preserved as text. Its original paths expected raw CSVs beside the script and do not match this repository. The maintained entry point is `scripts/preprocess.py`, which also validates duplicate dates, parses numeric values explicitly, and retains the quarterly PCE price index.

`original_checksums.json` records SHA-256 values of the supplied scenario table and processed historical table before regeneration, using their locations immediately after directory organization. The scenario CSV is unchanged. The processed table has been regenerated from the unchanged raw inputs, with possible floating-point serialization differences.

The Task 1 source Word document is one directory above. The Task 2 Word note is maintained as the current Task 3-aligned specification. Consult `docs/methods.md` and generated reports for current values.
