# E6 protocol: existing methods across all seven dev captures

Declared before the all-seven replay. Local exploration, not reported Kaggle results.
No new ranking algorithm, Qwen calls, gold-label access or default adoption.

## Fixed scope and arms

Use the 48 frozen main dev questions (21 advisory, 21 proactive, six incident) and the
seven completed capture-local baselines. Replay saved dense top-50 rankings; no fresh
vector searches. The four newer local indexes reuse stored vectors with bounded float32
renormalization checks, but have new ANN graphs. Reproduce on Kaggle before reported results.

- Dense-only control: unchanged saved candidate order.
- E1 siblings: five seeds, then their other parts, then dense tail.
- E2 related-plus-siblings: same five seeds, eight one-hop same-capture/host owner/source
  GUID events, then siblings and dense tail. No PID/time fallback or target/parent GUID joins.
- Keyword-only diagnostic: existing chunk-text BM25, k1=1.2, b=.75, fixed analyzer.
- E4 hybrid: equal-weight RRF, constant 60, dense 50 + keyword 50, final 50.

Same original whole-chunk packer, skip non-fitting chunks without truncation, maximum
1,024/2,048/4,096 pinned MiniLM proxy tokens including rendered evidence headers. This is
not Qwen's tokenizer, a Qwen hard limit, or equal actual token consumption across methods.
Field-aware/parent-event keywords and host/source diversification are NOT implemented here.

## Evaluation and regression checks

Private catalogs reuse the three older diagnostic sets and add seven source-inspected
events across four newer captures. In total: 27 events, 39 source-field references;
formatting omissions remain explicit, not silently removed. Human security/applicability
review is pending. Select all query contexts within a capture BEFORE loading its evaluator
catalog. Nothing from a catalog influences retrieval, links, lexical terms or ordering.

Primary paired context diagnostics compare gained/lost reference-event identities,
complete-event identities and COMPLETE ORIGINAL FIELD spans for every query/cap. Report
gain-only, loss-only, mixed and unchanged cases separately. Partial fields are also saved.
This field-span metric is intentionally stricter/different from the pilot's old substring
probes; do not compare their numerical scores as though the endpoints were identical.

Compare candidate metrics on equal top-50 lists only for dense/keyword/hybrid. Expansion
arms may inspect more linked parts, so their unbounded candidate coverage is diagnostic,
not a fair top-50 win. Matched maximum context caps are the primary shared comparison.
Recheck old rendered contexts/IDs/token counts on the three overlapping captures to detect
implementation regressions independently of new field-coverage endpoints.

Record build overhead (lexical/process links), per-query incremental selector times and
packing times separately. Cached replays exclude vector search, data/model loading and
Qwen; do not call them end-to-end latency or use CPU times to predict Kaggle GPU performance.

References are non-exhaustive, capture-wide and not automatically needed by every question.
Results are not exhaustive recall, precision, attribution accuracy, independent validation
or a universal method ranking. Unresolved timestamps prohibit assuming a strict time filter
would be valid. Repeated dev exploration risks overfitting; team acceptance thresholds and
capture-level validation reservation/rotation are still pending. No method is adopted here.

## Reproduce

`scripts/compare_dev_retrieval.py --cases <private-cases.json> --output-dir <new-run-folder>`

Set `PYTHONPATH=src` and use the project environment. Cases are a JSON array of seven objects
with `capture_id`, `index_dir`, `rankings`, and `catalog` paths. Catalogs contain `capture_id`,
`source_sha256`, and `references` (each with `event_key`, exact `source`, and `fields`).
Catalogs/contexts stay in ignored `runs/`; do not send raw evidence to Michel (D6).
Each completed case is checkpointed in the replay summary; a failed partial run is not passed.
