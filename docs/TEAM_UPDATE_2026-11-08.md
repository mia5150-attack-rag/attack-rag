# Team update — RAG pipeline, 8 November 2026

Hi Michael and Michel,

The baseline RAG retrieval pipeline is now built and tested on Kaggle for our **seven
development captures**. It takes Michael's cleaned event envelopes, applies the reviewed
field policy, splits text into token-safe chunks, embeds with MiniLM, and retrieves
capture-scoped evidence from persistent Chroma. Qwen generation is the next integration
milestone; it was not part of this migration.

## What is complete

- **100,090 events → 276,228 chunks**, using named code commit `2e01dc1`, the pinned
  MiniLM snapshot and the unchanged baseline chunking/retrieval policy.
- Kaggle setup tests: **145 passed**, plus one existing expected failure for unfinished
  Qwen context formatting.
- A private index backup was downloaded into a **fresh Kaggle host**, with no old build
  files present. All **2,169 index-file checksums matched**. Chroma reopened without
  rebuilding and returned five scoped results for a development query.
- Seven-capture integrity/search validation completed: **48 questions × four top-k
  settings = 192 searches**. This verifies scope, storage and operation—not that all
  retrieved evidence is relevant or that Qwen attributes attacks correctly.
- Local E1–E8 experiments explored sibling/related-event expansion, keyword/vector
  fusion, parent-event keyword representation and host/source diversification. Results
  include gains and regressions; **none was promoted to the default**. The separate
  field-retention index also remains experimental, not quality-proven.

## Saved artifacts and access

- [Index Dataset — use version 1](https://www.kaggle.com/datasets/xindmia/attack-rag-dev-baseline-55b62da3/versions/1).
  SDK handle: `xindmia/attack-rag-dev-baseline-55b62da3/1`.
- [Validation records — version 1](https://www.kaggle.com/datasets/xindmia/attack-rag-dev-validation-2e3d1994/versions/1).
  This is a separate private Dataset; confirm access separately if needed.

I have shared the index with Michael and Michel. **D6 still applies:** the index contains
log evidence, so Michel should use the pooled progress/methodology documents only—not
open index contents, retrieved evidence or prompt-tuning outputs. We should confirm whether
Michel needs Dataset access at all. Michael can use the index for the Qwen integration.

Please pin **index version 1**: latest/version 2 returned a download error. Version 1 and
the separate validation backup were successfully restored. GPU sessions are stopped.

New team commits also add timestamp-cleaning changes (D36 proposal) and answer
parsing/resolution with synthetic tests. These are useful next-step inputs, but were
**not included in the saved index's `2e01dc1` build**. The newer parser is not yet wired
into end-to-end generation/evaluation. Keep the validated baseline while we review
cleaner/index compatibility; no new index was built for these changes.

## Next steps

1. Michael confirms recipient-side restore/search, then connects retrieved evidence to
   Qwen with actual Qwen-token budgeting, prompt formatting and answer parsing.
2. Xin and Michael review evidence relevance, missing-field retention and timestamp
   authority, then agree any controlled development comparisons. Local retrieval experiments
   still need shared-index Kaggle/Qwen validation before adoption.
3. Confirm the configuration/query freeze before held-out evaluation. The **59 test
   captures were not used for migration or retrieval/prompt tuning**. No attribution-accuracy
   improvement is claimed yet.

Supporting documents: [Pipeline status](PIPELINE_STATUS.md) and
[Retrieval improvement log](RETRIEVAL_IMPROVEMENT_LOG.md). The detailed restore procedure
for Michael and his coding agent is in the [restore-only quickstart](KAGGLE_RESTORE_QUICKSTART.md):
exact pins, Secrets, checksum verification and one scoped search, without rebuilding.
The historical build/full-validation procedure remains in [Kaggle runbook](KAGGLE_DEV_RUN.md).
