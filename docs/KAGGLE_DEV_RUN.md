# Seven-capture Kaggle build runbook

**Already have the saved index? Start with [restore-only quickstart](KAGGLE_RESTORE_QUICKSTART.md).**
It gives exact versions, credential-safe cells, checksum/search checks and expected results
without rebuilding. The build instructions below are not required for a recipient smoke test.

Prepared 2026-11-07 for D5, D19 and D20. The procedural examples below are the original
runbook; see [PIPELINE_STATUS](PIPELINE_STATUS.md) for the subsequently executed checks.
No test-capture indexing or Qwen generation is part of this migration.

## Verified artifact checkpoint — 2026-11-08

- Reference code commit: `2e01dc1533b6dbfe4e4786b3105460c0de07669e`.
  Later `main` commits include timestamp-cleaner and answer-parser work. They are not
  part of this saved index's validated configuration; do not substitute latest `main`
  during a reproduction or claim that this artifact validates the newer cleaner.
- Private index Dataset: `xindmia/attack-rag-dev-baseline-55b62da3`, **version 1**.
  Pin the SDK download handle to `xindmia/attack-rag-dev-baseline-55b62da3/1`.
  Latest/version 2 returned HTTP 404; do not rely on that version-save marker.
- The tested fresh-host download used official Kaggle client 2.2.5 installed into an
  isolated package directory with `pip --target`, without modifying the pinned RAG
  environment. This does not prove an upgrade was necessary: version pinning and client
  version changed together. Use a separate process/PYTHONPATH for storage operations;
  do not load its dependencies into the reference embedding/query process.
- Kaggle expands the uploaded ZIP. The downloaded root contains the index folder
  `7c4ed16a166a2f1c/`, `backup-checksums.json` and backup metadata, not necessarily
  the original ZIP file. All 2,169 index files passed SHA-256 checks in a fresh host.
- The unchanged reference query runner reopened this downloaded index, checked
  276,228 stored parts and returned five development-scoped hits. A fresh seven-dev
  validation sweep also completed 48 questions / 192 searches.
- Private validation/evidence Dataset: `xindmia/attack-rag-dev-validation-2e3d1994`,
  **version 1**. Its download was verified separately. Use this artifact for run/evidence
  records rather than the unavailable version-2 update to the index Dataset. The fresh
  acceptance worker completed at 15:39:33 UTC and the GPU session was stopped afterward.
- Datasets were initially XinDMIA-only. Xin subsequently reported sharing the index with
  Michael and Michel; recipient access still needs checking, and access to the separate
  validation Dataset is not confirmed. Notebook editor access does not grant Dataset
  access. D6 still applies: Michel should not inspect index/evidence contents.

The original November 7 "not yet tested" statements below describe the runbook's
pre-execution state, not the latest status. Keep the full GPU allocation record, including
setup, failed attempts, downloads and idle time, even though Xin subsequently removed
the separate 20-hour project ceiling. Weekly Kaggle account quota still applies.

## Before running

- Account verified; Michel has invited your username to private attack-rag-trial.
- Your own read-only repository token is stored/enabled in Kaggle Secrets as GITHUB_TOKEN.
- First session: accelerator None, Internet on. Clone/install/test on CPU before allocating a GPU.
- Obtain a full 40-character commit SHA containing the CLI changes described here. A named
  commit is mandatory; do not use a moving branch name for reported runs.
- Michel can review pooled status/manifests; Michael and Xin inspect evidence. Do not share
  raw-log output or prompt-tuning notes with Michel under D6.

## 1. Clone a fixed commit without putting credentials in the URL

Run in a fresh notebook session. The snippet reads the secret but never prints it, sends it
as a temporary Git HTTP header through the child-process environment, and keeps it out of
the remote URL/config and command arguments. It does not persist the header in Git config.
Do not enable shell tracing or dump environment variables.

```python
import base64
import os
import re
import subprocess
from pathlib import Path
from kaggle_secrets import UserSecretsClient

EXPECTED_COMMIT = "PASTE_FULL_40_CHARACTER_COMMIT_SHA"
if not re.fullmatch(r"[0-9a-f]{40}", EXPECTED_COMMIT):
    raise ValueError("Set EXPECTED_COMMIT to the full reviewed commit SHA")
os.environ["EXPECTED_COMMIT"] = EXPECTED_COMMIT
os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # set before importing torch
repo = Path("/kaggle/working/attack-rag")
if repo.exists():
    raise RuntimeError("Checkout already exists; inspect it rather than cloning over it")
token = UserSecretsClient().get_secret("GITHUB_TOKEN")
auth = base64.b64encode(("x-access-token:" + token).encode()).decode()
clone_env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1",
                 GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
                 GIT_CONFIG_VALUE_0="Authorization: Basic " + auth)
result = subprocess.run(
    ["git", "clone", "https://github.com/mia5150-attack-rag/attack-rag.git", str(repo)],
    env=clone_env, capture_output=True, text=True)
del token, auth, clone_env
if result.returncode:
    del result
    raise RuntimeError("Clone failed; check access/token expiry without sharing credential diagnostics")
del result
subprocess.run(["git", "-C", str(repo), "checkout", "--detach", EXPECTED_COMMIT], check=True)
actual = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
if actual != EXPECTED_COMMIT:
    raise RuntimeError("Commit verification failed")
print("Cloned verified commit:", actual)
```

The token may need organization approval or authorization. Resolve access with the repository
owner if cloning fails; do not paste the token or credential-bearing logs into chat.

## 2. Install and check in a CPU session

```python
%cd /kaggle/working/attack-rag
!bash scripts/setup_gpu_host.sh
!python scripts/index_cleaned_otrf.py --dev --device cuda:0 --platform kaggle --plan
```

The setup script installs the reference lock and runs tests; nvidia-smi may report no GPU in
this CPU session, which is expected. The plan command does not load a model, create an index
or read event files. Confirm it lists exactly seven IDs matching split_v1.csv.
If installation/tests fail, stop and fix the repo/environment before using GPU hours.

## 3. Small GPU timing, then the full development build

After CPU setup works, select T4. If the session resets, clone the same commit and install
again. CUDA_VISIBLE_DEVICES=0 must be set before torch is imported; restart the kernel if it
was previously imported with both GPUs visible. The indexer requires exactly one visible T4
for --platform kaggle, a clean Git checkout and matching EXPECTED_COMMIT. It never silently
falls back to CPU. Use --device cuda:0; no notebook/source edits are needed.

```python
%cd /kaggle/working/attack-rag
!python scripts/prepare_dev_captures.py --output-dir /kaggle/working/data/processed/otrf
!python scripts/index_cleaned_otrf.py --capture-id SDWIN-201018195009 --device cuda:0 --platform kaggle --input-dir /kaggle/working/data/processed/otrf --output-dir /kaggle/working/indexes/dev-sample
```

The preparation command calls Michael's existing cleaner once per development capture and
writes an aggregate cleaning_report_dev.json. It does not open held-out archive events or
gold labels. The timing sample uses the familiar trial capture, which is in development.
The local preparation check regenerated exactly 7 captures / 100,090 retained events; confirm
those counts on Kaggle too. This is a cleaning-input check, not a GPU build result.
The first model download may take time; the script resolves and records its snapshot revision.

Inspect the sample checkpoint/session manifest. Confirm complete, one T4, cuda:0, clean
commit, 384 dimensions and token bounds. Record both sample-build cost and full GPU-session
time. Review the cost before proceeding to the full seven-capture build:

```python
!python scripts/index_cleaned_otrf.py --dev --device cuda:0 --platform kaggle --input-dir /kaggle/working/data/processed/otrf --output-dir /kaggle/working/indexes/dev
```

This selects only the seven frozen development captures even if other cleaned files exist.
Kaggle reference builds reject test captures by default. The --allow-test-after-freeze override
is reserved for the later team-authorized test stage; a flag does not constitute a freeze decision.
Do not run --all now. Do not replace the sample with a held-out capture.

## 4. What to record and save

Each identity-specific index folder contains:

- manifest.json: full Git SHA/dirty status, platform, device, GPU, snapshot revision, input/code
  hashes, split hash, package versions and index settings.
- checkpoint.json: committed part count and build status. Only complete is a finished build.
- session_*.json: checkpoint ID, start/end, wall time and success/failure/abort status.
- provenance_*.json, chroma/, and the final retrieval_smoke.json.

The script's gpu_allocation_hours measures its own timed section on one GPU, not GPU utilization
or the whole notebook allocation. Log **all** time with a GPU allocated in the shared team sheet,
including install, downloads, debugging, failed runs and idle time. Add owner, date, commit,
GPU, task, duration, run/checkpoint ID and outcome. Abrupt session loss may leave a session file
marked running; preserve it and reconcile against Kaggle session times instead of deleting it.

Outputs go explicitly under /kaggle/working, outside the checkout. The index script does not
read paths.storage_root; its --input-dir/--output-dir flags control paths. The future evaluation
runner uses paths.storage_root separately. Saving a notebook's code alone is not an index backup.

## 5. Save a private Dataset and verify a restore

When the writer exits successfully, save the **entire completed identity-specific folder**,
including manifests/checkpoints, Chroma and provenance, as a private Kaggle Dataset. Check
available account storage and notebook output size before saving. Invite only the team; do
not make it public to work around quotas. Raw evidence/provenance remain off limits to the
query writer even when that account has technical access.

In a fresh session, attach that Dataset, copy its index folder from read-only /kaggle/input
into writable /kaggle/working, install matching package versions, and reopen the copied
Chroma store. Do not open it in place on read-only input and do not rerun a build command
merely to query it: the builder's original input files may not exist in the restored session.
Use `scripts/query_saved_index.py` to verify the restored folder without rebuilding. It uses
the saved model snapshot, requires matching recorded package versions, checks stored count
against the completed checkpoint, and blocks non-development query scopes. Example (replace
the index folder with its actual identity-specific path, not its parent):

```python
!python scripts/query_saved_index.py --index-dir /kaggle/working/restored-dev/INDEX_ID --capture-id SDWIN-201018195009 --query "What techniques occurred on WORKSTATION5?" --device cuda:0 --platform kaggle --output /kaggle/working/runs/dev-restore-smoke.json
```

The output path must be new for each run; existing results are never silently overwritten.
This prints counts only; evidence is saved privately. Off-platform fallback indexes require
--allow-off-platform-index and are marked in the output. Do not use that flag for a Kaggle-built index.

Verify stored part count, development-only capture membership and a scoped search after
restore before calling the shared index reusable. No GPU/session or Dataset restore has
been tested by the local checks that accompanied this runbook. Next after this migration:
validate retrieval on the seven captures, then implement generation—not test-set tuning.

## 6. Development validation after build/restore

Local preflight now completes seven-capture integrity checks and all 48 questions using
smaller capture-scoped diagnostic indexes (192 searches), plus fixed E1–E8 comparisons.
Those indexes have different ANN graphs from the shared dev index; candidate misses and
trade-offs remain. Do not treat local completion as Kaggle results or retrieval acceptance.

Migrate the baseline first. The newer experimental comparison/copy/field-variant runners
assume single-capture local indexes, private case/reference catalogs and repository-relative
cleaned paths. They are not drop-in shared-index Kaggle runners and lack the reference
platform guards of the baseline indexer/validator. Adapt and version them separately before
reported experiments; mount private references without exposing evidence to Michel (D6).

After the build (or the restore smoke in step 5), the pinned embedding snapshot is cached.
Keep/regenerate the seven cleaned inputs so hashes and sampled stored text can be checked.
Run the committed validator, replacing INDEX_ID and using a new output directory:

```python
!python scripts/validate_dev_retrieval.py --index-dir /kaggle/working/indexes/dev/INDEX_ID --input-dir /kaggle/working/data/processed/otrf --device cuda:0 --platform kaggle --output-dir /kaggle/working/runs/dev-validation-01
```

It checks the clean named commit/one-T4 runtime and requires a Kaggle-built index. It selects
the frozen seven dev captures and 48 main dev questions by default. Do not pass local audit
records for resumption on Kaggle. Outputs include progress summary and private evidence JSONL;
share pooled counts only with Michel. No labels are loaded and Qwen is not called. Runtime
options have local tests only; actual CUDA/Kaggle execution remains unverified. Script GPU
time is not the full notebook allocation: keep the shared GPU-hours sheet up to date.
