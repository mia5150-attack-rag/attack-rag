# Retrieval improvement log: rationale, experiments and regressions

This is a pooled, team-readable record. No raw evidence, reference-event descriptions or
prompt tuning should be sent to Michel (D6). Detailed outputs remain in ignored `runs/`.
Local experiments are exploratory, not reported Kaggle results or adopted retrieval policy.

## Current checkpoint — 2026-11-09

**D36 implementation follow-up (engineering accepted; extended qualification complete with limits):**
Xin reports agreement with Michel to proceed.
Rationale: treating locally recorded `@timestamp` as UTC separated related channels
by hours. Adopt measured per-(capture, host) corrections, leave unsupported times
unresolved and preserve raw evidence. A new dev-only metadata migration makes a
separate store and checks every regenerated part/document/non-time field before
reusing vectors, including bitwise vector verification and explicit removal of old
unresolved timestamps. This avoids unnecessary embedding work without assuming text
is unchanged. Unit coverage includes actual Chroma metadata deletion and explicit
timezone-offset formatting. Kaggle restore/backup and the seven-dev engineering sweep
passed; use [the new restore guide](KAGGLE_D36_RESTORE.md). Initial ranked-ID differences
and the completed extended all-search audit, including residual differences, are recorded below.
Frozen windows remain an open compatibility issue. No E1–E8 algorithm is adopted by D36.

Baseline Kaggle migration and **engineering acceptance** are complete: 100,090 development
events / 276,228 chunks, fresh-host download/checksums, restored search and seven-dev
integrity/search validation (48 questions / 192 searches). This does not reproduce the
E1–E8 quality comparisons on the shared Kaggle index, establish Qwen accuracy, or adopt a
new retrieval algorithm. Default chunking, embedding and retrieval policy remain unchanged.
New team commits through `4fdfb71` subsequently changed timestamp cleaning (D36, now settled)
and added answer parsing/resolution. They are not covered by the saved index's pinned
`2e01dc1` acceptance run. Preserve that baseline; validate cleaned/index metadata
compatibility separately before accepting a new reference artifact. Whether unchanged
evidence vectors can be reused requires the checked comparison in the D36 follow-up above.

Known-good private index: `xindmia/attack-rag-dev-baseline-55b62da3/1`.
Separate verified private evidence: `xindmia/attack-rag-dev-validation-2e3d1994/1`.
Use the pinned versions; index latest/version 2 returned HTTP 404. See
[PIPELINE_STATUS](PIPELINE_STATUS.md) and [KAGGLE_DEV_RUN](KAGGLE_DEV_RUN.md) for handoff details.

Xin reports sharing the index with Michael and Michel; this does not relax D6. Michel
should read pooled documentation only, not the index's log text, raw validation outputs
or prompt-tuning material. Confirm whether his technical index access is needed. No
Dataset permissions were changed by this documentation update.

## Purpose and record format

### D36: canonical timestamp metadata and transport qualification — 2026-11-08 ET

**Why:** some original clocks disagree by hours; unverified local times must not be
presented as trusted UTC. D36 was settled by the team. Michael's cleaner already
applies the committed per-(capture, host) table; Xin's task was to carry that policy
through the saved dev index without silently changing evidence or hiding regressions.

**Implementation:** `migrate_timestamp_index.py` copies the quiescent baseline to a
new identity, regenerates every token part, rejects changed text/IDs/non-time metadata,
updates timestamp metadata only (including explicit deletion for unresolved values),
and verifies every persisted float32 vector is unchanged. A UTC-formatting edge case
was fixed: an explicitly offset-aware datetime must be converted to UTC before adding Z.
The field allowlist, 256/128 token policy, MiniLM snapshot and ranking strategy are unchanged.

**Observed seven-dev results:** 100,090 retained events / 276,228 parts; all documents
and vectors match, zero document embeddings computed. Part-level categories:

| Timestamp category | Parts |
| --- | ---: |
| Same instant, formatting normalised | 250,208 |
| Old unsupported canonical time removed | 11,021 |
| Unchanged | 14,999 |
| Changed instant or newly resolved time | 0 |

6,464 events have unresolved canonical time; none were discarded. 86,228 events still
flag original time-field conflicts, intentionally: raw fields and conflict evidence
are preserved, not rewritten to make the flags disappear. No accepted non-zero host
offset was applied in this development subset. The implementation is exercised here,
but real non-zero-offset effectiveness relies on Michel's prior cross-channel checks
and the cleaner's synthetic tests, not a new empirical claim from these seven captures.

**Storage acceptance:** build `2a33fae`, index `34e71f6f168516b1`. The first private
ZIP artifact (`...d36-index-002b0fd2/1`) listed private/ready but bulk download returned
403/404. The individual-file endpoint worked. Recovery `46ceb80` saved an opaque
container and checksum JSON, downloaded both, unpacked safely and verified **2,174
files** before opening Chroma. New private artifact:
`xindmia/attack-rag-dev-d36-index-opaque-6185aa61/1`. Seven capture audits / 48 questions /
192 searches and a five-hit restored smoke query passed. Separate private checks
`xindmia/attack-rag-dev-d36-checks-opaque-c3d7461d/1` downloaded/verified (10 files).
No second indexing pass, extra fields, permission grants or held-out events were used.
The older baseline `...baseline-55b62da3/1` remains intact. Bulk-download failure cause
is not established; the working alternate transport is not a claim to have fixed Kaggle.

**Retrieval stability:** initial paired queries used one query vector for both stores,
at k=5/10/20/50. 186/192 had identical ranked IDs and scores (absolute tolerance 1e-7);
all 192 were scoped/nonempty. This is not perfect ranked-ID equivalence. Initial logs
recorded comparison booleans only; later code also records private IDs/scores/text hashes
so future discrepancies can be reconstructed. Original differing IDs were not saved,
so their exact original payload differences cannot be reconstructed retrospectively.

A six-configuration replay at `46ceb80` found:

- Baseline vs migrated: ranked IDs/membership equal on 3/6; score multisets and exact
  text multisets equal on 6/6; vector-hash multisets equal on 5/6. This compares alternative
  selected candidates; it does not contradict bitwise preservation of every vector by ID.
- Migrated vs downloaded copy: ranked IDs, scores, text/vector multisets equal on 6/6.
- Repeated calls within each of the three stores: ranked IDs stable on 6/6.

These observations are consistent with duplicate/tied candidates, not proof of the ANN
mechanism or of identical ordered Qwen context. Equal evidence bags can still differ in
order, affecting a downstream context budget. No tie-breaking/ranking change was adopted.

**Extended qualification:** an all-192 replay at `d12fa4f` stopped after 51 pairs at
an exact-k/scope assertion. Minimum dev size is 388 parts, so a small corpus is not the
explanation. `d7f7508` separates the scope safety guard from count diagnostics: it records
actual/expected first/repeat counts, underfilled/empty results, ranked IDs, scores and
exact evidence order, without changing or inventing retrieval hits. It preserves the
earlier partial attempt in its private backup. Local and Kaggle tests: **203 passed,
1 existing expected failure**. Private audit `xindmia/attack-rag-dev-d36-search-audit-b952172e/1`
was independently downloaded to Xin's Mac on Nov 9; all six archived file hashes matched
the downloaded checksum manifest. The completed audit ended `2026-11-09T02:21:36.971780Z`
after 516.007 seconds. Its results supersede the earlier readback-pending checkpoint:

| Comparison / diagnostic | All-192 result | Interpretation |
| --- | --- | --- |
| Migrated vs restored | 192/192 equal ranked IDs, membership, ordered text, score and vector multisets | Saved-copy retrieval fidelity verified in this run. |
| Baseline vs migrated IDs / membership | 186/192 equal | Not perfect baseline equivalence. |
| Baseline vs migrated ordered text / text bags / score bags | 191/192 equal | One k=50 case changes selected evidence, retaining 49/50 IDs; review privately before declaring it harmless. |
| Baseline vs migrated vector bags | 190/192 equal | Selected candidates differ; every stored vector by ID was independently verified unchanged during migration. |
| Repeated ranked IDs within each store | 192/192 stable in all three | Repeatability observed under this run, not a guarantee for every environment. |
| Underfilled first/repeat results | Five configurations in each store, with identical configuration/count patterns | Existing behavior also present in baseline; no causal diagnosis or invented replacement hits. |
| Empty results / returned hits | Zero empty; 4,010 hits per store | Operational result counts, not relevance or attribution accuracy. |

**Why retain these diagnostics:** metadata-only migration should preserve documents and
vectors, but that alone does not guarantee identical approximate-search selections.
Checking exact ordered text exposed a residual evidence change that the six-case
text-bag check did not establish away. No tie-breaker, overfetch, reranking or chunk-rule
change is justified solely by this audit. Underfill needs a separate controlled study;
the one changed-text case needs evidence-quality review, keeping Michel blind under D6.

Notebook Version 7 (`D36 verified handoff and audit - d7f7508`) is successful, with a
current top handoff note and preserved historical cells. Quick Save used Never save
output; do not Run All. At approximately `2026-11-09T22:47Z`, draft session off and zero
active events were verified. Exact earlier-session shutdown time/total GPU allocation
remains unobserved and must be reconciled against Kaggle usage, not audit runtime alone.

**Still open:** canonical times vs frozen @timestamp-based question windows; original
time fields remain in model-visible evidence; unsupported clocks; independent recipient
execution/access; human relevance checks; Qwen attribution. No hard time filters, query
rewrites or accuracy/production claims follow from this engineering milestone.

Keep implemented engineering improvements and experimental candidates together, without
calling every experiment an improvement. For each change record: problem, rationale,
exact change, comparison/settings/input hashes, gains, losses, limitations, re-index impact,
adoption status and next verification. Preserve negative results; never overwrite a baseline.
Historical chunk policies remain in CHUNKING_POLICY; this log explains why changes were made
and what evidence supports them. PIPELINE_STATUS is the short current-status summary.

## Improvement history before retrieval experiments

| Change | Rationale | Evidence / trade-off | Status |
| --- | --- | --- | --- |
| Reusable parsing and cleaned-envelope adapter | Read heterogeneous JSON consistently and separate canonical fields/provenance from event evidence. | Structural tests and reconciled local cleaning counts; not proof of semantic cleaning sufficiency. | Implemented; Michael owns cleaning rules. |
| Reviewed field allowlist expanded for cleaned data | Retain useful event fields without indexing dataset labels or source filenames. | All retained records format; field selection can still omit useful evidence and needs security review. | Current cleaned-expanded-v1 policy; historical trial policy retained. |
| Token-bounded splitting with repeated event context | Fit MiniLM's 256-token input without silently truncating long evidence; keep each part understandable. | Exact reconstruction checks; repeated context capped at 128 tokens. Trade-off: fragmented evidence and repeated text can affect ranking/budget. | Implemented; do not enlarge inputs beyond the model guard. |
| Pinned MiniLM embeddings and persistent Chroma with capture filters | Make vector generation reproducible and keep search in the authorized capture. | Reopened indexes, input/code/model hashes, stable IDs, provenance and checkpoints. Technical operation is not retrieval relevance. | Implemented; Kaggle seven-dev build and fresh-host restore passed Nov 8. |
| Development integrity and evidence audit | Distinguish missing storage/formatting from poor selection. | Seven dev source/event-ID sets reconcile; sampled stored text matches; six-question pilot reveals partial evidence retrieval. | Engineering checks passed; quality acceptance pending. |
| Kaggle dev-only selection, device and run guards | Standardize reported runs, protect held-out scope and record commit/device/time. | T4 execution, clean named commit, seven-dev scope, private backup and fresh-host scoped query verified. | Engineering acceptance passed Nov 8; experimental quality comparisons still local. |
| E1: sibling expansion | Recover omitted fields within an already-found event without re-embedding. | Partial gains under matched maximum budgets; no additional reference events. | Experimental, not default. |
| E2: GUID-related expansion | Find other events from the same process rather than only sibling parts. | Gains AND regressions at tight budgets; details below. | Experimental; not adopted. |
| E3: wider dev profiling and two new retrieval audits | Check whether failure patterns persist beyond the familiar pilot before choosing another fix. | Structural profiles for all seven dev captures; two additional full-capture local query sweeps reveal missing candidates and coverage risks. | Diagnostic findings, not an accepted improvement. |
| E4: BM25 + vector rank fusion | Try recovering candidates omitted by vector-only search without changing embeddings. | Some advisory gains, measured losses and one unchanged failure set; benefit depends on query/cap. | Experimental; not adopted. |

For original details/counts see CHUNKING_POLICY, FIELD_POLICY, RAG_VALIDATION_CHECKLIST and
pipeline NOTES. These engineering changes were not all controlled attribution experiments;
do not claim that each increased detection accuracy.

## How we check that a change does not backfire

There is no guarantee that a finite development experiment improves every future query.
A generic algorithm can still have non-generic benefits. Use the following proposed review
protocol before adopting a retrieval change; team acceptance thresholds remain to be agreed.

1. Preserve immutable controls: same saved rankings, source/index/model versions, questions,
   tokenizer and context caps. New runs get new folders. Keep default retrieval unchanged.
2. Compare paired results for EACH query and cap, not just a mean. Record gained/lost reference
   event identities, complete-event identities and field probes. Equal counts can hide a swap;
   a case can gain and lose simultaneously. Record displaced context IDs for private review.
3. Re-run old methods after code changes. Code tests catch scope/packing/linking bugs; a replay
   checks that prior context/results remain reproducible. Neither establishes broad relevance.
4. Expand beyond this pilot: all 48 main questions across seven dev captures on Kaggle,
   including advisory, proactive AND incident cases. Obtain reviewed, question-specific evidence
   references across event types/families, not just one shared six-event reference set.
5. Separate tuning and validation by CAPTURE, not random questions from the same capture.
   Agree a development validation reservation or capture-level rotation with the team first;
   do not silently change D5. Repeated tuning on the same cases creates overfitting risk even
   when the selector never reads labels. Dev exploration is not independent validation.
6. Review gains, losses, unsupported context, token use, latency and Qwen outcomes under its
   real tokenizer/prompt budget. Reject unexplained critical losses or keep the prior method;
   an acceptable trade-off must be agreed before final selection, not invented after test scores.
7. Freeze the selected code/settings before the held-out RAG run. Do not use the 59 test
   captures to tune or repair ranking. Report negative results/uncertainty and any deviation.

Original E1/E2 cover six pilot questions and original E4 covers 18 questions over three
captures. E5 now completes local baselines for seven / 48, including incidents; E6 compares
the fixed existing methods across that set. Neither diagnostic coverage nor repeated dev
exploration establishes held-out generality, Qwen accuracy or real-workload performance.

## Agreed next review sequence — 2026-11-07

1. Finish vector-only baseline review for the remaining four development captures / 30
   questions, including the six incident questions. Preserve source/index/query fingerprints
   and private outputs; do not read held-out capture evidence or technique gold.
2. Keep engineering checks distinct from quality checks. Inspect source evidence to build
   non-exhaustive diagnostic references across event types; obtain Michael's security review
   before calling them question-specific relevance gold. Record unresolved timestamp bases.
3. Compare dense control, E1 siblings, E2 GUID-related expansion and E4 lexical/vector fusion
   across all seven / 48 questions with unchanged rules and matched 1,024/2,048/4,096 proxy-token
   caps. Record per-question gained/lost evidence identities, mixed outcomes, token use and
   runtime separately from index-build time. Cached replays are not end-to-end latency.
4. Only then decide whether to run new, separately declared field-aware/parent-event lexical
   and host/source-diversification ablations. These are hypotheses, not implemented fixes.
   Each must run the same seven-capture regression suite, not only favorable examples.
5. Reproduce on the shared Kaggle dev index for reported results; actual Qwen-token budgets,
   answer quality and reference review remain separate checks. Freeze before held-out runs.

Seven captures are seven recorded scenarios, not seven questions: there are 48 dev questions.
Repeated exploration is not independent validation. Team agreement on capture-level validation
reservation/rotation and adoption thresholds remains pending; this plan does not change D5.
The 59 held-out captures remain untouched by retrieval-quality tuning. No method is adopted.
Local smaller diagnostic indexes have different ANN graphs from the shared index; even if
stored vectors are copied exactly, their approximate-search rankings need not be identical.

## E1 — sibling-context expansion, 2026-11-07

**Question:** Can adding other parts of an already-retrieved event recover missing evidence,
without changing chunking rules or re-embedding?

Scope: one development pilot, six frozen advisory/proactive questions, no incident questions.
Replayed its saved top-50 dense rankings from the completed validation; no fresh vector
search, Qwen, training or GPU/API calls. The saved top-5 results equal the top-50 prefix for
all six questions (checked). Index: `2a60da9de6238835`, 175 events / 388 parts. It is unchanged.

### Comparison declared before running

- Dense control: pack chunks in saved top-50 similarity order.
- Sibling arm: keep the first five ranked chunks first; then other parts of their events
  in seed-parent rank / part order; then the remaining dense candidates. Deduplicate IDs.
- Both use the same whole-chunk packer, numbered evidence headers and maximum budgets:
  1,024, 2,048 and 4,096 tokens. Count the entire rendered context; skip non-fitting chunks
  and continue to smaller candidates. Never truncate evidence. No internal IDs/paths added
  to context. Siblings are linked context, not assigned semantic similarity scores.
- Token counts use the pinned MiniLM tokenizer **as a common proxy ruler**, not Qwen's
  tokenizer or its actual prompt budget. Contexts are not passed through MiniLM inference.
  The two arms have the same maximum, not identical actual token counts.
- Selection uses ranked IDs, same-event links and capture guards only. The evaluator loads
  six non-exhaustive reference events and four field-presence probes **after selection**.
  References/probes never guide context ordering. They are not query-specific answer keys.

This control is stronger than comparing five original chunks with an unbounded expansion:
ordinary dense retrieval can also fill the available budget. Expansion can displace other
evidence, so reference-only gains do not establish improved overall relevance.

### Results

36 contexts completed (6 questions × 3 caps × 2 arms). A repeat with source-run/policy guards
produced identical outcomes. Latest tests: 108 passed, 1 existing Qwen-related expected failure.

| Maximum proxy tokens | Questions with more fully included reference events | Questions with more evaluator probes covered | Questions with more distinct reference events |
| --- | ---: | ---: | ---: |
| 1,024 | 0/6 | 1/6 | 0/6 |
| 2,048 | 4/6 | 3/6 | 0/6 |
| 4,096 | 3/6 | 1/6 | 0/6 |

"Fully included" means all stored parts of that reference event fit the selected context;
a probe checks a particular reference field/value pattern. Neither is attribution accuracy,
exhaustive recall, or independent human relevance verification. Six questions about one
pilot are not six independently validated attacks. Not every reference/probe is necessary
for every question. No distinct-reference-event gain was observed at any cap.

**Interpretation:** partial success. Sibling expansion recovers some omitted within-event
evidence without a vector-index rebuild, and budget matters. It does not solve the separate
problem of finding missing events. Larger caps let the dense control catch up on some checks;
the three caps are not a basis to select a universal winner from this pilot.

### Status and next experiments (not adopted)

Keep the existing chunking/index policy and default `retrieve()` unchanged for now. A second
candidate experiment should address linked **other events**, using a process GUID where
available or a capture/host/process/time-scoped lookup. Handle PID reuse, decimal/hex IDs
and unresolved timestamps; never use technique labels/filenames as retrieval clues. Current
Chroma metadata does not include process IDs, so this needs an auxiliary lookup or reviewed
metadata work, not an assumed existing filter. Such a lookup need not recompute embeddings.

Other candidate changes: add lexical retrieval alongside dense search (requires a separate
lexical index, not re-embedding existing vectors); rerank a larger candidate pool (cannot
recover evidence outside that pool); reconstruct parent context to avoid repeated-prefix
overhead. These are proposed ablations, not proven fixes. Compare them under the same evidence
cap on broader development references before adopting anything or touching held-out data.

Change chunking/field formatting or the embedding model only if the evidence points there.
Those changes require new embeddings and a versioned vector index; a larger top-k, sibling
fetch or context-order change by itself does not. Do not silently overwrite the old index.
Repeat agreed comparisons on the seven-capture Kaggle index before reported results; no
Kaggle/T4 or end-to-end Qwen outcome is established by E1.

### Reproduce locally

```bash
PYTHONPATH=src .venv/bin/python scripts/experiment_sibling_context.py \
  --index-dir data/processed/dev_validation_trial_index/2a60da9de6238835 \
  --rankings runs/dev_validation_trial_final_20261107/retrieved_evidence.jsonl \
  --output-dir runs/sibling_context_20261107
```

Use a new output directory for a repeat. Private outputs: `summary.json` (settings/hashes,
outcomes) and `contexts.jsonl` (IDs, skipped candidates and rendered evidence). Cached pinned
tokenizer and the local generated index/rankings are required; they are not committed.
The selector is an isolated experimental module, not wired into the main retrieval path.

## E2 — one-hop related-event expansion, 2026-11-07

**Problem/rationale:** E1 cannot find a different missing event. Test whether an auxiliary
process lookup recovers other events while exposing any evidence displaced by the same cap.
This is a development hypothesis informed by E1, not an independent confirmatory experiment.

### Rule fixed before the run

Same pilot, six saved top-50 rankings, three caps and packer as E1. Three arms: dense only,
E1 siblings, and E2 related-plus-siblings. Lookup reads only capture, canonical host, event key
and owner/source ProcessGuid variants from cleaned envelopes. No technique labels, filenames,
expected rows, event types, command words or evaluator probes guide links/order.

E2 keeps five dense seeds first. Match the same capture + normalized host + nonzero valid
owner/source GUID, one hop from the initial seeds only. Never link through target/parent GUID:
a common target could connect unrelated actors. No PID-only or timestamp fallback (reuse and
unresolved times); missing GUIDs safely fall back to E1. Normalize GUID case/braces, not evidence.

At most eight other events per query, in seed-parent rank / opaque event-ID order. Interleave
their existing parts, then add seed siblings, then dense tail. Other-event context is inserted
BEFORE seed siblings so it can get space; this priority choice can crowd out E1's gains.
The eight-event cap/order are exploratory constants, not tuned or changed after this run.
The lookup is auxiliary; no new embeddings, vector records or index metadata fields.

### Paired results: improvements and regressions

54 contexts completed (6 × 3 caps × 3 arms). Cases below compare E2 with E1 at the SAME cap.
A second run reproduced all 54 outcomes and every paired gain/loss report exactly.
A gain/loss is any gained/lost reference-event hit, complete-reference event, or evaluator
field probe. "Mixed" is not counted as a clean win. "Unchanged" applies only to these measured
items, not to all text, all relevant evidence or answer correctness.

| Maximum proxy tokens | Gain only | Loss only | Mixed gains AND losses | No measured change |
| --- | ---: | ---: | ---: | ---: |
| 1,024 | 2/6 | 1/6 | 0/6 | 3/6 |
| 2,048 | 0/6 | 1/6 | 3/6 | 2/6 |
| 4,096 | 3/6 | 0/6 | 0/6 | 3/6 |

For comparison against dense-only, E2 at 2,048 has two gain-only cases, one mixed case and
three unchanged cases. Reporting only its added-event counts would hide the measured loss.
The earlier 36 E1/control measurements were reproduced unchanged on their original metrics.
Private `paired_changes` reports actual gained/lost IDs/probes and all displaced chunk IDs,
including swaps where total counts stay equal. Fields outside the small probe set still need
human review, even in a case with no measured loss.
The prior 36 rendered control contexts, chunk IDs and token counts also match exactly; this
distinguishes a regression in the new method from an unintended change to the old controls.

**Decision:** do NOT adopt E2 globally. Tight-budget regressions demonstrate that expansion
is not automatically better and that priority/packing matters. At 4,096 there were measured
gains without measured losses in this pilot, but choosing that cap as a winner from these
observations would not establish generality. The event cap/order can omit useful events;
broader linking can introduce background evidence. Default retrieval and chunking stay intact.

Next candidate: investigate budget allocation/parent reconstruction or selection of related
context, using wider reviewed dev evidence and the paired regression report. Declare each
new rule before running it; do not hand-pick known attack fields to make this pilot pass.
Retest both controls as well as the candidate. Wider Kaggle validation and Qwen remain pending.

### Reproduce E2

```bash
PYTHONPATH=src .venv/bin/python scripts/experiment_sibling_context.py --related-events \
  --index-dir data/processed/dev_validation_trial_index/2a60da9de6238835 \
  --rankings runs/dev_validation_trial_final_20261107/retrieved_evidence.jsonl \
  --output-dir runs/related_context_20261107
```

Outputs remain private and ignored; use a new directory to repeat. Tests after E2: 116 passed,
1 existing expected failure. Unit cases cover GUID normalization, missing/target-only GUIDs,
common targets, capture/host isolation, bounded interleaving and equal-count evidence swaps.
No GPU/API/Qwen run or default-policy adoption occurred.

## E3 — broadened development review, 2026-11-07

**Rationale:** E1/E2 used one familiar capture. Before selecting a new retrieval rule, inspect
other captures and query forms. Do not confuse a larger answer-context budget with better
candidate generation. This is exploratory development review, not an independent test score.

### What was actually completed

- Streamed all seven dev cleaned files (100,090 events) through a structural profile. No
  held-out raw events or gold labels read; query anchor diagnostics use dev question text only.
- Built isolated local indexes for two smallest remaining dev captures, with the same pinned
  model and unchanged formatting/splitting. `SDWIN-191027223020`: 1,730 events / 2,847 parts /
  38.90s recorded indexing. `SDWIN-190518213907`: 4,559 events / 10,332 parts / 162.91s.
- Ran all six frozen questions per new capture at k=5,10,20,50: 48 additional searches.
  Stored counts, source hashes, event-ID completeness and sampled stored text checks pass.
- Audited returned text against source-derived provenance spans, separating any returned
  event part from complete/partial command-field coverage. Diagnostic launch references
  were selected from inspected source commands, not used by the retriever and not treated
  as technique labels or query-specific answer keys. They still need human security review.

Detailed local baselines now cover 3/7 dev captures and 18/48 main dev questions, including
the original pilot. Four captures / 30 questions still need detailed retrieval review,
including all incident questions. Earlier two large-index advisory smoke queries do not
constitute that missing review. Per-capture diagnostic ANN indexes may differ in ranking
from a shared seven-capture index; repeat the protocol on Kaggle before reported results.

### Findings, possible improvements and limits

| Observed issue | Why it matters | Candidate action, not adopted |
| --- | --- | --- |
| Neither new capture's source-selected launch-reference set appeared in any of its six questions' top-50 results (4 references in one, 10 in the other). | No evidence budget or reranker limited to these candidates can recover those events. References are non-exhaustive and not all mandatory for each question; absence is not a technique-accuracy score. | Compare lexical-plus-dense candidate generation or task-neutral query decomposition; keep dense control and paired loss checks. Do not inject known answer terms. |
| Some multi-host review questions returned top-50 results from a single host. | Host names/background records can dominate and other host activity may be underrepresented. More hosts is not automatically more relevance. | Test query-scope-aware host/source diversification with evidence checks, not arbitrary equal quotas. |
| GUID-link eligibility varies from 43.6% to 99.3% of records across dev captures. | E2 cannot link GUID-less records. This is record coverage, not a query success rate. | Keep missing-GUID fallback; assess other reviewed joins separately rather than claim universal GUID expansion. |
| Short/FQDN host forms and decimal/hex PID forms coexist. | Literal identifier matching and future hard filters can miss valid candidates. | Use validated capture-scoped aliases / auxiliary numeric PID views, preserving raw values; do not merge same short names across domains or join solely by reused PID. |
| Incident anchor diagnostics show a time-basis conflict between a query window, raw time fields and canonical indexed time. | A strict canonical-time filter could remove intended evidence. The current search uses capture scope, not such a time filter. | Michael to review private provenance with cleaning/query contracts before any normalization or hard time filtering. Do not guess an offset or edit frozen questions here. Keep Michel blind to raw details. |
| Long call traces and PowerShell-related fields occupy substantial text in several captures. | Field/prefix volume can affect ranking and budget without being a truncation bug. | Review field-aware candidate representations / parent reconstruction as controlled variants; do not strip potentially useful text based on this profile alone. |

Priority from this review: improve/check candidate coverage before attributing everything
to Qwen's evidence budget. No new retrieval/chunking rule is adopted; indexing the two local
diagnostic copies did not replace the original indexes or change their embedding policy.

### Audit correction and provenance

A new evaluator initially used a missing-key defaultdict lookup that inflated event-hit
counts. It was caught before recording these findings, fixed, directly regression-tested
and rerun into new outputs. The original diagnostic JSON is preserved but invalid for event
hit counts; use only `command_audit_final.json`. Complete/partial field counts and host
distributions were unaffected. Actual retrieval outputs and previous E1/E2 results unchanged.

Private outputs (D6, not for Michel):

- `runs/dev_profile_20261107/summary.json`: all-dev profiles and source-cited anchor examples.
- `runs/dev_review_191027_20261107/`: query outputs and corrected command audit.
- `runs/dev_review_190518_20261107/`: query outputs and corrected command audit.

Reproduce profiling with `scripts/profile_dev_retrieval.py --output-dir <new-private-dir>`.
New capture searches use `scripts/validate_dev_retrieval.py --capture-id <dev-ID> --index-dir
<completed-index> --output-dir <new-private-dir>`. `scripts/audit_command_coverage.py` takes
matching rankings, index, capture and evaluator-only `--term` selections; details stay private.
Latest tests: 121 passed, 1 existing Qwen-related expected failure. No Qwen/GPU/API use.
The structural profile was repeated with explicit query/split/GUID-rule hashes in
`runs/dev_profile_20261107_verified/`; all seven capture profiles match. Corrected command
audits also reproduce their complete outcomes. Raw diagnostics remain private and ignored.

## E4 — keyword/vector candidate retrieval, 2026-11-07

**Rationale:** E3 found execution references absent from the top-50 pool. More prompt tokens
or reranking that same pool cannot recover them. Test another candidate route, not another
chunking change. This is separate from D18's keyword technique-classification baseline.

The [fixed protocol](E4_HYBRID_PROTOCOL.md) was written before the first E4 run. It specifies
BM25 k1=1.2/b=0.75, fixed alphanumeric/casefold analyzer and positive IDF; equal reciprocal-rank
fusion with constant 60; top-50 from each route, at most 100 in the union, final top-50.
No field boosts, synonym/label vocabulary, query rewriting or evaluator terms enter retrieval.
No parameters were changed after the results. Algorithm citations are in the protocol, not
evidence that this project's scores must improve. BM25 uses an auxiliary in-memory lexical
index over existing chunk text; embeddings/Chroma/default retrieval remain unchanged.

### Scope and controls

Same three reviewed dev captures and 18 frozen queries (9 advisory/9 proactive; no incident).
Three arms: saved dense rankings, keyword-only diagnostic and hybrid RRF. Same packer and
1,024/2,048/4,096 MiniLM-tokenizer proxy maximums, without sibling/related expansion. 54 candidate
lists and 162 contexts are repeated configurations, NOT 162 independent questions or attacks.
The hybrid has two search routes, so identical final candidate/text caps are not equal compute.
Dense retrieval is replayed: run timing is not fresh end-to-end retrieval latency.

Reference catalogs are evaluator-only and loaded AFTER all selections: two pilot launch-command
references, four in one newer capture and ten in the other. These are non-exhaustive source
examples, not technique ground truth, per-query answer keys or a complete relevance set.
The primary measurements differ from E1's six pilot events/four probes; do not compare their
counts as if the denominators or evidence definitions were identical.

### Primary results: hybrid versus dense (18 query cases)

Gain/loss checks compare actual reference-event identities and complete command fields.
A context with no measured change can still have different/unreviewed relevant text.

| Stage / maximum proxy tokens | Gain only | Loss only | Mixed | No measured change |
| --- | ---: | ---: | ---: | ---: |
| Top-50 candidates, before packing | 4/18 | 1/18 | 0/18 | 13/18 |
| Packed / 1,024 | 1/18 | 1/18 | 0/18 | 16/18 |
| Packed / 2,048 | 1/18 | 0/18 | 0/18 | 17/18 |
| Packed / 4,096 | 1/18 | 2/18 | 0/18 | 15/18 |

The candidate gains occur in advisory cases. One newer capture's selected launch-reference
set remains absent under both keyword and hybrid retrieval for all six questions. The other
new capture has recoveries for some named-technique questions, not all wordings. Plain literal
keyword matching is not a universal answer for broad/proactive or semantic workflow questions.
Keyword-only is also not a universal winner: at candidate level it has five gain-only, two
loss-only, two mixed and nine unchanged cases versus dense. Its trade-offs are preserved in
the private paired report. Do not silently replace the vector control with this diagnostic arm.

### Secondary compatibility audit (explicitly post-hoc)

After the first E4 run, additionally checked the original pilot's six-event/four-probe set
against the SAME frozen selections. This was not a predeclared primary endpoint and did not
change ranking, parameters or packing. It protects against interpreting command-only gains
as preservation of all previously inspected evidence. Hybrid vs dense across six pilot queries:

| Maximum proxy tokens | Gain only | Loss only | Mixed | No measured change |
| --- | ---: | ---: | ---: | ---: |
| 1,024 | 2/6 | 1/6 | 0/6 | 3/6 |
| 2,048 | 4/6 | 0/6 | 0/6 | 2/6 |
| 4,096 | 1/6 | 3/6 | 0/6 | 2/6 |

All original dense pilot context strings, IDs and token counts match E1 exactly. The second
E4 run reproduced every primary candidate/context outcome and paired change; secondary audit
results are stored separately with a post_hoc flag. Gains do not erase losses at other caps.
Do not select 2,048 as universally optimal from these explored cases.

### Decision and next question

Do NOT adopt plain BM25/RRF globally. It helps some candidate omissions without re-embedding,
but misses others, can crowd out earlier evidence and often fails to promote useful candidates
high enough for a small context budget. No Qwen answer accuracy or all-query generality shown.

Next candidate hypotheses: field-aware/parent-event lexical representations to reduce repeated
context effects, or task-neutral query decomposition for broad workflow questions. They need
separate declared rules, old-control replay and broader reviewed dev references; no hand-picked
attack terms or silent post-hoc boosts. Four captures/30 main queries and Kaggle validation
remain pending. E4 reused the same 18 questions and does NOT increase coverage beyond 3/7.

### Reproduce and inspect

```bash
PYTHONPATH=src .venv/bin/python scripts/experiment_hybrid_retrieval.py \
  --output-dir runs/hybrid_context_20261107_verified
```

Use a new folder; it requires the three local diagnostic indexes and saved runs listed in
the script's CASES. `runs/hybrid_context_20261107/` preserves the first run;
`runs/hybrid_context_20261107_verified/` includes the repeat/secondary audit. Hashes identify
protocol, code, source questions, split, source rankings and evaluator catalogs. Private JSONL
contains contexts/IDs; summary has per-case/per-query gains AND losses. Do not send raw evidence
to Michel. Only pooled results belong in this log. Tests: 127 passed, 1 existing expected
failure. No Qwen, GPU, training, embedding rebuild or default-policy change.

## E5 — remaining development baselines (completed locally; quality not accepted)

Agreed to finish four remaining captures / 30 questions before new ranking ablations.
Added `scripts/copy_dev_index.py` to reuse existing vectors in smaller local diagnostic
indexes, rather than pay for new embeddings. Evidence text/metadata must match regenerated
dev-only formatted/split records exactly; all copied vector coordinates are round-trip checked
within 1e-7 absolute tolerance (Chroma's float32 cosine renormalization). IDs/counts/source
hashes/policy/package versions are checked. No claim of ANN ranking equivalence or GPU speedup.

Implementation findings/deviations are retained, not erased:

- The first pilot copy failed a bit-exact vector test: evidence matched, maximum vector
  difference was 1.49e-8. Added bounded numeric checks and regression tests; repeat passed.
- The initial full-index copy traversed original provenance files before filtering by capture.
  This was broader than the intended dev-only read boundary, including non-dev provenance
  prefixes in programmatic processing. Stopped it; no held-out gold, question evaluation,
  evidence output or ranking tuning used those records. No full-index provenance traversal
  is allowed in the revised helper: spans are regenerated only from the chosen dev input.
- A second attempt was stopped for performance: every already-scoped ID batch repeated the
  large-database metadata filter. The revised path resolves IDs with one capture-filtered
  read, then reads those IDs directly and verifies capture/text/metadata before writing.
  Failed/interrupted artifacts are retained privately, never accepted as completed indexes.

Added `scripts/audit_reference_fields.py`: evaluator-only span coverage for explicit private
source references, including non-command fields. Repeated context is not counted as original
body coverage; complete and partial field identities stay separate. References are exploratory,
non-exhaustive and capture-wide, NOT per-query relevance gold. They must never feed ranking.
Michael's security/applicability/time-basis review remains pending.

Private run root: `runs/dev_review_remaining_20261107/`; catalogs:
`runs/dev_review_remaining_catalog_20261107/`. All four new capture runs and field audits
completed: 30 questions / 120 searches. Combined with the older three baselines, all seven
now complete 48 questions / 192 searches at k=5/10/20/50, with capture scope checked.
All 100,090 dev events / 276,228 parts reconcile. The four copied indexes represent
93,626 events / 262,661 parts; no embedding inference was rerun for those copies.
Copy-and-provenance times: 182.103, 98.460, 324.243 and 679.408 seconds for the four captures
in the planned order. These are not fresh embedding-build or vector-query latency figures.

Two selected source-field references are omitted by the existing formatter. Keep this as
a separate field-policy finding for Michael/Xin review; do not call it a candidate ranking
miss or silently include new fields. Such a policy change needs versioned chunking/embeddings.
The selected non-exhaustive references in all four newer captures are absent from dense
top-50 candidates for every associated question. Other relevant records may still be present:
this is not exhaustive recall, a false-answer count or proof every question needs these events.
A further timestamp-basis conflict reinforces the need for review before hard time filtering.
No timestamps, source fields, query text or ground truth were corrected during the run.
Default retrieval/chunking/embedding policy unchanged. Final tests: 139 passed, 1 existing xfail.

E6 replay prepared in `scripts/compare_dev_retrieval.py`; fixed settings and field-span
endpoints are declared in [E6_ALL_DEV_COMPARISON](E6_ALL_DEV_COMPARISON.md) before its run.
It compares existing methods, not the two unimplemented hypotheses. Record completed scope,
paired losses, old-control compatibility and timing caveats after execution.

## E6 — existing methods across seven dev captures (completed locally, not adopted)

Protocol: [E6_ALL_DEV_COMPARISON](E6_ALL_DEV_COMPARISON.md). Final private run:
`runs/dev_all7_comparison_20261107_verified/`. All 48 questions (including six incident),
five arms and three caps completed: 720 contexts, 720 paired context comparisons. Evaluator
catalogs contain 27 non-exhaustive reference events / 39 source fields: 37 retained fields,
two formatting omissions. Complete ORIGINAL FIELD spans are the new shared endpoint, not
the earlier pilot substring probes. Do not compare old scalar scores as identical endpoints.

The first replay completed three cases, then hit SQLite's parameter limit loading a larger
capture's documents/metadata. Kept the failed run; changed extraction to scoped IDs plus
bounded 512-record reads, with count/identity/capture checks. No ranking/settings changed.
Final run reproduces all 270 contexts from those first three completed cases exactly.
Separately, all 54 original E2 and 162 original E4 context strings/IDs/token counts match.
Their overlap is intentional; these compatibility checks do not add independent query cases.

### Paired context results versus dense control

Each cell is **gain-only / loss-only / mixed gains AND losses / no measured change**, out of
48 queries. Compare reference-event identities, complete-event identities and complete fields.
No measured change does not mean identical context or preservation of all relevant evidence.

| Method | 1,024 proxy tokens | 2,048 proxy tokens | 4,096 proxy tokens |
| --- | --- | --- | --- |
| Siblings | 0 / 0 / 0 / 48 | 4 / 0 / 0 / 44 | 3 / 0 / 0 / 45 |
| GUID-related + siblings | 2 / 0 / 0 / 46 | 2 / 0 / 1 / 45 | 4 / 0 / 0 / 44 |
| Keyword-only | 1 / 3 / 2 / 42 | 2 / 2 / 3 / 41 | 5 / 3 / 2 / 38 |
| Keyword + vector RRF | 2 / 1 / 0 / 45 | 4 / 0 / 1 / 43 | 3 / 4 / 0 / 41 |

At equal top-50 candidate depth, hybrid vs dense is 8 / 0 / 2 / 38; keyword-only is
7 / 0 / 5 / 36. These gains do not ensure the evidence survives budgeted packing. Expanded
sibling/related candidate sets can be larger than 50, so do not use them as equal-depth wins.
Compared with siblings (not dense), related expansion at 2,048 still has three mixed cases
and one loss-only case, with 44 unchanged. Broader scope does not remove the original trade-off.

Sibling gains remain confined to the familiar pilot. Most newer diagnostic misses persist
across methods, including the incident reference set at the 2,048 cap. Zero-reference unchanged
cases are weak regression protection, not evidence of success on diverse questions. Candidate
and context completeness do not establish per-query necessity, precision or Qwen correctness.
Do not select a universal winner or universally optimal cap from these explored development data.

Final replay: 127.78 seconds. Across seven cases: 4.53 seconds lexical construction, 0.43 seconds
GUID-link construction; median incremental query work: lexical 18.96 ms, fusion 0.043 ms,
siblings 0.070 ms, related expansion 1.216 ms. These exclude vector search/data/model loading
and Qwen; fusion additionally needs lexical lookup. CPU cached replays are not end-to-end
latency or Kaggle GPU efficiency measurements. No GPU/API/Qwen calls or embeddings rebuilt.

### Decision / next steps

Do not adopt an experimental method globally. The engineering/search sweep is complete locally;
retrieval-quality acceptance, human reference review and shared Kaggle reproduction are not.

1. Review the two formatter omissions and unresolved timestamp bases with Michael. Keep raw
   details in private catalogs/audits; only pooled status goes to the blinded question author.
2. Next declared ablation: field-aware/parent-event lexical representation, using retained
   evidence only, to reduce repeated-context effects. It cannot restore omitted source fields
   or guarantee semantic matches. Test unchanged controls and every dev query/cap.
3. Separately test host/source diversification where multi-host queries show concentration.
   Diversifying an already one-host top-50 cannot find absent hosts: any filtered searches
   and alias rules must be explicit, scoped and versioned. Avoid source/time heuristics that
   quietly infer attack labels or treat conflicting time fields as resolved.
4. Confirm team review/acceptance criteria and reproduce chosen settings on Kaggle before
   reporting results. The 59 test captures are not a tuning set. No field-policy change is
   adopted here, and neither new ranking hypothesis has been implemented or tested yet.

## Follow-up: secondary field variant and E7/E8 (2026-11-07, completed locally)

User approved storage check, separate experimental retention index, parent-keyword and
diversification experiments, and a timestamp-review draft. Defaults remain unchanged.
Declared protocol: [E7_E8_EXPERIMENT_PROTOCOL](E7_E8_EXPERIMENT_PROTOCOL.md).

Storage preflight: 33,270,755,328 bytes free (30.99 GiB); measured baseline folder bytes
1,939,718,858. Guard requires twice baseline size plus an 8-GiB reserve. Secondary version:
`data/processed/service_field_variant_20261107/` (seven capture-scoped indexes, not a new shared
Kaggle ANN graph). Build completed in 30.43 seconds: 100,090 events / 276,228 parts. Four
events change under generic addition of ServiceFileName/ImagePath; four parts re-embedded,
276,224 vectors reused by copying existing scoped databases. Baselines are not overwritten.
New manifests/checkpoints/ID checks, fresh scoped smoke searches for all seven and independent
round-trip checks of all four changed parts pass. Free after build: 30,246,088,704 bytes
(28.17 GiB). Old copied session records/checkpoint elapsed times are historical baseline
values; use root summary.wall_seconds for this variant build, not copied historical timing.

Variant construction is NOT a measured retrieval improvement or an adopted field policy.
Two new chunks are around 5,500 characters while below 200 MiniLM tokens; the maximum among
four is 5,529 characters / token maximum 186. MiniLM length safety does not imply Qwen length
safety. Actual generation-token budget checks remain mandatory before Qwen handoff.

E7/E8 use the UNCHANGED baseline, not the variant, to isolate search changes from retention.
Added parent-event BM25 with body-only part selection/RRF; exact-metadata host, source and
combined filtered-search round-robin arms. All five prior arms remain controls. Completed
1,440 contexts over the same seven / 48 questions / three caps. Private run:
`runs/dev_parent_diversity_20261107/`. All 720 prior E6 context strings/IDs/token counts
reproduce exactly. No gold labels, timestamp correction, Qwen/GPU calls or default changes.
Tests: 145 passed, 1 existing expected failure. Xin reports the timestamp question has now
been asked of Michael. Response/decision pending; obsolete draft removed from active docs.

### Paired results versus dense

Cells: gain-only / loss-only / mixed / unchanged, each out of 48 questions. Same non-exhaustive
event/complete-field identities as E6; unchanged cases can still have different text or no
reference coverage. The current reference sets are not per-query necessity gold or accuracy.

| New arm | 1,024 proxy tokens | 2,048 proxy tokens | 4,096 proxy tokens |
| --- | --- | --- | --- |
| Parent-event keyword | 0 / 2 / 3 / 43 | 0 / 2 / 3 / 43 | 2 / 1 / 5 / 40 |
| Parent-keyword + vector RRF | 2 / 4 / 0 / 42 | 2 / 2 / 0 / 44 | 2 / 2 / 2 / 42 |
| Host diversification | 0 / 0 / 0 / 48 | 0 / 0 / 0 / 48 | 0 / 0 / 0 / 48 |
| Source diversification | 1 / 1 / 0 / 46 | 5 / 0 / 0 / 43 | 10 / 2 / 0 / 36 |
| Combined host + source | 1 / 1 / 0 / 46 | 5 / 0 / 0 / 43 | 9 / 2 / 0 / 37 |

### Isolating the keyword-representation change

Compare E7 with its matched older keyword control, not only dense:

| Comparison (after vs before) | 1,024 | 2,048 | 4,096 |
| --- | --- | --- | --- |
| Parent keyword vs chunk keyword | 0 / 2 / 1 / 45 | 0 / 3 / 1 / 44 | 2 / 3 / 4 / 39 |
| Parent hybrid vs chunk hybrid | 1 / 3 / 0 / 44 | 0 / 3 / 1 / 44 | 0 / 2 / 4 / 42 |

This particular parent representation/part-ordering rule is not a fix: it regresses against
the existing hybrid on several cases. That does not establish that every possible field-aware
method fails; no separate field-boosting method was tested. Do not tune favorable weights
or synonyms after seeing these results and call that independent validation.

Host diversification DID change coverage despite no reference gains: at 2,048 tokens, 24/48
contexts include more distinct stored host values. Source diversification increases stored
source-value coverage in 45/48. Aliases are not merged, so host-value counts are not necessarily
distinct physical computers. More diversity is not automatically more useful evidence.

Source gains span two captures at 2,048 and three at 4,096; not all seven and not a broad
incident success. The new incident diagnostic references still remain missed at 2,048.
At 4,096, increased source variety coexists with two measured evidence-loss cases. The
combined rule is not better than source-only on these checks. Keep per-query reports;
do not select a universal cap/winner from this explored reference set.

### Runtime / decision

Full ten-arm run: 571.63 seconds (about 9.53 minutes). Aggregate added-query work for the five
new arms: 365.14 seconds; the largest capture accounts for 344.04 seconds. These combine
parent lookup/fusion, query embeddings and filtered searches; they are NOT isolated per-arm
latencies. Old dense is cached replay, so do not present wall-time ratios as fair end-to-end
comparisons. The extra filtered-search cost is an operational drawback to measure on Kaggle;
a GPU for embedding/generation does not itself establish Chroma query speed.

Do not adopt globally. Preserve baseline and experimental version. Secondary field retention
is structurally verified but has NOT yet received a matched retrieval-quality comparison;
E7/E8 deliberately kept that index out to avoid confounding two changes. Next: Michael reviews
field retention and authoritative time basis; agree reviewed query-specific references and
adoption criteria; then isolate retention impact and reproduce on Kaggle. Actual Qwen-token
packing and answer accuracy remain untested. No held-out retrieval/evaluation was performed.

Reproduce search experiments with `scripts/compare_dev_retrieval.py --cases <private-cases>
--output-dir <new-folder> --experimental-retrieval`, using project Python and PYTHONPATH=src.
Variant builder: `scripts/build_service_field_variant.py --cases <private-cases> --output-root
<new-root>`. Generated secondary indexes and raw contexts remain ignored/private; code/docs
are local and not published by this task. Control and metadata audits are saved beside results.

## Handoff for publication / migration

Historical recommendation below: the proposed baseline migration has since completed;
the November 8 engineering follow-up records what passed and what remains unproven.

Xin requested publication before another experiment. Publish code, tests and pooled records
only; generated indexes, raw contexts, private source-reference catalogs and archived draft
stay ignored. No experimental ranking or retention policy is promoted to the default.

Recommendation: baseline Kaggle migration next, not another broad local algorithm sweep.
Use named-commit CPU setup, small T4 dev build, shared seven-capture build, private Dataset
save/restore and scoped validation. Local capture-index experimental scripts need explicit
adaptation before shared-index/reference Kaggle use; see PIPELINE_STATUS/KAGGLE_DEV_RUN.
Michael's field/time decisions and reviewed query-specific relevance evidence remain pending.
Later bounded tests can examine retention impact/source diversity; do not use the 59 test
captures to pick another retrieval algorithm. No Kaggle execution or quality acceptance implied.

## Migration reliability follow-up — 2026-11-08

These are operational improvements/checks, **not new retrieval-quality ablations**. They do
not change the E1–E8 comparisons, default ranking or scientific evaluation configuration.

| Change/check | Problem and rationale | Verified outcome / limitation |
| --- | --- | --- |
| Test private storage on CPU before rebuilding | A code-only notebook save did not preserve the earlier index, so persistence needed a real round-trip test before another long GPU build. | Synthetic upload/download passed; no GPU or capture evidence used for that preflight. |
| Automatic full-index backup immediately after writer success | Avoid a completed index remaining only in ephemeral session storage while waiting for a handoff. | Entire index, manifests, provenance and checksums saved before validation; 2,169 index files matched after download. Storage operations do not alter ranking. |
| Fresh-host acceptance, not only same-session reopening | Leftover files/caches can hide an incomplete backup or environment dependency. | Old build/checkout absent; version-1 Dataset downloaded, checksums matched, reference Chroma query returned five hits from 276,228 parts; seven audits / 192 searches passed on the restored index. This is not answer accuracy. |
| Pin the usable Dataset version | A successful version-save response did not establish that the later version could be downloaded. | Latest/version 2 returned HTTP 404; explicit version 1 restored successfully. Retain the failed-attempt record; do not call version 2 reusable. |
| Isolate the storage client | Diagnose download failures without changing pinned embedding/query dependencies. | Kaggle 2.2.5 installed with pip --target in a separate directory/process. Version 2 still failed; version 1 worked. Client version and version pinning changed together, so no causal upgrade claim. |
| Separate private validation artifact | Do not depend on the unavailable index-version update for audit evidence. | A separate version-1 validation Dataset was created, downloaded and verified. Source logs/retrieval evidence remain off limits to the blinded query author. |
| Record whole allocations and stop after verification | Indexer timing excludes setup, failed attempts, downloads, debugging and idle time. | Indexer: 2,765.821 s (46.10 min). Whole sessions displayed about 1 h and 18 min respectively, then stopped. T4 x2 allocation, one process-visible GPU; weekly quota still applies. |

Reference code: `2e01dc1533b6dbfe4e4786b3105460c0de07669e`; MiniLM snapshot:
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; baseline `cleaned-expanded-v1`, 384 dimensions,
256-token embedding bound. Setup: 145 tests passed, 1 existing Qwen-formatting expected
failure. No secondary-field policy, timestamp precedence or experimental ranking was adopted.
No Qwen generation or held-out test evaluation was run during migration.

Next: Michael verifies recipient-side restore and generation handoff; Xin/Michael review
query-specific evidence and field/time choices. Run matched shared-index/Qwen-budget checks
before adopting a candidate. The secondary retention variant is still structurally tested,
not quality-proven. Keep baseline controls and negative results. Freeze before test evaluation.
