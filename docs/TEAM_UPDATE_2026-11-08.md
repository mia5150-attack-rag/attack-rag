# Team update — RAG pipeline, 8 November 2026

Evening update: see the D36 follow-up below for the newer timestamp-policy index;
the earlier baseline handoff is retained as a dated record.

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
## D36 follow-up for the team — 8 Nov, evening ET

Michel's timestamp policy is carried through a separate Kaggle dev index. All 100,090
events / 276,228 chunks retain identical text and vectors; only canonical timestamp
metadata changed. The original baseline is preserved. No document re-embedding or
held-out evaluation was performed.

The new private index (`xindmia/attack-rag-dev-d36-index-opaque-6185aa61/1`) was downloaded,
unpacked and verified against 2,174 hashes, then passed seven capture audits / 48 questions /
192 searches and a five-hit smoke query. Validation records are separately backed up.
Use [D36 restore/search instructions](KAGGLE_D36_RESTORE.md), not a rebuild or the old
bulk-download procedure. Michael needs access to this new private Dataset; no automatic
invitations were sent. Michel should use pooled docs only under D6.

Timestamp changes in the dev data were formatting normalisation and removal of unsupported
canonical times; all events are retained. This subset did not exercise a non-zero measured
host offset. Frozen question windows and original raw time fields remain a separate concern.

**Nov 9 follow-up:** the all-search audit completed all 192 comparisons; its private
backup was downloaded to Xin's Mac and all six file hashes verified. Migrated vs restored
results match in all 192 cases. Compared with the baseline, ranked IDs match in 186/192
and ordered text in 191/192. One k=50 search changes selected evidence (49/50 IDs retained);
this still needs private relevance review. Five searches return fewer than requested in
each store, with identical count patterns; the cause is not diagnosed. No empty searches.
This verifies restoration, not complete baseline equivalence or attribution accuracy.

All code is on GitHub; 203 tests passed locally and on Kaggle, plus one existing expected
failure. Notebook Version 7 (`D36 verified handoff and audit - d7f7508`) is saved successfully
with a current top handoff note. Use the restore guide, not Run All. The draft GPU session
is verified off, with zero active events, at approximately Nov 9 22:47 UTC. Exact total
allocation still needs reconciliation with Kaggle usage because the earlier stop time was
not observed. No Qwen evaluation or held-out test captures were run.

See [pipeline status](PIPELINE_STATUS.md) and [improvement log](RETRIEVAL_IMPROVEMENT_LOG.md).
