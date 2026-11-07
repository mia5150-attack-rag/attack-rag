# Pipeline progress and next steps

Snapshot: 2026-11-07. This is the current-status summary; detailed measurements go in
[pipeline NOTES](../notebooks/rag_pipeline/NOTES.md), rules in [CHUNKING_POLICY](CHUNKING_POLICY.md),
and team approvals in [DECISIONS](DECISIONS.md). Update this file when a milestone changes.
No production-readiness or attribution-accuracy claim is implied by a completed engineering step.

## Progress

| Stage | Status | Evidence / remaining work |
| --- | --- | --- |
| Source selection and archives | Committed by team | 66 captures, 77 verified source archives. |
| Cleaning | Implemented by Michael; regenerated locally by Xin | 798,782 retained envelopes; all capture counts reconcile with the committed report. |
| Cleaned-event adapter / formatting | Implemented locally | Uses canonical metadata and validated event keys; all 798,782 events pass expanded formatting checks. |
| Field policy | Implemented locally | Expanded evidence fields from Michael's recommendations; unobserved fields fail for review, observed non-evidence fields omitted. Exclusions still need semantic review where relevant. |
| Token splitting and embedding guard | Implemented/tested | Reconstructs selected formatted text exactly; each part fits 256 tokens, including repeated context/special tokens. |
| Integration fixture index | Complete locally | 10 events → 16 parts; persistent Chroma reopened and capture-filtered search exercised. |
| Cleaned trial index | Complete locally | 175 events → 388 parts, 384-dimensional MiniLM vectors; 5 capture-filtered search results returned. |
| Full-selection vector index | Complete locally | 798,782 events → 2,165,593 committed parts across all 66 captures; 16,919 batches; 384-dimensional MiniLM vectors; checkpoint status complete. |
| Tests | Passing | 96 passed, 1 existing expected failure for unfinished Qwen context formatting (2026-11-07). |
| Retrieval-quality validation | In progress locally | Development-only integrity audit and 48-question sweep started; results and limitations will be recorded below. Original P1/I3 searches missed clear dump evidence. Technical search success is not a relevance pass. |
| Qwen + evaluation integration | Pending | Existing Qwen timing test is separate; full RAG generation, evidence formatting and comparison runner are unfinished. |
| Evaluation question freeze | Requires confirmation | Michael reported spot check complete and committed its workbook. Do not infer that all corrections/decisions and the final frozen build are complete. |

The ingestion implementation and this status record are published together. Team cleaner
and field-policy inputs were pulled through 26c63ff. Local generated data/indexes stay ignored;
publishing code does not imply retrieval quality or attribution accuracy.

## Development validation — 2026-11-07 (in progress)

Runner: `scripts/validate_dev_retrieval.py`. Local CPU preflight, not a reported Kaggle
result. Private output: `runs/dev_validation_20261107/`; do not share raw evidence with
the blinded question author. The run reads cleaned events only for the seven development
captures and does not load gold labels. It checks total stored count, dev input hashes,
dev event-ID coverage and sampled formatted/split text against stored records, then runs
the 48 development questions separately at k=5, 10, 20 and 50 with capture filters.

Initial check passed: Chroma contains 2,165,593 records, matching the completed checkpoint.
The four evidence transformation modules match the build fingerprints. The indexing
runner changed for migration; that difference is recorded, not hidden.

Quality checks start with six previously inspected pilot reference events. Their coverage
is non-exhaustive, applies to that pilot only and counts an event when at least one part
is returned. This is not full evidence preservation in the answer context, precision,
exhaustive recall, or Qwen attribution accuracy. The other six captures still need reviewed
relevance references before we can assess retrieval quality across all seven.

### Full-build artifacts

Current generated run directory:
`data/processed/cleaned_index/ddbca0056d8933f4/`.

- manifest.json: input hashes, code fingerprints, model snapshot, package versions and settings.
- checkpoint.json: committed part count and building/failed/complete status.
- provenance_*.json: per-part source mappings and token counts for committed batches.
- chroma/: local persistent database.
- retrieval_smoke.json: written after successful completion and reopening.

Completion requires status complete, reconciled generated/stored counts and the final scoped
search. The completed run reports 798,782 events, 2,165,593 parts, 432,363 split events,
16,919 batches, 256 maximum tokens and 27,800.48 seconds of recorded indexing time.
Failures preserve committed batches; rerun the same command/identity to resume. Only one writer
should run at a time. The builder stops before further batch writes if free disk falls below
3 GiB. Run logs are local/transient and are not committed.

## Next steps, in order

### Adopted Kaggle path — update 2026-11-07

The historical local index remains complete, but it is not the reference index for reported
results. D19/D20 now require a staged Kaggle rebuild: seven development captures first,
59 test captures only after the configuration freeze. Local-index upload is a marked fallback.

Migration code is prepared locally: dev-only cleaning wrapper, explicit CUDA device, one-T4 /
clean-commit guards and per-session runtime records. Local checks: 93 passed, 1 existing
expected failure. GPU execution and private Dataset save/restore have not been performed.
Follow [KAGGLE_DEV_RUN](KAGGLE_DEV_RUN.md): account/secret access → CPU setup tests →
small dev-capture T4 timing → seven-capture build → private save/restore verification →
development retrieval validation. Do not use the older full-selection local smoke results
as development/test evaluation results. The notebook only invokes committed repo code.

The older list below records the local-build validation plan; the staged Kaggle procedure
above is now the reference execution path.

1. Check full-build completion or investigate any failure; record final counts, time and disk use.
2. Audit source tracing, token bounds, reopened index counts and capture filters on the full index.
3. Evaluate evidence coverage on agreed development questions, separately from implementation
   tests. Inspect missing sibling parts/events, exact IDs and background text before selecting changes.
4. Agree and version any retrieval improvement (for example identifier normalization, lexical/dense
   fusion or related-event expansion); do not tune on a frozen test split.
5. Finish Qwen prompt/context formatting and generation/evaluation integration, then run matched-budget
   keyword/no-retrieval/RAG comparisons in the agreed reference environment.

Confirm unresolved methodological choices with the team before reporting main results. Expanding
engineering support for multiple files does not by itself adopt D28 or settle the evaluation unit.
