# Pipeline progress and next steps

Snapshot: 2026-11-24. This is the current-status summary; detailed measurements go in
[pipeline NOTES](../notebooks/rag_pipeline/NOTES.md), rules in [CHUNKING_POLICY](CHUNKING_POLICY.md),
and team approvals in [DECISIONS](DECISIONS.md). Update this file when a milestone changes.
No production-readiness or attribution-accuracy claim is implied by a completed engineering step.

## Current milestone: Stage 1 test index complete — recorded 2026-11-24

The unattended saved run succeeded; its final log was verified on Nov 23 and
rechecked for this handoff. It indexed **59 test captures, 698,692 events and
1,889,365 parts**. The seven-development-capture index remains separate/unchanged.

| Artifact / receipt | Accepted value |
| --- | --- |
| Notebook | Owner-private `xindmia/attack-rag-test-index-unattended`, Version 1, script version `372796342` |
| Execution commit | `9ced661efd19269c8bf107c97b636b4b09ca285d` (clean pinned checkout) |
| Index ID | `fa10450efb3ce959` |
| Private Dataset | `xindmia/attack-rag-test-stage1-43f3a349/1` (no collaborators added by this workflow) |
| Saved-run duration | 23,338.1 seconds, 6h 28m 58.1s; not indexing-only time or combined time including the failed interactive attempt |
| Kaggle setup | 318 tests passed, one warning |
| Backup verification | 14,898 file hashes verified after downloading the exact Dataset version on Kaggle |
| Final status | `STAGE1_SUCCESS`, `status=completed`, `backup_verified=true` |

Engineering acceptance reconciled capture/event sets and source hashes, checked
all recorded provenance token limits, and checked deterministic sampled stored
text, metadata, vector dimensions and normalization. The downloaded copy passed
the same engineering checks in another process. This was a **same-host restore**,
not a separately provisioned host or teammate restore; the full backup has not
been independently checksum-verified on Xin's Mac. No held-out search-quality
review, Qwen answers or test scores were produced. Stage 2 remains open.

Latest team update (`a82c09b`, Nov 23): D12 is frozen at **3,000 tokens**;
the development comparison is now **48 questions × two arms = 96 answers**,
not the previously proposed 192-answer dual-budget sweep. D38 dense/top-50 is
confirmed for the first development run. Michel is scheduled to run it Nov 25;
confirm the seven-development-capture scope. His proposed access to development
outputs/logs still awaits Xin/Michael confirmation under D6; until then, pooled
results only and private failures/format review go to Xin or Michael. No access
permissions are changed by this document.

Next, in order: Michael's private review of the development pilot format conflict;
full seven-capture/48-question development comparison (96 answers); remaining Stage 2
configuration approval; independent recipient restore/environment check before
held-out use; final frozen evaluation. Use the **development** Dataset for
development runs, not the new test Dataset. Access for Michael must be arranged
explicitly; this handoff does not grant access or expose evidence to Michel.

See [the accepted artifact and restore handoff](KAGGLE_TEST_INDEX_BUILD.md) and
[the development runbook](KAGGLE_EVAL_DEV_RUN.md).

## Historical: interrupted attempt and unattended launch — 2026-11-22

**Unattended restart submitted:** owner-private notebook
`xindmia/attack-rag-test-index-unattended`, **Version 1**, named
`Stage 1 unattended build - 9ced661`, uses Save & Run All with GPU T4 x2
(code exposes GPU 0 only). The saved-version viewer showed Running; its log
confirmed clean execution pin `9ced661efd19269c8bf107c97b636b4b09ca285d`
and locked-environment setup starting. Both required Secrets were enabled with
Xin's explicit permission; values are not in code or logs. The interactive draft
is off. This confirms saved-job launch, not build/backup success. Follow the
saved version's Logs/Output, not the old interactive output. No continuous/hourly
agent monitor is configured. No Qwen generation or test evaluation authorized.

The interactive Stage 1 build at `de22a79` is **not running or complete**. Last
confirmed output was 312,320 parts. An inactivity warning/reconnect led to a fresh
session: checkout, run directory, scratch inputs and process variable were absent.
No successful test Dataset or checkpoint was recovered. The empty replacement
GPU session was stopped. Earlier launch/progress entries below are historical,
not the present job state.

Xin approved restarting via a dedicated owner-private Save & Run All notebook.
The new foreground wrapper includes engineering-only acceptance, private backup,
all-file checksum verification and restored-store acceptance. Saved-run launch is
confirmed above; the final result is pending. No Qwen/test scoring; development
index unchanged. See KAGGLE_TEST_INDEX_BUILD.md for the recovery procedure.

## Earlier Qwen pilot status — 2026-11-22

- Stage 1 follow-up: Xin authorized the separate 59-test-capture engineering build
  without waiting for Michael; no other teammate's approval is claimed. The
  index-only receipt and launcher were published and launched on Kaggle at clean
  commit `de22a79ed4ad33eec98cc3d7a44231836501f5ea`. Reference setup passed
  311 tests with one warning. Build worker launched; completion, engineering
  acceptance and private backup are not yet claimed. Reported pre-run quota:
  28h 31m. Working disk: 19.4 GiB free after setup; separate `/tmp` scratch disk
  has ample staging space. The evaluation freeze stays open; no test questions,
  Qwen calls or scores. Live pooled progress is in notebook cell Stage 1 S1.
- Publication status: code and pooled findings are on GitHub at `c8ab66c`.
  The shared Kaggle notebook handoff is in a saved draft. The approved code-only
  version save could not be completed because Safari controls returned
  `noWindowsAvailable`; a new version is not confirmed (last counter observed: 7).
  An editor should use **Quick Save / Never save output**, verify completion,
  and record the version number. Do not run cells or save private runtime files
  merely to publish the handoff. Private pilot artifacts are backed up separately.
- The automatic attention path at `7e35b62` generated four 3,000-token pilot
  answers, then failed with CUDA out of memory at 6,000 tokens, no retrieval.
- Synthetic T4 diagnostics at `502667c` supported testing an explicit efficient
  SDPA candidate. The candidate is opt-in; default configuration remains `auto`.
- Repeat Qwen pilot at clean commit `51386e3`: **8/8 answers generated** across
  both arms and both budgets; no memory error. These are two questions from one
  development capture, not the full development evaluation. Peak process memory:
  7.850/5.936 GiB at 3,000 (no retrieval/RAG), 6.379/6.478 GiB at 6,000.
- No answer hit the 512-token cap. One answer mixed technique entries with NONE;
  Michael should review this output-format conflict before the full comparison.
  The existing parser was not changed; no accuracy conclusion is recorded.
- Kaggle setup: 303 passed, one warning. New preflight: seven capture audits,
  48 questions / 192 retrieval checks. Existing index and vectors are unchanged.
- Backup title exceeded Kaggle's 50-character limit; a metadata-only recovery
  succeeded without regenerating answers. Private artifact:
  `xindmia/attack-rag-dev-efficient-pilot-6866109e/1`. All 25 file hashes passed
  on restore and on Xin's Mac. Original failure plus recovery records retained.
  The GPU session is off. Detailed answers/evidence stay private under D6.
- At that point the next proposal was a 192-answer dual-budget comparison.
  Superseded by the Nov 23 D12 decision: now 96 answers at 3,000 tokens; D40 and
  remaining Stage 2 choices stay open. The pilot itself processed no held-out
  captures; the later engineering-only test-index build is accepted above.

See [the freeze review](CONFIGURATION_FREEZE_REVIEW.md) for observations and limits,
[the Qwen guide](QWEN_KAGGLE_GUIDE.md) for component roles, and
[the development runbook](KAGGLE_EVAL_DEV_RUN.md) for execution.

## Earlier local preflight — 2026-11-22

Xin confirms SFT is out of scope at present. The saved D36 development index is still
`34e71f6f168516b1` / `xindmia/attack-rag-dev-d36-index-opaque-6185aa61/1`;
no replacement or added captures are recorded since our Nov 9 handoff. Teammates added
Qwen/evaluation integration and Michael's item 33 inspection, not a new index.

Local runbook fixes: use the restore cell's `repo` path, avoid a second installation,
verify original build hashes plus a narrow comment-only cleaner compatibility check,
validate regenerated dev inputs before generation, and pilot/resume the four budget/arm
runs using actual generated run paths. Compatibility receipts retain original provenance;
no index or manifest is overwritten. Default historical restoration remains strict.
The compatibility helper has five regression tests; full local suite: **275 passed,
1 skipped**. Python cell syntax checked; no Qwen call, Dataset write, GPU allocation,
or held-out capture processing occurred in this preflight. Updated instructions still
require Kaggle execution from a clean published commit containing the fixes.

The Qwen pilot needs **only the existing seven development captures**, not a full-data
index. After development comparison and freeze, build/verify/save the 59-test-capture
index using the frozen policy. Test indexing remains blocked before freeze. The older
full local index is not a substitute for a reference Kaggle-built test index.
The prepared [test-index build procedure](KAGGLE_TEST_INDEX_BUILD.md) covers the
freeze record, exact 59-ID selection, cleaning/report preservation, build commands,
engineering acceptance, private backup and fresh-session restore. Selection/plan
checks need no held-out events. The test-scoped validator and actual build/storage
execution checks remain step 4 work; development-only guards are not removed.
Step 1 reference code is `7e35b6222e51bb829a7edfe879f4c86ff7702b92`.
Use the updated development runbook's pin/compatibility assignments for step 2;
the historical restore guide's default pin remains available for reproducing its
older acceptance record. No freeze decision or step 2 execution is recorded yet.

## Current handoff — 2026-11-09

**D36 engineering migration accepted; extended qualification completed with limits below.**
The new separate index is `34e71f6f168516b1`, built at `2a33fae` from the seven
dev captures: **100,090 events / 276,228 parts**. Every regenerated document/part ID
matched, every stored vector was verified unchanged, and no document embeddings were
computed. Only timestamp metadata changed; the older baseline is preserved.

- New private index: `xindmia/attack-rag-dev-d36-index-opaque-6185aa61/1`.
- Verified private checks: `xindmia/attack-rag-dev-d36-checks-opaque-c3d7461d/1`.
- Recovery at `46ceb80`: 2,174 downloaded/unpacked file hashes, seven capture audits,
  48 dev questions / 192 searches and a five-hit restored smoke query passed.
  Private checks backup also downloaded and verified (10 files).
- Metadata changes: 250,208 formatting-only; 11,021 old unsupported timestamps removed;
  14,999 parts unchanged. All events remain indexed; 6,464 events have unresolved
  canonical time. No non-zero measured offset was applied in these seven captures.
- Initial paired searches: 186/192 identical ranked IDs/scores (1e-7 tolerance);
  all 192 scoped/nonempty. Six-case follow-up at `46ceb80` found matching text
  **multisets** and score multisets on all six, not a proof of identical context order.
  See the improvement log for limits and the extended all-search check.
- Current code `d7f7508`: **203 passed / 1 existing expected failure**, locally and
  on Kaggle. Code changes after the build add backup transport and diagnostics,
  not new cleaning fields, chunk text, vectors or a ranking policy.

Use [the D36 restore guide](KAGGLE_D36_RESTORE.md) for team execution; no rebuild is
needed. No collaborators were added to the new private artifacts: Michael needs
separate access. Michel remains outside evidence/indices/private outputs (D6).
Frozen query windows, hard time filtering, held-out events and Qwen prompts are unchanged.

**Extended audit checkpoint:** the initial all-search audit at `d12fa4f` stopped
after 51 pairs on an exact-k/scope assertion; minimum dev size is 388 parts, so lack
of available data does not explain a short result set. The corrected `d7f7508`
audit keeps a strict scope guard and records actual/expected first/repeat counts,
underfills, empty results and exact evidence order; it does not change retrieval.
Its private backup `xindmia/attack-rag-dev-d36-search-audit-b952172e/1` was independently
downloaded to Xin's Mac on Nov 9; all **six file SHA-256 hashes matched**. The audit
completed all 192 pairs in **516.007 seconds**, ending `2026-11-09T02:21:36.971780Z`:

- Migrated vs restored: **192/192** identical ranked IDs, membership, ordered text,
  score multisets and vector multisets. Repeat calls were stable in every store.
- Baseline vs migrated: ranked IDs/membership equal **186/192**; ordered text,
  text multisets and score multisets equal **191/192**; vector multisets equal 190/192.
  The one different-text case was at k=50, with 49/50 IDs retained. It needs private
  evidence review; do not dismiss it as merely a duplicate-ID or ordering change.
- **Five underfilled configurations in each store**, including repeats; the same
  configurations/counts across all three stores. No empty searches, 4,010 hits per
  store. This is not a newly observed D36-only regression; its cause is not diagnosed.

This establishes restore fidelity, not perfect baseline equivalence or security relevance.
Original per-ID vectors/documents remained unchanged; selected-result differences are
a separate observation. No ranking fix or default retrieval change was adopted.

Notebook Version **7**, `D36 verified handoff and audit - d7f7508`, saved with
Quick Save / Never save output; Kaggle shows **Successful**. A new top handoff note
points to the current restore guide and records the audit limits. Historical trial,
migration and recovery cells are preserved. **Do not Run All** or reuse the old
bulk-download recipe; use the current GitHub restore guide.
At approximately `2026-11-09T22:47Z`, the draft session was verified **off**, with
**zero active events**. The resumed editor session showed roughly 10–11 minutes of
T4 x2 allocation, with no model jobs executed in this follow-up. The earlier session's
final stop time was not observed: reconcile total allocation with Kaggle's usage display,
not just the 516-second audit runtime. No exact weekly GPU-hours total is claimed.

The **baseline seven-development-capture pipeline is built and reusable on Kaggle**:
cleaned envelopes → field-controlled text → token-bounded chunks → MiniLM embeddings →
capture-scoped Chroma retrieval. Fresh-host restore, checksum verification, stored-count
checks and the seven-dev search sweep passed. Qwen generation/evaluation integration and
human retrieval-quality acceptance are separate unfinished milestones.

- Code used: `2e01dc1533b6dbfe4e4786b3105460c0de07669e`.
  Remote `main` subsequently advanced through `4fdfb71` with timestamp-cleaner changes
  (D36, now settled), answer parsing/resolution and a starting-prompt proposal. The saved
  index is a verified baseline at the older SHA, not a validation of those newer changes.
  Restore with the named build commit/packages; assess new cleaning/index metadata
  compatibility in a separate versioned follow-up before switching the reference run.
- [Private index, version 1](https://www.kaggle.com/datasets/xindmia/attack-rag-dev-baseline-55b62da3/versions/1):
  100,090 events / 276,228 chunks; index ID `7c4ed16a166a2f1c`.
- [Private validation records, version 1](https://www.kaggle.com/datasets/xindmia/attack-rag-dev-validation-2e3d1994/versions/1):
  seven audits / 48 questions / 192 searches; downloaded evidence verified separately.
- Pin the index SDK handle to `xindmia/attack-rag-dev-baseline-55b62da3/1`.
  Latest/version 2 returned HTTP 404; use the known-good version, not the save marker.
- Xin reports sharing **the index** with Michael and Michel. This is user-reported access,
  not an independently verified permission check. Sharing of the separate validation
  Dataset has not been confirmed. No permission changes were made by the agent.
- **D6 still applies:** the index contains cleaned log evidence. Michel should review
  pooled status/methodology only, not index contents, retrieved evidence, private validation
  outputs or prompt tuning. Review whether he needs index access at all; technical access
  is not a change to the blinding policy. Michael can review evidence and integrate Qwen.
- Both interactive GPU sessions were stopped. This handoff accompanies the documentation publication;
  notebook Version #4's optional code-only save was still queued at its last check.

Shareable reading pack: [team update](TEAM_UPDATE_2026-11-08.md), this status file and
[retrieval improvement log](RETRIEVAL_IMPROVEMENT_LOG.md). The status and log contain pooled
engineering/experiment summaries; their linked raw-evidence artifacts are not for Michel.
For execution, use the new [restore-only quickstart](KAGGLE_RESTORE_QUICKSTART.md): exact
pins, per-recipient Secrets, isolated storage download, checksum/scope checks and one
reference search. Its consolidated cells are locally syntax-checked, based on the verified
migration sequence; recipient-side execution is still pending. No new GPU test was run
while preparing the guide.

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
| Tests | Passing | Kaggle rebuild setup on 2026-11-08: 145 passed, 1 existing expected failure for unfinished Qwen context formatting. |
| Kaggle migration | Build, private backup and fresh-host restore/search/validation passed Nov 8; GPU stopped | Commit `2e01dc1533b6dbfe4e4786b3105460c0de07669e`; 100,090 events / 276,228 parts; indexer 2,765.821 s. Private index Dataset `xindmia/attack-rag-dev-baseline-55b62da3/1`; all 2,169 index files matched SHA-256 in a fresh host. Seven audits / 192 searches and a five-hit query passed on the restored store. Private validation Dataset `xindmia/attack-rag-dev-validation-2e3d1994/1` also downloaded and verified. Do not use index latest/version 2 (HTTP 404). |
| Experimental service-field version | Built locally; not adopted | Seven scoped secondary indexes preserve baseline; four changed events / four new embeddings, 276,224 reused vectors. Counts/round-trip/smoke checks pass; actual Qwen token budget and retrieval impact not yet measured. |
| Retrieval-quality validation | Local E1–E8 comparisons complete; quality not accepted | Seven baselines: 48 questions / 192 scoped searches. Latest ten-arm run: 1,440 contexts, all 720 prior controls preserved. Parent-keyword regressions, source-diversity gains/losses and extra query cost recorded. Kaggle engineering sweep passed; human relevance/time review, retention-quality comparison and experimental quality reproduction on the shared Kaggle index remain pending. |
| Qwen + evaluation integration | Pending | Existing Qwen timing test is separate; full RAG generation, evidence formatting and comparison runner are unfinished. |
| Answer parsing and resolution (D8) | Drafted; synthetic tests only | `parse_answer_items` (JSON or `ID \| name` lines) and `eval/resolve.py` committed 2026-11-08; D8 adopted Mon 9 Nov unless Xin or Michael objects. Not yet run on real model output or the real ATT&CK bundle, and not wired into the pipelines or `eval/run.py`. See [ANSWER_PARSING](ANSWER_PARSING.md). |
| Evaluation question freeze | Requires confirmation | Michael reported spot check complete and committed its workbook. Do not infer that all corrections/decisions and the final frozen build are complete. |

The ingestion implementation and earlier status record were published together. This
documentation publication preserves subsequent team commits. Team cleaner
and field-policy inputs were pulled through 26c63ff. Local generated data/indexes stay ignored;
publishing code does not imply retrieval quality or attribution accuracy.

## Kaggle migration checkpoint — 2026-11-07

The following is a chronological audit trail, including failed attempts and intermediate
"pending" states. The current handoff above and final fresh-host acceptance below supersede
earlier pending statements; they are retained here for provenance, not as active blockers.

### Follow-up — 2026-11-08

Xin approved storing the index/evidence in a private Dataset owned by XinDMIA, with no
collaborators initially, and added/enabled `KAGGLE_API_TOKEN` in Kaggle Secrets. Only the
secret name/enabled state was inspected; its value was not displayed or copied into chat.
CPU authentication and a synthetic private upload/download test passed on November 8
under `xindmia` using the installed Kaggle client 2.0.2. Test Dataset:
`xindmia/attack-rag-storage-smoke-320b8c56`. Remote metadata reports `isPrivate: true`;
no collaborators were added. Only 58 bytes of synthetic text were uploaded, not logs,
embeddings or credentials. A download into a separate empty directory preserved the
nested path and matched the payload's SHA-256 checksum. Kaggle expanded the uploaded
ZIP into dataset files: restore logic must handle that layout rather than assume the
original ZIP filename remains. The initial ZIP-filename assertion failed; checking the
downloaded nested payload established the successful round trip. No GPU was used for
this storage test. This does not verify backup/restore of the real Chroma index or a
fresh-session Chroma query; those remain pending. The Dataset page independently showed
Private, XinDMIA as owner and no other collaborators. The CPU session was stopped after
the test; the tiny private Dataset is retained. This status file is a local update, not
yet a GitHub publication at that intermediate checkpoint.

Xin subsequently reported (and the account page confirmed) 27 h 30 min available of
30 h in Kaggle's weekly GPU quota and approved proceeding. Auto-review nevertheless
blocked the T4-selection action because the separate team-wide 20-hour ceiling has
not been reconciled. No GPU session or rebuild was started; the notebook remained
stopped. Obtain the team's used/remaining hours before retrying GPU allocation. Weekly
account availability must not be treated as the project's remaining allowance.

Xin explicitly confirmed afterward that the separate 20-hour ceiling no longer applies.
The budget blocker is therefore resolved; the approved rebuild may proceed within the
account's displayed weekly Kaggle quota. Continue recording full allocation time and
use only the seven development captures, unchanged baseline policy and private backup.

Rebuild attempt started November 8 around 14:21 UTC on T4 x2, with only GPU 0 exposed
to the pipeline. Operational wrapper `migration-rebuild-02` failed in preflight because
of a missing subprocess import, before cleaning/indexing. Its failure record is retained.
Corrected wrapper `migration-rebuild-03` began at 14:23:19 UTC, pinned to the same commit
and embedding snapshot; setup was running at the first monitor check. Automatic private
backup precedes validation, followed by downloaded-file checksums and a restored-index
query. These are intended stages, not completed results yet. No Qwen/test-set run is
authorized by this rebuild. Record the entire allocation, including the failed preflight.

### Successful rebuild / private round trip — 2026-11-08

Corrected worker completed at 15:16:14 UTC (started 14:23:19 UTC). Setup tests:
145 passed, 1 existing expected failure in 9.03 s. Indexer session: 2,765.821 s
(46.10 minutes), not the whole allocation. Index ID remains `7c4ed16a166a2f1c`;
100,090 events / 276,228 parts, seven dev captures only. Named commit, clean checkout,
embedding revision and baseline policy are unchanged.

Automatic backup was created immediately after indexing, before validation, as private
Dataset `xindmia/attack-rag-dev-baseline-55b62da3`. The uploaded ZIP was 557,489,554 bytes
and contained 2,169 index files plus backup metadata/checksums. Kaggle expanded the ZIP.
All 2,169 downloaded index files matched SHA-256 in `/kaggle/working/restored-dev-03/`;
remote metadata and the Dataset page confirmed private/XinDMIA ownership. No collaborators
were added. Seven-capture integrity validation completed: 48 questions / 192 searches.
`query_saved_index.py` reopened the downloaded store and returned five scoped hits with
the expected 276,228 stored records. These are engineering checks, not attribution accuracy.

Run records: `runs/migration-rebuild-03/` and `runs/dev-validation-03/`. A private Dataset
version-save API returned successfully with prior versions retained
(evidence-save exit 0 and completion marker verified), but its subsequent download is
unverified: latest/version-2 downloads returned HTTP 404 in the fresh host. Do not
treat the save marker as proof that those evidence files are retrievable. The build GPU session was then
stopped at approximately one hour shown in the notebook. A fresh restore-only session
is starting; its checks reject an old checkout/build directory, download the saved
Dataset again, verify checksums and prior validation records, and query without any
index build command. Fresh-session results remain pending. The old November 7
artifact-loss record below is historical.

Fresh-session restore follow-up: the host had neither the old checkout nor build index.
Setup succeeded, but the preinstalled Kaggle client 2.0.2 returned HTTP 404 from
`api.kaggle.com/v1/datasets.DatasetApiService/DownloadDataset` for latest/version 2,
despite working authentication/metadata and a `ready` status. An isolated Kaggle 2.2.5
package directory (not installed into the reference environment) also returned 404 for
version 2, but explicitly downloading **version 1** succeeded. All 2,169 saved index
files matched their SHA-256 checksums in this fresh host. This does not establish that
the client upgrade caused success; pinning the known-good version is the verified path.
Do not rely on latest/version 2. Source/environment/failed-attempt records are retained
under `runs/fresh-restore-04/` and `runs/fresh-restore-05/`; the isolated venv install
attempt failed at ensurepip, and the isolated `pip --target` install succeeded.

The reference (unchanged pinned-package) `query_saved_index.py` successfully opened the
freshly downloaded version-1 index. The final worker `runs/fresh-acceptance-07/` is
running the seven-dev integrity/search sweep again and will save validation evidence
in a separate private Dataset, avoiding dependence on the unavailable version update.
Acceptance/evidence-save results are pending at this checkpoint. No test capture or
Qwen generation was run. The fresh GPU allocation is still active.

### Fresh-host acceptance complete — 2026-11-08, 15:39:33 UTC

`fresh-acceptance-07` completed successfully in 186.3 seconds after the version-pinned
download/checksum stage. The unchanged reference environment opened the restored
version-1 index and verified 276,228 records / five scoped hits. Fresh seven-dev cleaning
and the integrity/search sweep completed: seven capture audits, 48 questions / 192
searches. This session did not execute an index builder. Evidence and run records were
saved in a **separate private Dataset** `xindmia/attack-rag-dev-validation-2e3d1994`,
version 1. Remote privacy was checked and the downloaded evidence files matched the
source files; worker exit 0 and `evidence_verified: true`. The archive's status snapshot
describes the validation-passed stage before upload; this later verification is recorded
here separately. No collaborators were added to either Dataset.

The GPU session was stopped after verification (approximately 18 minutes shown for the
fresh allocation). The earlier rebuild allocation displayed approximately one hour when
stopped. These are approximate whole-session times, not just the 46.10-minute indexer
measurement; preserve failures, setup, downloads, debugging and idle time in accounting.
Both allocations were T4 x2 with pipeline processes restricted to GPU 0. The separate
20-hour project ceiling was explicitly removed by Xin; weekly Kaggle quota still applies.

Migration engineering acceptance is complete for the **baseline seven-dev index**.
Remaining work at completion: appropriate Dataset access for Michael (subsequently reported
shared by Xin; recipient-side rerun still pending), repeatable compact runner/handoff,
human retrieval-quality acceptance, pending field/timestamp decisions, then Qwen/context
formatting integration and the evaluation freeze. The 59 held-out captures remain outside
this migration/tuning run. This is not an attribution-accuracy or production-readiness claim.
These documentation edits were initially local; they are included in the subsequent
documentation publication alongside the team update and improvement log.

An optional notebook Version #4 was submitted as **Quick Save**, with the advanced
option explicitly set to **Never save output when creating a Quick Save**. Kaggle's
version history showed it queued/starting at the last check; do not call that save
complete yet. It is a code checkpoint only, not either Dataset backup. No Run All was
requested, and the interactive GPU session remained stopped.

A fresh live preflight returned `Completed index folder exists: False` and
`Git checkout exists: False`. The notebook displayed a new approximately 15-minute GPU
session; the prior run's displayed cell outputs are historical, not proof the files remain.
The earlier artifact is not available in this session, and no persistent backup is verified.
The empty idle GPU session was stopped to prevent further quota use. No rebuild was
started. Reconcile prior allocation/idle time and confirm remaining team budget before
another GPU run. First test private authentication and a tiny private upload/restore on
CPU (now passed for synthetic data); then rebuild, validate and immediately back up automatically on success, without
waiting for another handoff. Do not reuse the historical validation as proof of a new build.

The November 7 record below documents what passed at that time, not current artifact
availability. The code-only Version #3 cannot restore its generated files.

Private notebook: `smichelhebert/attack-rag-trial`. Version #2, named
`CPU migration preflight - 2e01dc1`, successfully saved the CPU checkpoint and outputs.
The GPU host is a fresh machine; it re-cloned the same full SHA and reran setup/tests.
CPU environment: torch 2.10.0+cpu. GPU environment: torch 2.10.0+cu128; CUDA confirmed
exactly one visible Tesla T4 after setting `CUDA_VISIBLE_DEVICES=0` before model imports.

Kaggle allocates **T4 x2** in this account. Restricting the process to GPU 0 does not make
that a single-physical-GPU allocation. Record the entire allocation (startup, install,
downloads, build, validation, idle and save time), alongside the index script's own
single-device timing, in the shared team GPU-hour sheet. No Qwen generation was run.

Verified pilot index: `/kaggle/working/indexes/dev-sample/afb2a4c87b42aec4`.
It uses the unchanged `cleaned-expanded-v1` baseline, MiniLM snapshot
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384 dimensions and a 256-token chunk limit.
The baseline seven-development-capture build completed under
`/kaggle/working/indexes/dev/7c4ed16a166a2f1c`: writer exit 0, checkpoint complete,
100,090 events / 276,228 parts, 2,636.798 seconds (43.95 minutes) in the indexer's
session record. Run records are under
`/kaggle/working/runs/migration-gpu-01`. These generated paths are not GitHub artifacts.
Only the seven development captures are being cleaned/indexed; held-out test captures
are not opened for tuning. The secondary service-field variant remains separate and
not adopted. No field, timestamp or default retrieval policy changed during migration.

`validate_dev_retrieval.py` completed with exit 0: seven capture audits, 48 questions and
192 capture-filtered searches passed. All 100,090 event IDs and 276,228 parts reconcile;
31 sampled stored parts match regenerated text/metadata and fit the token limit. This is
an engineering/scope check, not exhaustive relevance validation or attribution accuracy.
At that time, evidence was in `runs/dev-validation-01/` in the live session; no raw evidence was
printed in the notebook. No Qwen generation or held-out evaluation was run.

Version #3 (`GPU dev baseline validated - 2e01dc1`) is a verified **code-only Quick Save**:
the output setting was `Never save output when creating a Quick Save`. It is not an index
backup. Auto-review blocked both saving evidence-bearing outputs in Michel's notebook
and packaging that evidence in the shared working area without established Xin-only
access, citing D6. Neither blocked action was executed; the attempted export cell remains
blank. Do not bypass these blocks. The earlier Version #2 CPU checkpoint saved outputs;
its access/review handling also needs team attention before the blinded author inspects it.

Earlier remaining gates (recorded before the November 8 completion above): reconcile the prior T4 x2 allocation, including handoff/idle
time, in the shared team GPU-hour sheet and confirm budget for rebuilding. Private
XinDMIA Dataset approval and synthetic upload/download checks are now complete. Rebuild
only the seven development captures, validate, save the whole completed index immediately,
then attach/copy it in a fresh session and pass `query_saved_index.py` without rebuilding.
At the November 7 handoff the GPU was still running without a verified persistent backup;
that artifact was unavailable by the November 8 preflight and the subsequent empty GPU
session was stopped. Version #3 saved code, not index files. This migration is not fully
accepted until the real index backup and restore pass.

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

## Next steps, in order — current handoff, 2026-11-08

1. **Recipient rerun and access check.** Michael confirms he can download index version 1,
   use the named code commit/matching reference packages, copy the store to writable storage
   and run a capture-scoped search without rebuilding. Confirm separate evidence-Dataset
   access if he needs it. Follow [restore-only quickstart](KAGGLE_RESTORE_QUICKSTART.md).
   Keep Michel on pooled documentation under D6.
2. **Compact rerun workflow.** Consolidate the migration/debug wrappers into a reviewed,
   versioned runner so the notebook remains a thin launcher. Record commit, Dataset version,
   model revision, device and full session time. Do not use Run All on the mixed trial notebook.
3. **Quality/field/time review.** Xin and Michael agree question-specific evidence checks,
   missing-field retention and authoritative timestamp handling. Structural checks/search
   completion are not relevance gold. New `main` already implements the proposed D36
   timestamp approach; reconcile its approval and cleaned/index metadata changes with
   the saved older baseline in a separate versioned check. Do not silently relabel the
   old index as rebuilt under the new cleaner, or assume all embeddings need recomputing.
4. **Qwen handoff.** Michael completes context/prompt formatting and answer parsing; check
   the actual Qwen tokenizer and full prompt budget. MiniLM's 256-token chunk bound and the
   exploratory 1,024/2,048/4,096 proxy caps are not Qwen's total input limit.
5. **Controlled development comparison.** Reproduce any proposed retrieval change on the
   shared Kaggle dev index with paired gains/losses, runtime and Qwen outcomes. Keep baseline
   and secondary field indexes separate; no experimental ranking is adopted globally.
6. **Freeze, then held-out evaluation.** Confirm team decisions before evaluating the 59 test
   captures. Do not use them to tune retrieval or prompts. Reported results come from Kaggle.

## Historical pre-migration plan — 2026-11-07

The remaining subsections preserve the earlier plan. Baseline migration/save/restore and
engineering checks are now complete; use the current handoff above for outstanding work.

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

### Earlier recommendation: migrate the baseline before further algorithm tuning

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
