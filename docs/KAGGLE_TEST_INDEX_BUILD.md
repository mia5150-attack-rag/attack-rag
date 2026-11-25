# Build and preserve the test capture index on Kaggle

## Accepted Stage 1 artifact — completion recorded 2026-11-24

The saved run completed successfully; the final log was downloaded and checked
Nov 23. **Do not rebuild to use this artifact.** Stage 2 evaluation permission
does not follow from engineering acceptance.

| Item | Value |
| --- | --- |
| Saved notebook | [Owner-private Version 1](https://www.kaggle.com/code/xindmia/attack-rag-test-index-unattended?scriptVersionId=372796342), `Stage 1 unattended build - 9ced661` |
| Execution pin | `9ced661efd19269c8bf107c97b636b4b09ca285d` |
| Index folder after unpack | `fa10450efb3ce959/` |
| Capture/event/part counts | 59 / 698,692 / 1,889,365 |
| Private Dataset exact version | `xindmia/attack-rag-test-stage1-43f3a349/1` |
| Transport | `private-backup.bin` plus `backup-checksums.json`; opaque container, not encryption |
| Files verified on Kaggle | 14,898 |
| Final signal | STAGE1_SUCCESS with status completed and backup_verified true |
| Saved-run duration | 23,338.1 seconds (6h 28m 58.1s), including setup/acceptance/backup/restore |

The downloaded container holds the index, `processed/otrf/` cleaned inputs and
`receipts/`. Source engineering reports include
`receipts/build-cleaning-reports.json`; the same-session final restore result is
also saved in the notebook output at
`test-stage1-unattended-01/restored-integrity.json`. The Dataset's packaged
receipts predate final download verification; the final notebook status/log
records that later result. Do not interpret the package-time running status as
failure or edit it retroactively to claim it had already finished.

### Recipient restore checks (no test questions)

1. Arrange private access with Xin; a Dataset reference does not grant access.
   Do not make the artifact public or give Michel evidence access (D6).
2. Clone the exact execution pin above and install its locked environment. Keep
   the checkout unchanged. Record actual package versions; mismatches fail closed.
3. In a fresh Kaggle session, download the exact `/1` version using the isolated
   storage helper and Secrets procedure below. Use separate scratch space for the
   container/restored store. `unpack_opaque` must verify all **14,898** hashes.
4. Warm the pinned MiniLM tokenizer/cache if needed, without opening questions.
   Run `scripts/validate_test_index_integrity.py` with the restored index folder,
   restored `processed/otrf` input directory, the restored cleaning report path
   above, and a **new** output receipt path. This is engineering acceptance only;
   do not use development query/smoke utilities or test relevance review.
5. Save the recipient's environment/integrity receipt privately. A new-host or
   teammate restore is **not yet recorded** by this handoff. Current acceptance
   is the successful same-host downloaded restore in a fresh process. The complete
   backup has not been independently downloaded/hashed on Xin's Mac.

Only after Stage 2 approval should held-out generation/scoring use this test
index. The upcoming development comparison still uses the seven-capture Dataset
`xindmia/attack-rag-dev-d36-index-opaque-6185aa61/1`.

Evidence for this completion record: owner-private saved-version log, downloaded
as `attack-rag-test-index-unattended.log`; SHA-256
`021dd10b53156a61d281d1820ef4c28b35b941f9152ae3cd62f092bc19204410`.
The raw log/artifacts remain private and are not committed to the repository.

## Unattended restart — use this execution mode

The Nov 22 interactive attempt reached 312,320 parts before an inactivity/session
interruption. Reconnecting produced a fresh host with no checkout, run folder,
scratch inputs or build-process variable. The count in the old output was stale;
no completed test artifact or resumable checkpoint was recovered. The empty
replacement GPU session was stopped. An executing interactive cell and an open
browser were not sufficient protection in that attempt.

Xin authorized restarting as a **dedicated owner-private notebook**, not by running
all cells in the shared mixed trial notebook. Use Save Version → Save & Run All,
which starts a separate top-to-bottom execution. Confirm the saved-version job
is running before closing the browser; local Mac uptime is not required for the
cloud computation. Kaggle quota/session limits still apply.

The notebook must clone a named clean commit, run setup_gpu_host.sh, then execute
`scripts/run_kaggle_test_index_unattended.py` in the foreground. Supply the GitHub
and private backup credentials from enabled Kaggle Secrets only. Pass
MIGRATION_KAGGLE_TOKEN privately to the wrapper; it removes the variable before
build/validation children and supplies it only to isolated storage children.

The wrapper calls the Stage 1 builder, then
`scripts/validate_test_index_integrity.py`: all 59 capture event-ID sets, source
hashes, cleaning/count reconciliation, provenance token limits, and deterministic
first/two/last-event samples of stored text/metadata/vector shape and normalization.
There are no evaluation queries, labels, relevance checks or Qwen calls. Integrity
sampling is not exhaustive text/vector verification or a retrieval-quality claim.
It saves the quiescent index, cleaned inputs and receipts into a **new private
xindmia Dataset**, downloads its exact version, checks every file hash and opens
the restored Chroma in another process for repeated engineering acceptance.

Only `STAGE1_SUCCESS` with `status=completed` and `backup_verified=true` means this
workflow passed. Build completion alone is insufficient. Preserve the owner-private
notebook output, including final status and checksums; do not attach it to the
shared trial notebook or add Michel as an evidence reader. A failure must remain a
failure, with its logs retained; do not rerun to obtain a preferred result.

Actual submission: owner-private `xindmia/attack-rag-test-index-unattended`,
Version 1 (`Stage 1 unattended build - 9ced661`), Save & Run All with T4 x2.
The saved-version viewer showed Running and log verified execution commit
`9ced661efd19269c8bf107c97b636b4b09ca285d`, with environment setup beginning.
No build/backup success is claimed yet. The notebook's interactive draft is off.
Record later acceptance/failure separately; no scheduled agent monitor is active.

## Current Stage 1 authorization — 2026-11-22

Xin explicitly authorized proceeding without waiting for Michael. No other
teammate approval is claimed. The D19 execution amendment and
`configs/index_freeze.json` now govern this engineering-only build. Evaluation
settings are not frozen; no test questions, Qwen generation or scoring are allowed.

Use a clean, named commit containing the receipt, locked dependencies and the
tested launcher. Confirm remaining GPU hours and disk capacity before launch:

```bash
CUDA_VISIBLE_DEVICES=0 EXPECTED_COMMIT=<full-build-commit> \
python scripts/run_kaggle_test_index.py \
  --expected-commit <full-build-commit> \
  --run-dir /kaggle/working/test-index-build-20261122-01 \
  --scratch-dir /tmp/attack-rag-test-index-20261122-01
```

The launcher verifies frozen file hashes, exact 59-test scope, cleaning reports
and checkpoint counts. It uses the pinned MiniLM on one T4, writes private logs,
and disables the final smoke query. The build receipt records the actual commit
and packages (the committed receipt cannot contain its own future commit hash).
Exit status `built_not_accepted` means the build finished, **not** that validation
and backup passed. Follow engineering acceptance and private backup below before
using the artifact. Resume interrupted indexing only with the original paths,
sources, code and environment; do not rerun the launcher over an existing run.

CPU preflight on Nov 22 found 19.50 GiB free in `/kaggle/working` but over 2,500
GiB on a different `/tmp` filesystem. Keep only the live index and small receipts
in working; stage cleaned inputs, backup containers and restored verification
copies in the named `/tmp` scratch folder. The launcher requires 18 GiB working
plus 35 GiB scratch on distinct filesystems (35 GiB if sharing a filesystem).
These are preflight estimates, not guarantees; the indexer also stops below 3 GiB
free while writing. Neither filesystem is durable storage: verified private
Dataset backup is still required. Preserve scratch paths for checkpoint resume.

The following original overall-freeze instructions are retained for history.
Their full-evaluation approval template and launch cells are **superseded for
this Stage 1 run**; do not fabricate those approvals or execute those cells.

## Historical overall-freeze procedure (superseded launch gate)

Xin prepares and runs this build after Xin and Michael freeze the development
configuration. It creates a separate index for the **59 test captures** using the
frozen cleaning, field, chunking and embedding rules. It does not replace the saved
seven-capture development index. SFT is out of scope.

**Status on 2026-11-22:** procedure prepared, not executed. Selection and planning can
be checked from the split now without opening held-out events. Cleaning, indexing,
test searches and evaluation wait for the freeze (D5, D19). The existing development
index is sufficient for the Qwen pilot and budget comparison.

## Prerequisites and freeze record

Complete the development run in [KAGGLE_EVAL_DEV_RUN.md](KAGGLE_EVAL_DEV_RUN.md).
Xin and Michael must record the selected evidence budget, answer cap, prompt version,
generation settings, retrieval method and candidate depth in the decision log. Record
the cleaning and chunk policies, MiniLM snapshot, timestamp-offset table and split
hashes. Do not remeasure offsets from held-out logs or choose settings from test scores.

Commit a freeze record at `configs/evaluation_freeze.json` with at least:

```json
{
  "status": "frozen",
  "approved_by": ["Xin", "Michael"],
  "approved_utc": "REPLACE_WITH_ACTUAL_APPROVAL_TIME",
  "evidence_token_budget": "REPLACE_WITH_SELECTED_INTEGER",
  "answer_cap": "REPLACE_WITH_SELECTED_INTEGER",
  "prompt_version": "REPLACE_WITH_FROZEN_VERSION",
  "retrieval_method": "REPLACE_WITH_FROZEN_METHOD",
  "candidate_depth": "REPLACE_WITH_FROZEN_INTEGER",
  "embedding_revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
}
```

This is a template, not an approval. Record model/quantization/seed, policy names and
file hashes alongside it. Choose the full clean commit containing the completed
record for the build. A changed frozen input requires explicit team review, not an
unrecorded override. The CLI flag `--allow-test-after-freeze` is an acknowledgement;
the existing indexer does not itself validate the freeze record.

## Prepare the environment and selection

Use a fresh private Kaggle session, the locked environment and one visible T4
(`CUDA_VISIBLE_DEVICES=0` before importing torch). Clone at the frozen full commit
and set `EXPECTED_COMMIT` to it, following the credential-safe setup instructions.
Use paths outside the checkout for processed data, index files and operational logs.
Check free disk capacity for raw inputs, cleaned inputs, the index, a backup container
and a freshly downloaded verification copy. Do not start a build that leaves room
only for the live index. Keep the development Dataset unchanged.

The following selection cell reads IDs and split assignments only. It may be run
before freeze; do not run the later cleaning/build cells then.

```python
import csv, json, os, subprocess, sys
from pathlib import Path

# Run from the named, clean repository checkout.
rows = list(csv.DictReader(Path("data/eval/splits/split_v1.csv").open(encoding="utf-8-sig")))
assert len(rows) == 66 and len({r["capture_id"] for r in rows}) == 66
assert {r["split"] for r in rows} == {"dev", "test"}
dev_ids = sorted(r["capture_id"] for r in rows if r["split"] == "dev")
test_ids = sorted(r["capture_id"] for r in rows if r["split"] == "test")
assert len(dev_ids) == 7 and len(test_ids) == 59
assert set(dev_ids).isdisjoint(test_ids)
plan = [sys.executable, "scripts/index_cleaned_otrf.py",
        "--device", "cuda:0", "--platform", "kaggle",
        "--revision", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"]
for capture in test_ids:
    plan += ["--capture-id", capture]
subprocess.run(plan + ["--plan"], check=True)  # no data or model opened
```

Do not use `--all`: that requests all 66 captures, not the 59-capture test-only index.

## Clean and index after freeze

Before these cells, verify the recorded approval with Michael, current commit,
clean tree, frozen policy hashes and GPU quota. The cells below are a build recipe,
not permission to proceed before those checks.

```python
freeze = json.loads(Path("configs/evaluation_freeze.json").read_text())
assert freeze["status"] == "frozen"
assert set(freeze["approved_by"]) == {"Xin", "Michael"}
assert isinstance(freeze["evidence_token_budget"], int) and freeze["evidence_token_budget"] > 0
assert isinstance(freeze["answer_cap"], int) and freeze["answer_cap"] > 0
assert freeze["embedding_revision"] == "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
assert subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == os.environ["EXPECTED_COMMIT"]
assert not subprocess.check_output(["git", "status", "--porcelain"], text=True).strip()

root = Path("/kaggle/working/test-index-build")
root.mkdir(exist_ok=False)  # preserve prior attempts; never overwrite them
cleaned = root / "processed" / "otrf"
cleaned.mkdir(parents=True)
cleaning_reports = {}
with (root / "cleaning.log").open("w") as log:
    for capture in test_ids:
        subprocess.run([sys.executable, "scripts/clean_otrf_data.py", "--capture-id", capture,
            "--output-dir", str(cleaned)], stdout=log, stderr=subprocess.STDOUT, check=True)
        # Each CLI call replaces cleaning_report.json; preserve every capture's report.
        report = json.loads((cleaned / "cleaning_report.json").read_text())
        assert report["captures_processed"] == 1
        assert set(report["per_capture"]) == {capture}
        assert report["per_capture"][capture]["reconciled"]
        cleaning_reports[capture] = report
        (root / "cleaning-reports.json").write_text(json.dumps(cleaning_reports, indent=2))
assert {p.stem for p in cleaned.glob("*.jsonl")} == set(test_ids)

with (root / "build.log").open("w") as log:
    subprocess.run(plan + ["--allow-test-after-freeze", "--input-dir", str(cleaned),
        "--output-dir", str(root / "indexes")], stdout=log, stderr=subprocess.STDOUT, check=True)
```

The cleaner verifies archive checksums using the committed manifest and applies the
existing D36 table. It takes one ID per call. Capture groups containing several
archives remain one capture (D28). The indexer accepts repeated IDs and maintains a
resumable checkpoint. Its final generic smoke search writes private evidence; do not
show the log or `retrieval_smoke.json` to Michel. Do not interpret that search as a
held-out score or tune from its output.

If interrupted, preserve the entire root and failed logs. Resume the index command
only with identical code, source paths, source bytes, packages and options. Changing
these can produce a different index identity instead of resuming. Across Kaggle
sessions restore the checkpoint first, to the same path, rather than starting over.

## Validate the completed index before evaluation

Use engineering checks only; do not choose a method by looking at held-out answers.

- Require exactly one completed checkpoint and the exact set of 59 test IDs, with
  zero development IDs. Reconcile its event total with the new cleaning reports;
  calculate the part count from this build rather than copying an old local count.
- Check Chroma's total against `committed_parts`; verify per-capture stored event-ID
  sets against cleaned source event keys. Check deterministic sampled regenerated
  part IDs, text, metadata and embedding-token limits for every capture.
- Record the named commit, clean-tree state, split hash, offset-table hash, cleaner
  and policy hashes, raw manifest hash, cleaned-input hashes, package versions,
  model revision, device, build time and whole-session allocation hours in a sidecar
  receipt. The existing index manifest does not include all cleaning/D36 provenance.
  Do not edit the completed index manifest to imply that it does.
- Keep input/output evidence private. Michel receives only approved pooled status.

`validate_dev_retrieval.py` and `query_saved_index.py` deliberately reject test
captures. Do not remove their guards or relabel the test split as development. A
test-scoped engineering validator implementing the checks above must be added and
tested for step 4; that validator is not supplied by this procedure. Reported held-out
question answering uses `run_eval.py --split test --allow-test` only after acceptance.

## Save and verify a private Kaggle Dataset

After the writer exits successfully, package the quiescent index, provenance receipt
and engineering checks with the existing `package_opaque` helper. Use a **new private
test-index Dataset**, not an update to the development Dataset. Read the Kaggle token
from Secrets only into the isolated storage child's environment; never paste it into
code, a URL, a command argument or GitHub. Keep Michel outside evidence access (D6).

Use the tested transport in [KAGGLE_D36_RESTORE.md](KAGGLE_D36_RESTORE.md): create
privately, download `private-backup.bin` and `backup-checksums.json` through the
individual-file API with an exact Dataset version, and unpack/check every file hash.
The test backup's file count comes from its own manifest, **not the development
index's 2,174**. Dataset status "ready" is not restore acceptance.

In a fresh Kaggle session, download and verify again, open the restored Chroma store,
and repeat test-scoped engineering acceptance. Save the Dataset/version, index ID,
commit and receipts in the handoff. Log GPU allocation and stop the session after
backups are verified. Dataset upload/restore and the new validator require execution
checks during step 4; they are not claimed complete by publishing this runbook.

## Handoff to the final evaluation

Xin supplies the accepted private Dataset/version and index path. Xin and Michael use
the frozen run configuration for the test conditions; budget or prompt tuning does
not continue. Preserve resumable outputs and score/compare them with the shared
scorer. Use the recorded test run rather than rerunning to select a better result.
Any implementation failure is logged and discussed separately from method changes.
