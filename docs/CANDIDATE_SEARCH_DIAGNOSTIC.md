# Scoped candidate search diagnostic

Diagnostic only, development index only, no Qwen generation or gold labels.
Run scripts/diagnose_scoped_candidates.py on a disposable restored copy of
the accepted seven-capture index and the saved version-8 validation folder.
It changes search settings and creates a new test collection on that copy;
never use an attached input path or overwrite the accepted Dataset.

Match original package pins and model revision, record CPU versus GPU.
Compare five short candidate pools: raw-array sizes, filter forms, k values,
search effort, exact scoped cosine top50, and a fresh same-vector graph.
Save outputs privately and download/hash-verify them. Missing query count
or integrity mismatches fail closed. No model answers or final defaults change.

Mac observations suggest a search-state/behavior issue, not proven corruption
or a confirmed software bug. Kaggle reproduction is required before any
experimental full index rebuild or attribution rerun. Keep original results.

## Kaggle launch record (29 November 2026)

- Diagnostic code pinned to `6aa4742d6864974ed0f4c88f933d641cb94b5eb2`.
- Existing suite: 326 passed, one skipped.
- Private notebook: `xindmia/attack-rag-dev-v0002-dedup`.
- Version 9 was cancelled before execution because Kaggle labelled it GPU-backed
  despite the per-run no-accelerator selection. Notebook accelerator was then
  explicitly changed to None; version 10 was submitted CPU-only.
- No Qwen calls, held-out data, accepted-index replacement or default changes.
- Results remain pending until the diagnostic and private backup verification
  finish; submission alone is not a successful diagnostic.

## Confirmed Kaggle diagnostic and next experiment

Version 10 (script version `375804985`) completed successfully in 380.3 seconds,
CPU-only. Private backup `xindmia/attack-rag-dev-diag-a4115168/1` was downloaded
and all 15 files independently hash-verified.

For all five affected questions, the original graph returned 36 rather than
50 candidates, even at ef_search 10,000. The capture contains 388 stored parts.
A fresh single-capture graph using those same vectors returned 50 candidates
and matched all 50 exact cosine neighbours for each question. This confirms
the search shortfall on Kaggle, not its underlying cause. Graph composition
also changed, so a full seven-capture rebuild must still be tested.

`scripts/rebuild_dev_search_graph.py` implements that separate experiment:

- Preserve all 276,228 parts and their IDs, documents, metadata and stored
  float32 vectors; verify a canonical content fingerprint per capture.
- Build a fresh seven-capture cosine graph (ef_search 100), ordered by capture
  then chunk ID, without re-embedding or changing cleaning/chunking rules.
- Check all 48 development questions at k=5/10/20/50, capture scoping, candidate
  counts and overlap with exact scoped cosine search.
- Record old candidates retained/removed and new candidates. These are search
  changes, not automatically evidence gains/losses or answer-quality changes.
- Save the separate experimental index and report privately; no Qwen, no
  held-out data and no automatic promotion to the accepted index.

The copied manifest/checkpoint describe the original vector-build provenance,
not the new graph build. `EXPERIMENTAL_REBUILD.json` explicitly marks that
distinction. Consult the new validation report before using this artifact.

Version 11 was submitted with no accelerator, pinned to
`4a58ad1e815d476ac873ad783d44f68982ca3601`. The existing test suite passed
(326 passed, one skipped). Rebuild and validation results are pending.
