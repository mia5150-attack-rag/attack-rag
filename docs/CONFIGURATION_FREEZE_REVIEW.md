# Two-stage configuration freeze: index build, then evaluation

**Current update (2026-11-24, after integrating `4daef69`):** D40 is settled at
512 answer tokens for development, and Michael and Xin have confirmed the D6
amendment permitting Michel to read development outputs and logs. He still does
not tune prompts/retrieval or access held-out test artifacts before the test run
is complete. This supersedes pending-D40/D6 wording below, not the remaining
Stage 2 freeze requirements.

Michel's record of
the Nov 23 meeting confirms the two-stage sequence with Michael and Michel and
freezes D12 at **3,000 Qwen evidence tokens**, dropping the 6,000 candidate.
D38 dense/top-50 is confirmed for the first development run. The full comparison
is now 48 development questions × two arms = **96 answers**; Stage 2 as a whole,
remains open. The earlier dual-budget proposal and pending-sequence
wording below are history, superseded where explicitly updated here. Michel's
access is governed by the confirmed D6 amendment above.

Draft for Xin, Michael and Michel, prepared 2026-11-22. This checklist brings together
the agreements needed before the 59-capture Kaggle index build and final evaluation.
**Xin approved all Stage 1 policy items on 2026-11-22:** settings I1–I7,
the two-stage build order, engineering-only checks before Stage 2, and Xin's
ownership of the test-index build, integrity validation and private backup/restore.
This records
Xin's approval only, not approval on behalf of Michael or Michel. Query-time and
evaluation settings remain open for development discussion. Index execution still
requires the clean build record, engineering checks and team confirmation below.

[DECISIONS.md](DECISIONS.md) remains the authoritative decision log. This document
is the review checklist, not a replacement or a new interpretation of settled rules.
After review, update the relevant decisions and create the completed freeze record
described in [KAGGLE_TEST_INDEX_BUILD.md](KAGGLE_TEST_INDEX_BUILD.md).

In plain language, a **configuration freeze** means agreeing on the exact recipe
before running the held-out test: which evidence is available, how it is retrieved,
what Qwen sees, and how its answers are scored. We can compare alternatives on the
seven development captures; we must not choose a recipe because it scores better
on the 59 test captures. A capture is one recorded attack exercise containing many
events, not one individual log event. Decision IDs below are references, not a
substitute for the explanation. **Stage 1 freezes the index recipe; Stage 2 freezes
the experiment.** Pending evaluation proposals are not final decisions.

## New sequencing requested by Xin

1. **Stage 1 — pre-index freeze:** lock cleaning, included fields, chunking,
   embedding model/token limits, vector representation, timestamp metadata and
   development/test artifact separation. Prepare and build the 59-capture index
   once the build authorization and reproducibility record are complete.
2. **Continue development only:** discuss and test evidence budgets, answer caps,
   prompts, retrieval depth/ranking, query text, generation settings and packing
   using the seven development captures. These do not normally require new vectors.
3. **Stage 2 — evaluation freeze:** record all final query-time settings and the
   scoring/check plan before any test retrieval-quality inspection or generation.

Test indexing is an engineering operation, not permission to tune on test data.
Before Stage 2, allow counts, schema/provenance checks, token-limit checks, file
hashes and backup/restore integrity checks only. Do not inspect test search answers,
raw evidence examples or scores to choose settings. Preserve failures; do not
silently alter the frozen recipe to accommodate a test capture.

**Coordination note:** the existing D19/build runbook used an overall freeze before
test indexing. Xin requests replacing that sequence with these two gates. Michael's
confirmation and the corresponding decision-log/runbook amendment are still needed;
this document does not claim the whole team already approved the change.

**Subsequent execution authorization (2026-11-22):** Xin explicitly instructed
proceeding with the Stage 1 build without waiting for Michael. For this build,
Michael's confirmation is no longer a launch prerequisite at Xin's direction;
it remains unreceived and must not be claimed. The index-only authorization is
`configs/index_freeze.json`. Engineering gates still apply, and Stage 2 remains
closed. Earlier pending-confirmation wording below is retained as review history,
not as the current launch gate. See the D19 amendment in DECISIONS.md.

## Existing agreements

These are already recorded decisions, not new requests to choose different values.
Raise an explicit amendment if the team wants to change them.

| Topic | Recorded agreement | Reference |
| --- | --- | --- |
| Study conditions | Keyword baseline, no-retrieval Qwen and RAG Qwen. SFT/LoRA excluded; Xin also confirmed this in the Nov 22 discussion. | D13; handoff |
| Split | Seven development captures and 59 test captures; split by capture. No training split. Use development data for choices, then the held-out test under the frozen configuration. | D5 |
| Build order | Previously: build the test index after the overall freeze. Xin now requests a pre-index freeze followed by a separate evaluation freeze, as explained above. Team confirmation of the sequencing amendment remains pending. | D19; Xin, Nov 22 |
| Reference platform | Kaggle T4; one visible GPU per job. Named clean commits, package records and run manifests. The earlier separate 20-hour project cap was removed; account quota still applies. | D19, D20; handoff Nov 8 |
| Label separation | No label-derived answers in indexed evidence or prompts; scoring reads the ground truth separately. | D4, D37 |
| Blinding | Xin and Michael inspect evidence and make prompt/retrieval choices. Michel reviews pooled results and methodology, not raw outputs or prompt tuning. | D6 |
| Canonical timestamps | Use Sysmon's `UtcTime` as UTC. For other events with `@timestamp`, apply the already measured offset for that capture and host from `configs/timestamp_offsets.json`. If no accepted offset exists, leave canonical time unknown rather than guessing. Retain original timestamp fields. Do not remeasure offsets to tune from held-out evidence. | D36; details below |

## Stage 1 — pre-index settings frozen by Xin

These settings determine the data representation or vectors. Xin accepts the values
below for the next index build. Implementation alone was not approval; this explicit
request records Xin's approval. Michael's confirmation and operational acceptance
remain separate. Any later change needs an impact review and a new artifact version.

| Item | Pre-index value accepted by Xin | Reason and remaining check |
| --- | --- | --- |
| I1 Cleaning and fields | Retain cleaned-event-v1 and the current expanded field allowlist in FIELD_POLICY.md. | Keep the two conditions on the same cleaned evidence basis; validate newly prepared development inputs against the saved index. |
| I2 Chunk unit | Retain cleaned-expanded-v1: one event, split into parts when oversized, preserving references and repeated context. | Xin accepts this representation for the build. Record Michael's confirmation against the still-open chunk-policy decision D9; do not infer retrieval quality from build acceptance. |
| I3 Embedding token limits | Keep MiniLM's 256-token total input limit and the current 128-token repeated-context allowance. | Avoid silent embedding truncation. These are not Qwen evidence-budget values. |
| I4 Embedding model | Keep all-MiniLM-L6-v2, snapshot `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384 dimensions. | Actual development embedder; D0b still allows model-choice review. A different embedder requires a new index. |
| I5 Vector store | Retain Chroma, normalized vectors, cosine metric and capture-scoped retrieval. | Match the development configuration; no cross-capture evidence in a question's context. |
| I6 Timestamp metadata | Apply the agreed timestamp conversion described above to test cleaning and index metadata; retain events whose canonical time is unknown and preserve original fields. | This freezes stored timestamp handling only. Whether to apply a query-time window is a separate open choice, E10. Do not drop unresolved events during indexing. |
| I7 Test index separation | Build a separate 59-capture index and private versioned Dataset; preserve the seven-capture artifact. | Keeps development and test scope distinguishable and avoids overwriting the accepted artifact. |

Changing cleaning, field selection, chunking or the embedding model normally requires
regenerating affected index content. A metadata-only timestamp migration can reuse
vectors only under the existing strict unchanged-text/vector checks. Do not assume
every timestamp change requires re-embedding or that every change can reuse vectors.

### What the timestamp agreement means

The saved offset is `UtcTime - @timestamp` for a particular capture and host, not
a universal adjustment for the whole dataset. For example (invented, not a capture
finding), an accepted offset of +2 hours converts `08:00` to canonical `10:00`.
An event with only `TimeCreated` or `EventTime` remains unresolved under this rule.
Offsets were accepted only when at least 95% of the host's Sysmon events were within
60 seconds of a whole-hour difference, at least 99% of those agreed on the same
hour, and that hour was within ±14. Do not invent a replacement offset for rejected
hosts. Original timestamps remain in evidence text; corrected time is index metadata.

### Three different token limits—not one setting

- **Embedding input: 256 MiniLM tokens per part**, with up to 128 tokens allowed
  for repeated context. This controls what the search model can encode; the context
  allowance is within the total limit, not 128 extra tokens on top.
- **Qwen evidence budget: proposed comparison of 3,000 versus 6,000 Qwen tokens.**
  This controls how much retrieved or sampled log evidence goes into an answer.
  Instructions and the question add tokens beyond this evidence budget.
- **Qwen answer cap: proposed starting value of 512 generated tokens.** This
  limits the answer Qwen writes, not the evidence it reads.

MiniLM and Qwen use different tokenizers, so their token counts are not interchangeable.

## Stage 2 — query-time and evaluation settings open for discussion

The shared settings apply equally to no-retrieval and RAG. They do not automatically
change the saved vectors, but they must be fixed before test searches are inspected
for relevance or held-out generation/scoring starts. They do not block a separately
authorized Stage 1 index build. Existing adopted scoring rules remain in force.

| Item | Suggested agreement | Evidence or decision still needed |
| --- | --- | --- |
| E1 Evidence budget | Frozen at 3,000 Qwen tokens for both arms; 6,000 dropped. | D12, Nov 23 meeting recorded by Michel in a82c09b. Full development comparison is 96 answers; format-conflict review remains open. Earlier pilot results below are historical evidence, not a new budget decision. |
| E2 Answer cap | Start development at 512 generated tokens; freeze after inspecting cap hits and incomplete answers. | Config uses 512, but D40 is proposed. Do not silently change the cap for one condition. |
| E3 Retrieval method | Dense similarity retrieval, 50 candidates, packed in rank order for the first development run. | D38 confirmed by Michael and Xin at the Nov 23 meeting (reported by Michel). Later development changes require new recorded configurations; hybrid/expansion methods are not adopted defaults. |
| E4 Packing and evidence unit | Retain whole-piece packing: skip pieces that do not fit; do not truncate. Explicitly accept or revise the whole-event versus split-part difference between the arms. | No-retrieval uses seeded whole events; RAG uses indexed parts. Matching budgets does not remove this difference. D12 leaves this open. |
| E5 Prompt | Use v0001 for the first development comparison; freeze the selected version and hash after review. | Xin/Michael own revisions. A prompt change creates a new version, not an edit to an already used prompt. |
| E6 Model and generation | Qwen2.5-7B-Instruct, 4-bit, temperature 0, seed 42; adapter_path null. Record the actual model snapshot/environment used. | Current configuration; keep the same settings across model conditions. The embedding snapshot is a different model pin. |
| E7 No-retrieval sampling | Retain sample_seed 42 and one fixed sample per capture at each budget. | Confirm that this is the intended comparison. Variation across other seeds is not measured and must not be inferred. |
| E8 Search-query text | Retain the full frozen question as the search query for the first comparison. | Candidate-list effects are an open methodological issue; do not add query rewriting for selected questions only. |
| E9 Scoring and final run | Compare predicted ATT&CK technique sets with the answer keys; report precision, recall and F1, exact/sub-technique and parent-level results, and capture-level averages. Use the answer-resolution and scoring rules explained below. Do not select a better test rerun. | Existing scoring agreements and proposed additional checks have different statuses; see below. Michael's scorer review and remaining issues need a recorded disposition. |
| E10 Query-time window | Suggested first evaluation: do not apply a hard time-window filter. Decide on development data. | Frozen query windows and canonical clocks are not fully reconciled. This is not part of the stored timestamp freeze; any chosen filter must retain an explicit policy for unknown canonical times. |

Changing the Qwen evidence budget, answer cap or prompt does not itself require
re-indexing. Changing retrieval ranking generally changes query-time behavior rather
than stored vectors, although methods needing extra data structures require their own
build work. Any new method that requires different indexed text, embeddings or
additional stored structures reopens the affected Stage 1 settings; it is not merely
a query-time adjustment. The new two-gate sequencing awaits team confirmation.

### Observed evidence for the budget and answer cap review

On 2026-11-22, the Kaggle pilot used clean execution commit
`7e35b6222e51bb829a7edfe879f4c86ff7702b92`, Qwen2.5-7B-Instruct in 4-bit,
one visible T4 GPU, temperature 0, seed 42 and a 512-token answer cap. These are
pilot settings, not a freeze approval.

| Setting tested | Observation | What it supports |
| --- | --- | --- |
| 3,000 evidence tokens, no retrieval | Two answers generated; longest answer 53 tokens; zero answers hit the 512-token cap. | This small pilot ran. It does not establish quality or memory safety across all 48 development questions. |
| 3,000 evidence tokens, RAG | Two answers generated; longest answer 64 tokens; zero answers hit the cap. | This small pilot ran. It does not establish RAG superiority or settle the answer cap. |
| 6,000 evidence tokens, no retrieval | CUDA out of memory in `transformers/integrations/sdpa_attention.py`, in `sdpa_attention_forward`. The operation requested another 4.29 GiB with approximately 3.88 GiB free. | The current execution path failed on the T4. This is a feasibility constraint, not an accuracy comparison or proof that 6,000 tokens can never fit. |
| 6,000 evidence tokens, RAG | Not reached after the failure. | No feasibility or quality conclusion for this condition yet. |

The planned eight-answer pilot produced four answers. Both 3,000-token limited
runs show `aborted` in their manifests; neither is a full development run. The
failure and outputs were preserved in a private backup, downloaded again and
verified against all 21 file checksums. The idle GPU session was stopped.

Before choosing E1, investigate the memory issue, record any execution change and
rerun both conditions at both budgets under consistent settings. Do not combine
old and changed execution paths into a single controlled comparison. If 6,000
remains infeasible under the agreed platform, record that constraint explicitly
and agree on an alternative; do not silently mark 3,000 approved. E2 likewise
remains open: four short answers cannot establish that 512 is adequate generally.
No Chroma rebuild is indicated by this model-execution failure.

Detailed answers and evidence IDs remain private under D6. The pooled observations
above can be shared with Michel. See [the Qwen guide](QWEN_KAGGLE_GUIDE.md) for how
loading, evidence tokens and answer tokens differ.

#### Synthetic attention diagnostic on 2026-11-22

At clean commit `502667ca4cf23d9eb72afa97c654606d601447ce`, a separate Kaggle
diagnostic used synthetic Qwen-shaped tensors on Tesla T4 with PyTorch
`2.10.0+cu128`. It read no captures, labels, questions or model weights.

| Attention path | Sequence length | Peak allocated GPU memory | Outcome |
| --- | --- | --- | --- |
| Automatic grouped-query SDPA | 6,500 | 11,284,836,352 bytes, about 10.51 GiB | Completed with finite output. |
| Explicit KV-head repetition and memory-efficient SDPA, no math fallback | 6,500 | 231,495,680 bytes, about 0.216 GiB | Completed with finite output. |

Both paths also completed at length 64. The efficient candidate passed the small
causal-attention reference comparison with maximum absolute difference
`0.0009765625` (test tolerances: `rtol=0.01`, `atol=0.01`). The diagnostic worker
finished in 19.28 seconds; this is not total GPU allocation time. Kaggle displayed
approximately 20 minutes of allocation before shutdown, including idle and UI time.

This supports testing a memory-efficient client implementation; it does not prove
which backend ran in the original failure, full-model memory safety, or equivalent
generated answers. The automatic synthetic operation fits alone because Qwen's
weights and other model state are absent. No generation code or final budget has
changed. Next: implement an explicitly recorded candidate, test it, and repeat the
real-model pilot consistently across all four conditions.

The original diagnostic receipts were downloaded to Xin's Mac as
`attention-probe-receipts-502667c.zip`; its SHA-256 matched the Kaggle archive:
`98efa6bb3918b7ce7aa00107ef74bb52a6c12363a76bc2512f3c013d4fde8386`.
The GPU session was verified off after the download. These synthetic receipts
contain no attack evidence or credentials.

#### Real Qwen candidate pilot on 2026-11-22

The repeat pilot at clean execution commit
`51386e3a9c71ad978ec114449d7b6329ca511dbc` generated all eight answers using
`llm.attention_backend=efficient_sdpa`. The default remains `auto`; this is a
candidate execution setting, not a team freeze decision. Each manifest confirms
`attack_rag_efficient_sdpa_v1`, Transformers 5.0.0 and resolved Qwen revision
`a09a35458c702b33eeacc393d103063234e8bc28`.

| Condition | Evidence budget | Answers | Peak allocated GPU GiB | Longest answer tokens | Answers at 512-token cap |
| --- | --- | --- | --- | --- | --- |
| No retrieval | 3,000 | 2 | 7.850 | 53 | 0 |
| RAG | 3,000 | 2 | 5.936 | 50 | 0 |
| No retrieval | 6,000 | 2 | 6.379 | 93 | 0 |
| RAG | 6,000 | 2 | 6.478 | 54 | 0 |

Both 6,000-token conditions completed without CUDA out of memory on these tested
prompts. Peak memory is measured over each process and need not grow monotonically
with the evidence budget; different evidence is packed and loading is included.
This pilot repeats **two unique questions from one development capture**, not all
48 questions across seven captures. Its manifests correctly remain `aborted` for
the intentionally limited runs. It establishes feasibility for these prompts only.
The seven-capture engineering preflight separately passed all 192 retrieval checks.

Private output review found the Summary/Techniques headings in all eight outputs;
rerunning the existing parser reproduced all saved item counts. Three answers
parsed to empty lists and explicitly declared NONE. One additional answer mixed
a technique list with NONE, a contradictory output flagged for private review.
Do not silently change the parser, prompt or that answer to improve a score.
Xin's 2026-11-24 development plan is to preserve v0001 and the existing parser for
the first full 96-answer comparison (3,000 evidence tokens, 512-token development
answer cap, settled under D40), then review conflict frequency and raw/parsed consistency across all
seven development captures. The parser keeps technique pairs and ignores a separate
NONE line, equally for both arms. A later v0002 clarification, if needed, must be
tested and recorded separately on development data before Stage 2. See
`ANSWER_PARSING.md`; this plan does not approve the remaining Stage 2 settings.
No attribution accuracy or preference for a budget is established by this pilot.

Backup creation initially failed before upload because the title had 56 characters
and Kaggle permits 6–50. A metadata-only retry with a shorter title created private
Dataset `xindmia/attack-rag-dev-efficient-pilot-6866109e/1`; no model was rerun.
The restored backup passed all 25 file hashes, also independently checked on Xin's
Mac. The original failed status is retained alongside a separate successful
`backup-recovery.json`; do not mistake the original storage failure for generation
failure. The GPU session was verified off after download (Kaggle displayed about
22 minutes of allocation including setup, recovery and UI time).

Local archive: `qwen-efficient-pilot-backup-51386e3.zip`, SHA-256
`323dd4c6e225a4a76e2251a9d4398931f702e1472f7d0a0ef816e363b91be88f`.
The archive contains private evidence and must not be sent to Michel or committed.
The original next-step proposal was a two-budget comparison. It is superseded by
the Nov 23 D12 decision and the Nov 24 plan above: run both arms at 3,000 tokens
across all 48 development questions, preserving v0001/parser, then review the format
conflicts with Michael. D40 was subsequently settled at 512 on Nov 24; cap-hit
diagnostics remain required.

### How answers will be scored

These explanations unpack the decision references; they do not approve the checks
that are still proposed.

| Rule | Meaning in this project | Status / reference |
| --- | --- | --- |
| Compare sets of techniques | Precision asks how many predicted techniques were correct; recall asks how many expected techniques were found; F1 balances the two. Repeating an ID does not earn extra credit. | Existing metric rule, D1 |
| Exact versus parent-level matches | The main result checks the specific sub-technique when the label provides one. A second result collapses IDs to their parent technique. For example, `T1003.001` and `T1003.003` share parent `T1003` but are not the same sub-technique. Where the published label is parent-only, a more specific answer in that family counts as a match. | Adopted, D2 |
| Resolve IDs and names consistently | Ask for an ATT&CK ID and technique name. The scorer checks the pinned ATT&CK list and revoked-ID mapping. A valid ID wins; if it is missing or invalid, an exact normalized name match may recover the ID. No fuzzy name guessing. A valid ID/name disagreement keeps the ID and is counted. Duplicates collapse; no valid item means an empty prediction set. Report both the headline with name fallback and an IDs-only sensitivity result, plus resolution-error counts. | Settled, D8 |
| Average by capture, not by log count | Score each question, average questions within each capture, then average captures within each use case. A capture with many events or questions must not dominate the result. Keep LSASS campaigns as a separate case study rather than pool them with single-technique captures. | Adopted, D3 |
| Advisory candidate lists | Advisory questions ask which of the supplied candidates happened. Ignore predicted techniques outside that list for precision/recall/F1, but report how often the model goes off-list separately. Proactive and incident questions test open attribution. | Adopted, D23 |
| Two ground-truth views | For proactive and incident questions, the main result uses the original published labels. A second result adds the 133 present-but-unlabelled technique findings from the decoy-exclusion workflow; the 26 unresolved cases enter neither key. Never edit the published labels. The expanded key is AI-derived, only sample-checked by a human, and limited to the 29 pool techniques—not exhaustive ground truth. | Adopted, D24 |
| Uncertainty and paired comparison | Resample captures, keeping a capture's questions together, to show uncertainty rather than just one score. The implementation uses 2,000 bootstrap resamples, seed 5150. Compare RAG and no-retrieval on the same captures and report an interval for their score difference. A retrieval ablation means changing one retrieval component to test its contribution. | Capture-level uncertainty follows D3; paired-comparison/ablation plan remains proposed under D16 |
| Contamination checks | Keep capture identifiers and answer-revealing metadata out of prompts. The proposed checks shuffle answer keys between captures within the single-technique and LSASS groups (200 seeded permutations), and have Xin or Michael review 10 sampled model outputs. These can flag concerns; they cannot prove Qwen never saw the public data in pretraining. Shuffled scores need not be zero because captures share labels. | Controls implemented but D15 remains proposed; explicit review still needed |

For a simple invented scoring example, if the expected set is `{A, B}` and a model
returns `{A, C}`, precision and recall are both 1/2, so F1 is 0.5. Here A/B/C stand
for technique IDs, not real findings. An empty valid answer set is different from
a failed model call: generation failures must be preserved and investigated, not
silently converted into an ordinary wrong answer (generation/scoring separation, D37).

### What is still not final

The study arms and split are agreed, but this checklist does **not** yet choose the
3,000- or 6,000-token evidence budget, approve the 512-token answer cap, adopt dense
retrieval with 50 candidates as the final method, settle the evidence-unit difference,
or approve a final prompt. The table's “retain” wording is a recommendation to review,
not evidence of approval. Xin and Michael should record the chosen value and reason
after development checks. Stage 1 has Xin's approval; Stage 2 choices and other
reviewers' approvals remain pending. The attention execution backend is also not
frozen: record the selected backend consistently with the final generation settings.

## Assumptions for Xin to provide

These are blank inputs, not assumptions attributed to Xin. Add rows as needed.
Keep raw logs, answer examples and query-specific findings in private artifacts so
Michel can review this checklist without breaking D6.

| Assumption | Why we would use it | How to check it on development data | Consequence if false | Team response |
| --- | --- | --- | --- | --- |
| To be provided by Xin | Pending | Pending | Pending | Not reviewed |
| To be provided by Xin | Pending | Pending | Pending | Not reviewed |
| To be provided by Xin | Pending | Pending | Pending | Not reviewed |

Distinguish a working assumption from an observed result. For example, a successful
restore verifies storage integrity; it does not establish that every retrieved piece
is relevant. The research tests whether RAG improves attribution; an improvement is
not an assumption to approve in advance.

## Review responses and responsibilities

For each I/E item, add **accept**, **revise** or **defer**, with the selected value,
reviewer's name, date and reason. An unanswered item is not consent. Do not mark the
entire checklist approved because one reviewer accepts a subset.

| Item or group | Review response and selected value | Reviewer and date | Follow-up |
| --- | --- | --- | --- |
| I1–I7 | Accepted by Xin: retain the values in Stage 1; I6 covers metadata only, not time filtering | Xin, 2026-11-22 | Michael confirmation; pin policy/config hashes and clean build commit |
| Two-stage build order | Approved by Xin: index after Stage 1; subsequently authorized proceeding without waiting for Michael | Xin, 2026-11-22 | D19 amendment and runbook updated; Michael approval not received or claimed |
| Pre-Stage-2 validation boundary | Approved by Xin: counts, schema/provenance, token limits, hashes and backup/restore checks only; no test relevance review, Qwen answers or scores | Xin, 2026-11-22 | Carry this restriction into the build procedure and acceptance record |
| Stage 1 ownership | Approved by Xin: Xin runs the test-index build, engineering validation and private backup/restore checks | Xin, 2026-11-22 | Confirm schedule, quota, storage and access before execution |
| E1 | 3,000 Qwen evidence tokens; 6,000 dropped | Nov 23 team meeting, reported by Michel in a82c09b | Execute the 96-answer development comparison; remaining evaluation freeze still open |
| E2 | Pending | Xin and Michael; date pending | Cap-hit and completeness review |
| E3–E10 | Open for discussion; list choices individually | Pending | Development-only review; do not reopen adopted scoring rules implicitly |
| Xin's assumptions | Pending | Pending | Add and review assumptions |

Operational ownership and timing are recorded below. Xin has accepted Stage 1
ownership; other assignments and the build schedule still need confirmation:

| Work | Proposed owner | Confirmed owner and date |
| --- | --- | --- |
| Kaggle development run and private backups | Xin, with Michael reviewing model/evidence behavior | Pending |
| Budget, cap and prompt/retrieval freeze | Xin and Michael; Michel records pooled methodology decisions | Pending |
| Test-index build, engineering acceptance and restore checks | Xin | Accepted by Xin, 2026-11-22; schedule pending |
| Held-out generation and private output review | Xin/Michael, to allocate | Pending |
| Pooled report tables and write-up | Michel, with team review | Pending |

## Stage 1 checklist — before test indexing

- [x] Xin approves all Stage 1 policy items: I1–I7, two-stage sequencing, engineering-only validation before Stage 2, and Xin's build/validation/private-backup ownership (2026-11-22).
- [x] Xin explicitly authorizes launch without waiting for Michael; D19 amendment records actual authority, not fabricated team approval.
- [x] Reconcile KAGGLE_TEST_INDEX_BUILD.md with Stage 1 authorization; historical full-evaluation approval cells are superseded for this run.
- [x] Commit index-only authorization in configs/index_freeze.json: scope, actual authorizer/date, locked-package file and policy/config hashes, embedding revision, timestamp-offset table hash and split hash. E1–E10 remain open.
- [x] Record full clean execution commit and actual package/runtime facts in the build's private build-receipt.json: executed at 9ced661efd19269c8bf107c97b636b4b09ca285d; final unattended run completed (log checked Nov 23).
- [x] Earlier seven-capture development preflight passed at 51386e3 (192 retrieval checks, representation/token-limit audits); cleaner, chunker, field policy, token splitter, embedder and offset table are byte-unchanged through test-build pin 9ced661. This reuses the recorded preflight, not a newly executed development evaluation.
- [x] Confirm build GPU quota, disk headroom, owner-private storage and backup/restore plan; the saved run completed. Recipient access remains a separate action, not implicitly granted.
- [x] Build a separate 59-capture artifact: fa10450efb3ce959; 698,692 events / 1,889,365 parts; private Dataset xindmia/attack-rag-test-stage1-43f3a349/1. Kaggle verified 14,898 hashes and same-host fresh-process restored integrity. No test relevance inspection or evaluation.

Stage 1 acceptance is not retrieval-quality or accuracy acceptance. Engineering
failures require documented investigation; a policy change requires explicit review
and, where necessary, a rebuilt index and repeated development checks.

## Stage 2 checklist — before held-out retrieval review and evaluation

- [x] Development plumbing checks and eight-answer real-model pilot executed on Kaggle; format conflict remains flagged for review.
- [ ] Full 48-question development comparison at the frozen 3,000-token budget in both arms (96 answers), with timing/memory and output-cap records. This supersedes the earlier dual-budget plan.
- [ ] Retrieval/evidence limitations reviewed; unresolved issues have an explicit disposition.
- [ ] Evaluation choices E1–E10 and attention backend recorded individually; any impact on Stage 1 assessed.
- [ ] Xin's supplied assumptions reviewed, with limitations recorded rather than treated as facts.
- [ ] Xin and Michael explicitly approve selected settings; approvals and date recorded in DECISIONS.md.
- [ ] Complete freeze record, file hashes and clean code commit recorded; no placeholder values.
- [ ] GPU quota, storage headroom, owners, private Dataset access and run schedule confirmed.

Only after Stage 2 proceed with held-out retrieval-quality review, Qwen generation
and scoring. The index may already have been built under Stage 1. Preserve failed
attempts and receipts. A post-freeze executable fix or method change requires a
recorded review of its effect and whether development checks must be repeated; do
not quietly tune against held-out results.

## Related documents and revision history

- [Development runbook](KAGGLE_EVAL_DEV_RUN.md)
- [Test-index build procedure](KAGGLE_TEST_INDEX_BUILD.md)
- [Field policy](FIELD_POLICY.md) and [chunking policy](CHUNKING_POLICY.md)
- [Pipeline status](PIPELINE_STATUS.md)

2026-11-22: Xin's requested team-review draft prepared with an AI assistant. Existing
agreements and proposed freeze choices separated; assumption and approval fields left
unfilled. No run configuration, index, approval or execution pin changed.

2026-11-22: Expanded at Xin's request with plain-language timestamp, token-limit,
answer-resolution and scoring explanations, illustrative examples, and an explicit
list of choices still pending. Decision IDs retained for traceability. No decision
status, configuration value or approval changed.

2026-11-22: Added the actual Kaggle pilot observations for E1/E2 at Xin's request,
including the 6,000-token attention-memory failure and the unrun RAG condition.
Budget and answer-cap decisions remain pending; no quality conclusion or freeze
approval follows from this incomplete pilot.

2026-11-22: At Xin's explicit request, split the freeze into an index-recipe gate
and a later evaluation gate. Recorded Xin's approval of I1–I7 only; moved query-time
filtering to open item E10. Other reviewers' approvals, the build-order amendment
and execution prerequisites remain pending. No index build, configuration mutation,
team-wide approval or GitHub publication performed by this documentation update.

2026-11-22: Xin explicitly approved all Stage 1 items after reviewing the approval
list. Extended the recorded approval beyond I1–I7 to include the two-stage build
order, engineering-only validation boundary and Xin's operational ownership.
Michael's confirmation, decision-log/runbook reconciliation and engineering
prerequisites remain pending. Stage 2 settings are not approved by this action;
no index build or evaluation was started.

2026-11-22: Xin subsequently authorized executing Stage 1 without waiting for
Michael. Recorded the index-only authorization separately from the still-open
evaluation freeze. No other person's approval is inferred. The launch procedure
now checks frozen input hashes, exact clean commit, test-only scope and disk space;
it suppresses the indexer's smoke query. Build completion, acceptance and backup
remain distinct statuses and are not claimed by this approval.
