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
