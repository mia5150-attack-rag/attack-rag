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
| Tests | Passing | 145 passed, 1 existing expected failure for unfinished Qwen context formatting (2026-11-07). |
| Experimental service-field version | Built locally; not adopted | Seven scoped secondary indexes preserve baseline; four changed events / four new embeddings, 276,224 reused vectors. Counts/round-trip/smoke checks pass; actual Qwen token budget and retrieval impact not yet measured. |
| Retrieval-quality validation | Local E1–E8 comparisons complete; quality not accepted | Seven baselines: 48 questions / 192 scoped searches. Latest ten-arm run: 1,440 contexts, all 720 prior controls preserved. Parent-keyword regressions, source-diversity gains/losses and extra query cost recorded. Human relevance/time review, retention-quality comparison and shared Kaggle validation remain pending. |
| Qwen + evaluation integration | Pending | Existing Qwen timing test is separate; full RAG generation, evidence formatting and comparison runner are unfinished. |
| Answer parsing and resolution (D8) | Drafted; synthetic tests only | `parse_answer_items` (JSON or `ID \| name` lines) and `eval/resolve.py` committed 2026-11-08; D8 adopted Mon 9 Nov unless Xin or Michael objects. Not yet run on real model output or the real ATT&CK bundle, and not wired into the pipelines or `eval/run.py`. See [ANSWER_PARSING](ANSWER_PARSING.md). |
| Evaluation question freeze | Requires confirmation | Michael reported spot check complete and committed its workbook. Do not infer that all corrections/decisions and the final frozen build are complete. |

The ingestion implementation and this status record are published together. Team cleaner
and field-policy inputs were pulled through 26c63ff. Local generated data/indexes stay ignored;
publishing code does not imply retrieval quality or attribution accuracy.

## Development validation — 2026-11-07 (partial local results)

Runner: `scripts/validate_dev_retrieval.py`. Local CPU preflight, not a reported Kaggle
result. Private output: `runs/dev_validation_20261107_resumed/`; do not share raw evidence with
the blinded question author. The run reads cleaned events only for the seven development
captures and does not load gold labels. It checks total stored count, dev input hashes,
dev event-ID coverage and sampled formatted/split text against stored records. The planned
sweep is 48 development questions separately at k=5, 10, 20 and 50 with capture filters.

Initial check passed: Chroma contains 2,165,593 records, matching the completed checkpoint.
The four evidence transformation modules match the build fingerprints. The indexing
runner changed for migration; that difference is recorded, not hidden.

Integrity audit passed across all seven dev captures: 100,090 cleaned events represented
by 276,228 stored parts. All dev source hashes and event-ID sets reconcile. Thirteen sampled
events (31 parts), including the six previously inspected pilot reference events, match
regenerated formatted/split text and metadata and fit the token limit. This is a sampled
stored-text check, not a fresh raw-to-clean audit or a complete semantic field-policy review.
The initial run was interrupted during slow paged ID reads after six successful capture
audits; those records were preserved. A single scoped ID read completed the final capture.
The resumed run rechecked hashes/count/policy before reusing prior audits. No retrieval
settings or evidence text changed. Two questions completed all four top-k sizes, with correct
capture scope. The full-index sweep was then stopped because it was taking several minutes
for the first questions on the local 8-GiB Mac. Completed outputs were preserved; the
remaining sweep is deferred to the smaller seven-capture index on Kaggle, not marked passed.

### Completed small-pilot quality check

An old 388-part index was rejected because its formatter fingerprint differed. Rebuilt only
the 175-event development trial with current code: 388 parts, 5.82 seconds indexing time,
index ID `2a60da9de6238835`. All six frozen pilot questions completed all four retrieval sizes.
Private output: `runs/dev_validation_trial_final_20261107/`. No Qwen, GPU or API calls used.

Each cell below counts distinct hits among the **same six non-exhaustive reference events**:

| Pilot question | k=5 | k=10 | k=20 | k=50 |
| --- | ---: | ---: | ---: | ---: |
| Advisory a01 | 2 | 2 | 2 | 4 |
| Advisory a02 | 2 | 2 | 2 | 3 |
| Advisory a03 | 2 | 2 | 2 | 3 |
| Proactive p04 | 0 | 1 | 1 | 2 |
| Proactive p05 | 1 | 1 | 1 | 1 |
| Proactive p06 | 0 | 0 | 1 | 2 |

Search works, but this reference set is incompletely covered even at k=50. Bigger k alone
is not an established solution. These references are not query-specific relevance gold;
not all six are necessarily required for each question. A missing reference is not by itself
a wrong answer. The pilot has no incident questions, so it does not validate incident quality.
Inspection also confirms that finding a part from an event does not ensure its decisive
fields are present in that part. Human security review and broader references remain needed.

Quality checks start with six previously inspected pilot reference events. Their coverage
is non-exhaustive, applies to that pilot only and counts an event when at least one part
is returned. This is not full evidence preservation in the answer context, precision,
exhaustive recall, or Qwen attribution accuracy. The other six captures still need reviewed
relevance references before we can assess retrieval quality across all seven.

### Follow-up E1: sibling expansion (local, experimental)

Completed six-question replay at three matched maximum context budgets: 36 contexts. At the
2,048 proxy-token cap, four questions gained more complete reference-event context; three
gained evaluator field coverage. No question gained a distinct reference event at any cap.
Partial within-event improvement, not a solution to missing other events or an accuracy claim.
No chunking, embeddings, vector records or default retrieval changed. See
[RETRIEVAL_IMPROVEMENT_LOG](RETRIEVAL_IMPROVEMENT_LOG.md) for rationale, controls, regressions and next steps.
Detailed evidence stays private. Seven-capture Kaggle validation remains pending.

### Follow-up E2: related events (local, NOT adopted)

54 contexts compared dense/sibling/GUID-related methods at the same three caps. Compared with
E1 at 2,048 proxy tokens: 0 gain-only, 1 loss-only, 3 mixed and 2 unchanged cases. Related
events can crowd out important within-event context. Prior E1/control measurements reproduce;
the new method itself has regressions. Do not adopt it or claim all-query improvement. The
renamed improvement log records the conservative linking rule and paired regression protocol.
No re-indexing or default retrieval change; all-seven-capture Kaggle quality checks pending.

### Follow-up E3: broader dev diagnostics

Profiled all 100,090 dev events; completed two more full-capture diagnostic indexes and all
12 associated questions at four top-k sizes (48 additional searches). The source-selected
launch references in both new captures were absent from their questions' top-50 candidates.
Also observed host concentration and identifier/time-basis risks; see the improvement log.
These are non-exhaustive diagnostic references, not answer keys or accuracy scores. Isolated
local capture indexes do not replace the agreed Kaggle shared dev index. Default pipeline
unchanged. Four dev captures / 30 questions still need detailed review; Qwen not run.

### Follow-up E4: lexical/vector retrieval (local, NOT adopted)

Replayed the same 18 reviewed queries with dense, BM25 and equal-weight RRF arms: 54 candidate
lists / 162 budget-limited contexts. Primary top-50 hybrid vs dense: 4 gain-only, 1 loss-only,
13 unchanged on non-exhaustive command references. Context gains/losses vary by cap; a secondary
pilot check also records regressions at the larger cap. Earlier dense contexts reproduce.
No universal fix or accuracy claim; default/indexes unchanged. See the improvement log E4
and fixed protocol. Still 3/7 reviewed capture baselines, 18/48 questions; E4 is not new coverage.

### E5/E6: all-seven local checks and existing-method comparison complete

Seven / 48 baselines now complete all four top-k sizes (192 searches); source/event counts
reconcile at 100,090 events / 276,228 parts. Four newer indexes reused stored vectors and
regenerated dev-only provenance. The improvement log records initial failed attempts, a
broad provenance-read deviation and the corrected scope/performance guards.

Fixed dense/sibling/related/keyword/hybrid comparison: 720 contexts, with old E2/E4 rendered
controls preserved exactly. Sibling gains still concentrate in the pilot; hybrid has gains
and losses, and most new diagnostic misses remain. Two source-reference fields are omitted
before retrieval; timestamp review is also pending. No default adoption or accuracy claim.
Private final output: `runs/dev_all7_comparison_20261107_verified/`; protocol:
[E6_ALL_DEV_COMPARISON](E6_ALL_DEV_COMPARISON.md). Broader human relevance review and shared
Kaggle reproduction remain necessary. The subsequent parent-keyword and diversification
experiments below are isolated ablations, not adopted improvements.

E7/E8 completed on unchanged baseline: 1,440 contexts across seven / 48 queries. Parent hybrid
does not dominate the previous hybrid; host diversity broadens host values but yields no measured
reference gains. Source diversity at 2,048 yields five gain-only cases, 43 unchanged; at 4,096,
ten gains and two losses. Sparse references and substantial extra query cost preclude adoption.
See improvement log for all caps, matched keyword controls and runtime caveats. The separate
field variant's retrieval impact remains unmeasured. Xin reports the timestamp question has
been asked of Michael; response/decision pending. The obsolete draft was removed from active
docs. No timestamp normalization, precedence change or hard time filter has been adopted.

### Historical full-build files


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

Migration code is prepared and published: dev-only cleaning wrapper, explicit CUDA device, one-T4 /
clean-commit guards and per-session runtime records. Local checks: 145 passed, 1 existing
expected failure. GPU execution and private Dataset save/restore have not been performed.
Follow [KAGGLE_DEV_RUN](KAGGLE_DEV_RUN.md): account/secret access → CPU setup tests →
small dev-capture T4 timing → seven-capture build → private save/restore verification →
development retrieval validation. Do not use the older full-selection local smoke results
as development/test evaluation results. The notebook only invokes committed repo code.

### Current recommendation: migrate the baseline before further algorithm tuning

Pause the local algorithm grid, not development work. Further tuning on the same seven
captures risks overfitting sparse diagnostic references. Start the staged baseline migration
above while Michael reviews field retention/timestamps. This is a recommendation, not a team
configuration freeze, a quality-acceptance decision or authorization to use the held-out set.

The experimental comparison/copy/variant scripts are LOCAL diagnostics: they assume separate
single-capture indexes, private case/reference files and repository-relative cleaned inputs.
Do not assume they run unchanged against Kaggle's shared seven-capture index or enforce its
GPU/runtime guards. First migrate baseline ingestion, persistence and scoped validation;
adapt/version experimental runners for shared-index/private-reference paths afterward.

Then prioritize reviewed per-query evidence references, real Qwen-token accounting, a matched
retention-variant comparison after field review, and source-diversity reproduction including
cost/loss checks. Event-type diversification or reranking remain possible later hypotheses,
not prerequisites for migration; reranking cannot recover an event absent from its candidates.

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
