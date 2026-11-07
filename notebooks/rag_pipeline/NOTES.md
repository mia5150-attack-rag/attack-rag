# RAG pipeline: pilot exercise notes

## Pilot chunking exercise — 2026-10-11

Purpose: check whether our trial log formatting can preserve useful evidence and fit the chosen
embedding model. This is a development/feasibility exercise, not a retrieval-quality experiment
or evidence that RAG improves attribution. Final team decisions under D9 remain open.

### Input and original formatting (trial-event-v1)

Used the pinned, checksummed trial capture described in [trial NOTES](../trial/NOTES.md):
184 events, 148 Sysmon and 36 Security-channel events, 88 distinct fields. The parser preserves
raw fields and original file order. The first formatter produced one chunk per event.
Formatted text totals 125,520 characters versus 292,621 in reserialized raw JSON (57.1% fewer);
this is not a token reduction measurement. Raw files remain intact.

### Token audit and splitting (trial-event-v2)

The CPU-loaded `sentence-transformers/all-MiniLM-L6-v2` has configured max_seq_length 256.
Counts include special tokens and disable truncation. The original 184 chunks measured
108–862 tokens (median 196.5); 74 exceeded the limit.

We preserved the 110 fitting events unchanged and split the other 74 into token-bounded parts.
Parts repeat event/source/process context, retain source-line and part references, prefer field
boundaries, and split long fields when necessary. Continuations identify the relevant field.
Source character spans and repeated prefixes are recorded separately from index metadata.

| Verification | Result |
| --- | --- |
| Source events represented | 184 |
| Final chunks | 418 |
| Split / unchanged events | 74 / 110 |
| Final token lengths | 73–256; median 210.5 |
| Oversized final chunks | 0 |
| Exact formatted-text reconstruction | Verified for every original event |
| Automated tests | 53 passed; 1 existing expected failure |

The first run with only process IDs in repeated context produced 356 chunks. Inspection of
LSASS-access fragments motivated adding process image names to the repeated context so parts
identify lsass.exe directly. The final output is 418 chunks. Neither setting was assessed
against retrieval results or model predictions.

### Reproduce

From the repository root:

```sh
PYTHONPATH=src .venv/bin/python scripts/download_trial_capture.py
PYTHONPATH=src .venv/bin/python scripts/preview_trial_chunks.py
PYTHONPATH=src .venv/bin/python scripts/audit_chunk_tokens.py
PYTHONPATH=src .venv/bin/python scripts/split_trial_chunks.py
PYTHONPATH=src .venv/bin/python scripts/audit_chunk_tokens.py --chunks data/processed/trial/embedding_chunks.jsonl --report data/processed/trial/embedding_parts_token_audit.json
PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider
```

Outputs under ignored `data/processed/trial/`: event_chunks.jsonl (v1), embedding_chunks.jsonl
(v2), chunk_split_provenance.json, embedding_token_audit.json and embedding_parts_token_audit.json.
Model revision is not pinned yet; repeat the checks when model/settings or text change.

### Remaining limitations and next step

Retrieval may return only some parts of an event or only some events of a sequence. Repeated
context can affect ranking, and the 418 chunks are not 418 independent evaluation examples.
Preservation checks cover formatted evidence, not fields omitted during formatting. Unknown
formats and excessive repeated context raise errors for review. These checks have created no
vectors or Chroma index, and no Qwen attribution result.

Next: add a length guard at the embedding boundary, generate vectors, then test capture-filtered
Chroma retrieval and inspect its evidence coverage. See the [policy](../../docs/CHUNKING_POLICY.md)
and [chunking examples](CHUNKING_EXAMPLES.md) for the exact rules and a real split event.

## Local embedding and Chroma retrieval pilot — 2026-10-11

Implemented the existing embedding factory, persistent Chroma store and retrieval function,
plus `scripts/trial_retrieval.py`. Uses cached pretrained MiniLM on CPU, explicit vectors
(no Chroma default embedding model), normalized embeddings and cosine distance.
The embedding boundary checks every chunk/query length before encoding the batch; oversized
input raises an error rather than being silently truncated. No training or Qwen call occurs.

Verified: 418 chunks indexed as 384-dimensional vectors. The store was reopened before queries;
rerunning the pilot left 418 records, using stable IDs and upsert. Tests exercise replay,
persistence, capture filtering, cosine score semantics, invalid-vector/leakage rejection,
query orchestration and pre-encoding length validation. Tests: 56 passed, 1 existing expected
failure for the unimplemented Qwen context formatter. Some Chroma tests require optional extras.

### Retrieval findings (top-k = 5)

| Trial question | Returned source rows, ranked | Inspection |
| --- | --- | --- |
| P1: What techniques occurred on WORKSTATION5? | 11, 22, 27, 8, 16 | All Security 4690 handle-duplication events; no clear LSASS dump sequence in these chunks. |
| I3: Starting from process ID 4824, identify the techniques supported by the surrounding host evidence and determine what should be contained, collected, or checked as part of the response. | 11, 10, 15, 12, 22 | Security 4690/4658 events; no lsass/comsvcs text in the returned chunks, despite the process anchor. |

These are unchanged, existing reviewed trial queries, not questions rewritten using the gold
technique. I3's process anchor has the trial's existing selection-bias caveat. Scores are cosine
similarities (1 minus Chroma distance), not threat probabilities or confidence in ATT&CK labels.
Similarity search does not guarantee exact matching of process IDs, especially hexadecimal
versus decimal representations. The cause of this ranking has not been isolated.

Follow-up inspection: all P1 results match the requested host. Four I3 results involve
hexadecimal process ID 0x12d8 (= 4824); the fifth involves 0x17d4 (= 6100). I3 therefore has
some process relevance, but its returned text lacks LSASS, comsvcs and dump-file evidence.
These chunks can support descriptions of handle activity, not a confident memory-dumping
conclusion or specific response actions. Actual Qwen behavior remains untested.

The machinery works, but these two inspections do not establish useful evidence selection.
They also do not constitute event-level retrieval recall or model attribution accuracy: no
exhaustive event-level gold set was used, and no Qwen predictions were generated. Preserve
these poor results as development findings; do not call the final research pipeline complete.

### Reproduce and saved outputs

```sh
HF_HUB_OFFLINE=1 PYTHONPATH=src .venv/bin/python scripts/trial_retrieval.py
HF_HUB_OFFLINE=1 PYTHONPATH=src .venv/bin/python scripts/trial_retrieval.py --query-id I3
```

Run from the repository root after creating `embedding_chunks.jsonl` and caching MiniLM.
Chroma files: ignored `data/processed/trial/chroma/`.
Results: ignored `data/processed/trial/retrieval_P1.json` and `retrieval_I3.json`.
Results record query text, model, dimensionality, collection and returned text/IDs/metadata/scores.
Collections are isolated by a hash of input chunks and available model settings; source/policy
changes create a new collection rather than leaving stale part IDs in the same collection.
Model revision remains unresolved (`null`); pin model/tokenizer and reference versions before
reported experiments. Local CPU results are development checks, not Kaggle paper results.

Next: inspect retrieval ranking and evidence coverage on development examples. Possible options
to discuss are event-text formatting, exact identifier filtering, hybrid retrieval and expansion
to sibling parts/events. None is implemented or selected from these results yet. Define the
retrieval protocol before wiring Qwen and running fair attribution comparisons.

## Cleaned-envelope ingestion — 2026-11-01

Pulled Michael's cleaner, fixtures and expanded field recommendations (through 26c63ff).
Rebuilt 66 cleaned files locally: 798,782 events; counts reconcile and match the committed
report. All events validate and format under the expanded policy. The raw trial path remains
backward compatible; the new path consumes cleaned-event-v1 and uses opaque event-key IDs.

Added `scripts/index_cleaned_otrf.py`: explicit fixture/capture/all selection, pinned cached
MiniLM revision, CPU batched embeddings, isolated persistent Chroma collection, provenance
sidecars, resumable checkpoints and a 3-GiB low-disk guard. Outputs are ignored generated data.
Original source names stay in provenance only, not searchable text or index metadata.

Fixture: 10 events → 16 parts across three captures. Cleaned trial: 175 events → 388 parts
(68 events split). Both indexes reopened; capture-scoped search works. No claim of improved
ranking or attribution. Token guard/exact reconstruction checks remain in place. Repeated
split context is now capped at 128 tokens for this path; all original evidence text remains.
The older trial-event-v2 runner retains its previous behavior for reproducibility.

Full index build uses `--all`; completion is recorded only when checkpoint.status is complete.
Study-wide embedding time, disk use and final chunk count require that build to finish.

## Kaggle migration preparation — 2026-11-07

Pulled adopted D19/D20 staged rebuild instructions through a7236c0. Added a dev-only preparation
wrapper and --dev, --device cpu/cuda:0, --platform local/kaggle, --revision, --offline and --plan
options to the index runner. Kaggle mode requires a clean named commit and one visible T4;
it blocks test-capture input unless the explicit post-freeze override is supplied. No silent
CPU fallback. Sessions record device/GPU, commit, checkpoint ID, time and outcome independently
of the stable index manifest. Notebook-wide GPU allocation time still needs the shared sheet.

Local checks: 93 tests passed, 1 existing expected failure; selection plans list exactly seven
dev IDs and do not load a model/read events. A local CPU integration-fixture smoke completed
10 records → 16 parts with a reopened index and session record. This is a structural test,
not test-capture retrieval tuning or a Kaggle result. No Kaggle account/token was accessed;
CUDA execution and private Dataset round-trip remain pending. See KAGGLE_DEV_RUN.md.
The dev-only preparation command also ran locally: 7 captures / 100,090 events, reconciled.
The query-only runner reopened the saved integration-fixture index and returned 5 results
scoped to the development trial ID, without source re-ingestion. Both checks were CPU/local,
not reported Kaggle results. No held-out capture's raw event file was opened by preparation.

## Development validation started — 2026-11-07

The full local index is already complete; validation is the remaining step, not indexing.
Added `scripts/validate_dev_retrieval.py` and three metric unit tests. Latest suite:
96 passed, 1 existing expected failure for unfinished Qwen context formatting.

Command (local CPU, cached MiniLM, no Qwen/API/GPU use):

```bash
PYTHONPATH=src .venv/bin/python scripts/validate_dev_retrieval.py \
  --index-dir data/processed/cleaned_index/ddbca0056d8933f4 \
  --output-dir runs/dev_validation_20261107
```

Use a new output directory for each rerun. The runner saves progress/failure status and
retrieved evidence privately under ignored `runs/`; do not publish raw evidence or send
it to Michel (D6). The local index includes all 66 captures historically, but this run
opens only dev cleaned-event files and scopes every search to its dev capture. It never
loads gold labels. A scoped search of the historical full index is preliminary, not a
replacement for the agreed Kaggle dev-only rebuild.

Checks: completed checkpoint/stored total; dependency and policy fingerprints; dev input
hashes and complete dev event-ID coverage; sampled stored text/metadata against regenerated
token-safe parts; then 48 main development questions at k=5/10/20/50. Six previously inspected
pilot source rows (17, 107, 83, 76, 75, 74; member 0) are a non-exhaustive reference set for
that capture only, not exhaustive relevance gold. At least one returned sibling part counts
as an event hit; that does not establish that all decisive fields reached the answer context.
Queries that exceed the embedder token limit fail explicitly rather than silently truncating.
Question text, ordering and retrieval settings are not modified in this baseline run.

Initial checks passed: 2,165,593 stored parts match checkpoint; four evidence transformation
modules match build fingerprints. The index runner fingerprint differs because of the recorded
migration changes. See PIPELINE_STATUS for the latest completed checks and remaining review.

### Outcome and scope change — 2026-11-07

Latest suite is now **100 passed, 1 existing expected failure** (scope/resumption/hash tests
added). All seven development capture source hashes and event-ID sets match: 100,090 events /
276,228 stored parts. Thirteen sampled events / 31 parts match regenerated formatting,
metadata and token bounds. Total full-index count matches 2,165,593. This does not replace
a semantic cleaning/field-policy review or prove every stored part was individually checked.

The first run was stopped during slow paged ID reads after six audits. The resumed run,
`runs/dev_validation_20261107_resumed/`, rechecked identities/input hashes and used one scoped
ID read to finish the seventh audit. Two frozen questions completed all k=5/10/20/50 searches
with correct capture scope. The remaining full sweep was stopped/deferred to Kaggle after
several minutes for the first questions on the 8-GiB Mac. Both interrupted runs retain their
completed records and explicit interruption status. No index build was interrupted or deleted.

An attempted old trial-index check correctly failed its formatter-fingerprint guard. It was
not bypassed: rebuilt the 175-event trial under current code, index `2a60da9de6238835`,
388 parts / 68 split events / 5.82 seconds indexing. Then ran the six frozen pilot questions
at all four top-k sizes. Final private run: `runs/dev_validation_trial_final_20261107/`.
All 24 scoped searches completed; a repeated small-pilot run confirmed the same coverage.
See PIPELINE_STATUS for the pooled six-reference coverage table. This is not exhaustive
recall, precision, question-answer correctness, or Qwen attribution accuracy. No incident
questions occur in this pilot, and the same six references are not necessarily all needed
for every question. A part-level hit also does not guarantee that decisive fields were found.

Conclusion: engineering integrity checks passed locally, but retrieval-quality acceptance
remains open. Bigger k does not by itself cover the reference set. No chunking/retrieval
policy tuning was performed from these results. Next: Xin/Michael review missing/partial
evidence privately, establish per-question relevance references across the seven dev captures,
and repeat the complete sweep on the Kaggle dev-only index. All reported results stay on
Kaggle; no held-out raw events/gold labels were read for this validation and no Qwen/API/GPU
calls were made locally. Kaggle invitation/access and actual T4/Dataset checks remain pending.

## E1: sibling-context expansion — 2026-11-07

User authorized a follow-up experiment, not a replacement of chunking rules. Added isolated
`retrieval/context_expansion.py`, replay runner and eight tests (108 passed, 1 existing xfail).
Reused the six pilot top-50 rankings; checked their first five match the earlier top-5 results.
Compared dense budget-fill vs five-seed/sibling/tail packing at fixed maximum 1,024/2,048/4,096
MiniLM-tokenizer proxy tokens, including evidence headers. These are not Qwen token counts.
Both arms preserve whole chunks, deduplicate, enforce capture scope and skip non-fitting chunks.
References/probes are evaluator-only and loaded after selecting contexts, never for ranking.

36 contexts completed. At cap 2,048, more complete reference-event context in 4/6 questions,
more field-probe coverage in 3/6, but no additional distinct reference events. Across all caps,
no distinct-reference-event improvement. This separates partial-event recovery from finding
missing events; see RETRIEVAL_IMPROVEMENT_LOG for the pooled table, limitations and alternatives.
No Qwen/generation, re-embedding, vector-index change or default-policy adoption. Private run:
`runs/sibling_context_20261107/`. No held-out events/gold used; no GPU/API time consumed.
Repeat: `runs/sibling_context_20261107_repeat/`; all 36 outcomes match. Script verifies
rankings originate from a completed run of the same index/model and checks indexed-policy
fingerprints. Experimental selection remains separate from the default retrieval function.

## E2: related events and regression review — 2026-11-07

Renamed the running record to `docs/RETRIEVAL_IMPROVEMENT_LOG.md`, retaining E1 and adding
engineering history/rationales, regression checks, adoption status and genericity limits.
Added a conservative same-capture/host/owner-or-source ProcessGuid lookup. No PID/time or
target/parent-GUID joins, no labels/known attack fields in candidate selection. Up to eight
other events, one-hop from five seeds; related context before seed siblings, then dense tail.
That priority is part of the tested policy, not a claim that all added context is relevant.

Private run: `runs/related_context_20261107/`. 54 contexts at three matched maximum proxy-token
caps, same saved rankings and evaluator references. All original E1/control metrics reproduce.
At 2,048, E2 vs E1 has 0 clean gain cases, 1 pure loss, 3 mixed and 2 unchanged. The paired report
records gained AND lost identities, complete events, probes and displaced chunks, so aggregate
gains cannot hide swaps or regressions. At 4,096, 3 gain-only / 3 unchanged; not evidence of
a universal winning cap. No new default adopted, no embeddings/index changes, no test data.
Tests: 116 passed, 1 existing Qwen expected failure. Next: wider reviewed dev references and
budget/selection experiments before adoption; all 48 main dev queries on Kaggle still pending.
Repeat: `runs/related_context_20261107_repeat/`; all 54 outcomes and paired gain/loss reports
match. All 36 original E1/control rendered contexts, selected IDs and token counts also match.

## E3: broader development review — 2026-11-07

Stream-profiled all seven dev sources / 100,090 events, including GUID availability, host
forms, PID representations, field sizes and incident anchors from query text (not gold).
Built separate unchanged-policy indexes for two new dev captures: 1,730→2,847 parts (38.90s)
and 4,559→10,332 (162.91s). All 12 associated questions ran at k=5/10/20/50. Local detailed
baselines now span 18/48 questions over 3/7 captures, not full retrieval acceptance. Other
four captures / 30 questions, including incident searches, remain pending. Separate local
ANN graphs may differ from the shared Kaggle dev graph, so these are preliminary diagnostics.

Source-command reference audits found candidate omission in both new captures even at top-50;
some multi-host questions returned only one host. Profiling also exposed limits of GUID-only
linking and a time-basis issue for private review before future hard filters. No timestamps,
queries, field policies or default retrieval changed. Candidate generation is a higher-priority
hypothesis than simply enlarging Qwen context. See RETRIEVAL_IMPROVEMENT_LOG E3 for trade-offs.

Private outputs: `runs/dev_profile_20261107/`, `runs/dev_review_191027_20261107/` and
`runs/dev_review_190518_20261107/`. Use `command_audit_final.json`, not the initial event-hit
counter output (diagnostic bug fixed and regression-tested; originals preserved). Returned
text is checked against source/provenance spans; partial body evidence is not confused with
repeated context. References are exploratory, non-exhaustive and not per-query answer keys.
Tests: 121 passed, 1 existing expected failure; no held-out events/gold, Qwen or GPU/API run.
Hash-recorded profile repeat: `runs/dev_profile_20261107_verified/`; all seven capture
profiles match. Corrected source-field audit outcomes also reproduce exactly.

## E4: fixed BM25/vector fusion — 2026-11-07

Published prior E1–E3 findings/code to main at 114d14b, excluding private raw outputs/indexes.
Declared E4_HYBRID_PROTOCOL before running: BM25 k1=1.2/b=0.75, simple fixed analyzer, RRF=60,
branch/final k=50, same proxy budgets and no field boosts/synonyms/evaluator terms. Three arms
over the same 18 questions from three reviewed captures, not new development coverage.

54 candidate lists / 162 contexts completed. Hybrid vs dense top-50 primary command-reference
checks: 4 gain-only, 1 loss-only, 13 unchanged. Packed contexts at 1,024: 1 gain/1 loss/16 same;
2,048: 1 gain/0 loss/17 same; 4,096: 1 gain/2 loss/15 same. No mixed primary cases. Keyword-only
has its own gains/losses; one capture's reviewed command references remain unrecovered.

A clearly post-hoc secondary check reused the original pilot six-event/four-probe set without
changing selections. At 4,096, hybrid vs dense has 1 gain-only / 3 loss-only / 2 unchanged.
All old dense contexts match exactly. Repeat reproduces all primary outcomes and pairs;
private files under `runs/hybrid_context_20261107/` and `_verified/`. Secondary metrics are not
a predeclared primary endpoint. No default adoption or re-embedding; no Qwen/GPU/API calls.
Tests: 127 passed, 1 existing xfail. See improvement log E4 for rationale, all caps, limitations
and next hypotheses; all-seven-capture Kaggle and actual Qwen-tokenizer validation remain open.

## 2026-11-07 — agreed broader review and E5 started

Finish the four remaining dev baselines (30 questions) before expanding E1/E2/E4 to all seven
and deciding on field-aware or host/source-diversification hypotheses. See
[improvement log](../../docs/RETRIEVAL_IMPROVEMENT_LOG.md) for fixed comparison expectations,
reference limitations and implementation deviations. Local vectors are reused, not re-embedded;
new smaller ANN graphs still require shared Kaggle reproduction. Private outputs/catalogs under
`runs/dev_review_remaining_20261107/` and `runs/dev_review_remaining_catalog_20261107/`.
134 tests pass, one existing Qwen-related xfail. Work is in progress, not quality acceptance.

### E5/E6 completed locally

Four additional baselines and field audits completed. All seven now cover 100,090 dev events /
276,228 parts, 48 questions / 192 scoped searches. Four copy-and-provenance builds reused
vectors (182.103 / 98.460 / 324.243 / 679.408 seconds), not fresh embedding inference.
Two source-reference fields are omitted from formatting; candidate misses persist in all
four newer captures. Record these separately from context fragmentation, with human review pending.

Declared [E6 protocol](../../docs/E6_ALL_DEV_COMPARISON.md): five existing arms, three proxy-token
caps, 720 contexts. Final replay 127.78 seconds; not end-to-end or GPU latency. All old E2/E4
rendered contexts/IDs/tokens reproduce; first partial E6 completed cases also reproduce after
bounded-read fix for SQLite's parameter limit. Full results, negative cases and provenance-read
deviation are in the improvement log. Private final run `runs/dev_all7_comparison_20261107_verified/`.

No universal winner or default change. Sibling gains remain concentrated in the pilot; hybrid
trade-offs and broad misses persist. Source-field/time review, new field-aware/diversification
ablations, human relevance acceptance and Kaggle/Qwen reproduction remain next. 139 tests pass,
one existing Qwen-related xfail. No held-out question/gold evaluation or retrieval tuning performed.

## 2026-11-07 — separate retention variant; E7/E8 started

Storage permits an experimental copy: about 31 GiB free, about 1.8 GiB baseline indexes.
`service_field_variant_20261107` completed in 30.43 seconds; four events changed, four chunks
re-embedded, all other 276,224 vectors reused. Default formatter and baselines unchanged.
Fresh seven-capture smoke and changed-part round-trip checks pass. Roughly 28 GiB remained
after build. New long fields demonstrate MiniLM token length is not a Qwen budget guarantee.

Declared parent-keyword and host/source-diversification rules before running against unchanged
baseline; private run `runs/dev_parent_diversity_20261107/`. Five old controls plus five new
arms; all-seven matched-budget comparisons pending completion. 145 tests pass, one existing
xfail. Michael timestamp question was drafted at this stage. Later update: Xin reports it
has been asked; response pending and obsolete draft removed. Details/limits in improvement log.

### E7/E8 completed

Ten arms × 48 queries × three proxy budgets = 1,440 contexts, 571.63 seconds. All 720 E6
controls reproduce exactly. Parent keyword/hybrid does not dominate prior keyword/hybrid.
Host diversity increases stored host-value coverage without measured reference gains. Source
diversity gives limited evidence gains and losses that depend on budget; full paired tables
and rationale are in the improvement log. Extra query work totals 365.14 seconds, dominated
by the largest capture; this aggregate is not per-arm/end-to-end latency. No global adoption.

Private compatibility/parent comparisons and host/source metadata audits are beside the final
contexts. Retention variant remains separate and structurally verified, not quality-compared.
Next: Michael field/time review, agreed relevance/adoption criteria and Kaggle reproduction.
145 tests pass, one existing xfail; no Qwen/GPU/test-capture evaluation, no timestamp changes.

## 2026-11-07 — publication and migration next

Xin reports the timestamp question has been asked; awaiting Michael's decision. Removed the
active draft (ignored private archive retained), without assuming a timestamp-policy change.
Prepare code/tests/pooled progress for GitHub; exclude generated evidence, catalogs and indexes.
Recommend staged Kaggle baseline migration before more algorithm tuning. Experimental local
single-capture runners still need porting for the shared index/private evidence paths; base
ingestion and scoped validation have the Kaggle runbook. No migration or quality pass claimed.
