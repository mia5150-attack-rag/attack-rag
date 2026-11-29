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

### Rebuild stopped at integrity gate; copy audit pending

Version 11 (`375811029`) failed after 385.8 seconds at the first capture's
combined payload fingerprint assertion, before the 48-query comparison.
The experimental index is not approved. No accepted artifact changed.

A local 32-part round-trip check found exact ID/text/metadata agreement but
non-identical float32 vector values (maximum absolute delta
`7.450580596923828e-09`). This is a local observation, not yet an explanation
of the Kaggle failure or evidence that all copied vectors are safe.

`scripts/audit_dev_vector_copy.py` measures 32 parts per development capture,
separating ID/text/metadata checks from vector byte equality, absolute deltas,
norm deltas and cosine deviation. It neither relaxes the existing rebuild
gate nor approves an index. Version 12 was submitted CPU-only at commit
`c3459b156693b56f80d84e2021617732cb76d391`; measurements and a verified
private report backup are pending. No Qwen or test captures are involved.

### Measured copy audit and bounded rebuild retry

Version 12 (`375817139`) succeeded in 377 seconds. Backup
`xindmia/attack-rag-dev-diag-ddd9e063/1` was downloaded and 15 files verified.
All 224 sampled parts matched IDs/text/metadata exactly. Two captures' sampled
vectors matched exactly; five had component differences at most 1.4901161e-8,
norm differences at most 4.8629694e-8 and cosine deviation at most 8.8817852e-16.
This supports a numerical copy explanation, not proof about every stored part.

The authorized retry checks every part, with exact IDs/text/metadata and
finite nonzero vectors. Explicit absolute limits are component delta <=1e-7,
norm delta <=1e-7, cosine deviation <=1e-12. These bound small observed numeric
differences; they are not an assertion of byte identity. Both payload hashes
and per-capture measured maxima remain in the report. Anything outside the
bounds still stops the run. Seven new tests cover exact/bounded copies and
rejection of changed IDs, text, metadata, large vector differences and NaNs.
Suite: 333 passed, one skipped. No accepted-index promotion or Qwen run.

### Bounded-read retry

Version 13 (`375928813`, commit `f735cf8`) stopped after 495 seconds. Five
captures passed full copy checks (25,714; 10,332; 15,180; 2,847; 388 parts).
Reading the sixth capture through an unbounded Chroma `get` raised
`InternalError: too many SQL variables`. The 48-query comparison did not start.
No successful full rebuild backup was produced; accepted artifacts are intact.

The next retry pages all source reads, destination verification reads and exact
search vector reads at 1,000 records per request. Inputs remain quiescent while
paging; duplicate IDs, incomplete arrays and out-of-scope metadata fail closed.
Whole-capture sorted insertion, full content checks, numeric limits and the
final global part-count equality remain unchanged. Pagination tests cover
empty, partial, exact-page and multi-page reads and duplicate rejection.
