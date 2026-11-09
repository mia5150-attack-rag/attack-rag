# Restore the saved dev index on Kaggle — no rebuild

This guide preserves the **older baseline**. For the newer D36 timestamp-policy index,
use [KAGGLE_D36_RESTORE](KAGGLE_D36_RESTORE.md), which uses the verified opaque backup
and individual-file download route. Do not mix the two guides' code/index/checksum pins.

For **Michael/Xin and their coding agents**. Michel should use pooled status documents
only under D6: this index and the query output contain log evidence. Sharing Dataset
access does not change that rule.

This is the recipient smoke test, not the historical build runbook. Run the cells below
**one at a time in a fresh private Kaggle notebook**. Do not Run All in `attack-rag-trial`:
it contains old generation, build and debugging cells. Do not run an index builder,
regenerate cleaned logs, query test captures, or load Qwen for this check.

## Before starting

- Sign in to the account Xin invited to the private index Dataset. Open
  [index version 1](https://www.kaggle.com/datasets/xindmia/attack-rag-dev-baseline-55b62da3/versions/1)
  to confirm access. Notebook editor access alone is insufficient.
- Enable Internet and **GPU T4 x2**. The reference query guard requires one visible T4;
  the first cell exposes GPU 0 only. The whole allocation consumes weekly quota,
  including installation/download time. Stop it after the check.
- In Add-ons → Secrets, enable **your own** repository-read token and Kaggle API token
  for this notebook. Default names below: `GITHUB_TOKEN` and `KAGGLE_API_TOKEN`.
  Xin's GitHub secret was named `Github token`; change the *name* in cell 1 if yours
  differs. Do not copy Xin's credentials or paste token values into cells/chat/GitHub.
- First-time users can preflight installation on CPU before allocating GPU. Switching
  accelerator can replace the host: start this complete restore procedure again in the
  fresh GPU session rather than assuming CPU-session files survived.
- Read this guide from current documentation; the **execution checkout must be the older
  full SHA below**, not latest main. Later timestamp/parser changes are not covered by
  this index's acceptance run. The cells are operational wrappers; the query logic comes
  from the pinned repository script.

| Item | Exact value |
| --- | --- |
| Code commit | `2e01dc1533b6dbfe4e4786b3105460c0de07669e` |
| Index SDK handle | `xindmia/attack-rag-dev-baseline-55b62da3/1` |
| Index folder | `7c4ed16a166a2f1c` |
| Embedder | `sentence-transformers/all-MiniLM-L6-v2` |
| Model snapshot | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` |
| Expected contents | 7 dev captures; 100,090 events; 276,228 parts; 384 dimensions |
| Download checksums | 2,169 index files |

Do not substitute latest/version 2: it returned HTTP 404 during acceptance. Explicit
version 1 was restored successfully. The tested storage client was Kaggle 2.2.5 in a
separate package directory/process; do not upgrade the pinned RAG environment in place.

## 1. Configure and clone the exact code

This refuses to overwrite an existing checkout. If it stops for that reason, inspect
the session or use a fresh notebook session; do not delete unrelated files.

```python
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from kaggle_secrets import UserSecretsClient

COMMIT = "2e01dc1533b6dbfe4e4786b3105460c0de07669e"
DATASET = "xindmia/attack-rag-dev-baseline-55b62da3/1"
INDEX_ID = "7c4ed16a166a2f1c"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
GITHUB_SECRET_NAME = "GITHUB_TOKEN"  # Xin used "Github token"
os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # before any model/torch imports
os.environ["EXPECTED_COMMIT"] = COMMIT
repo = Path("/kaggle/working/attack-rag")
assert not repo.exists(), "Existing checkout: inspect it or start a fresh session"
run_dir = Path(tempfile.mkdtemp(prefix="dev-restore-", dir="/kaggle/working"))

def clone_private_repo():
    token = UserSecretsClient().get_secret(GITHUB_SECRET_NAME).strip()
    header = base64.b64encode(("x-access-token:" + token).encode()).decode()
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
               GIT_CONFIG_VALUE_0="Authorization: Basic " + header)
    try:
        result = subprocess.run(
            ["git", "clone", "https://github.com/mia5150-attack-rag/attack-rag.git", str(repo)],
            env=env, capture_output=True, timeout=180)
        if result.returncode:
            raise RuntimeError("Clone failed: check token/repository access; raw diagnostics withheld")
    finally:
        del token, header, env

clone_private_repo()
subprocess.run(["git", "checkout", "--detach", COMMIT], cwd=repo, check=True)
assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip() == COMMIT
assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True).strip()
print("Verified code:", COMMIT)
print("Private run directory:", run_dir)
```

## 2. Install the reference environment and isolated storage client

The setup script installs the pinned packages and runs tests; it does **not** build an
index or run Qwen. The isolated client is used only by a child process in the next cell.
Do not add its directory to the notebook's global `sys.path` or `PYTHONPATH`.

```python
setup_log = run_dir / "setup.log"
with setup_log.open("w") as log:
    setup = subprocess.run(["bash", "scripts/setup_gpu_host.sh"], cwd=repo,
                           stdout=log, stderr=subprocess.STDOUT, timeout=900)
assert setup.returncode == 0, "Setup failed: inspect private setup.log; do not continue"
for line in setup_log.read_text().splitlines():
    if "passed" in line and "xfailed" in line:
        print(line)

storage_packages = run_dir / "storage-client-packages"
with (run_dir / "storage-install.log").open("w") as log:
    install = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
         "--target", str(storage_packages), "kaggle==2.2.5"],
        stdout=log, stderr=subprocess.STDOUT, timeout=600)
assert install.returncode == 0, "Storage install failed: inspect private storage-install.log"
print("Setup complete; storage dependencies isolated")
```

At the acceptance run, setup reported **145 passed, 1 xfailed**. The expected failure is
unfinished Qwen context formatting at the pinned commit; it does not mark retrieval as
failed. Any unexpected failure should stop this procedure.

## 3. Download private index version 1

This uses the recipient's Kaggle token; it does not require the token to belong to Xin.
It does not create/update/share a Dataset. Errors print an HTTP status only, not headers,
tokens, signed download URLs or raw response bodies.

```python
download_dir = run_dir / "download"
download_code = r'''
import json
from pathlib import Path
import sys
from kaggle.api.kaggle_api_extended import KaggleApi

try:
    dataset, destination = sys.argv[1:]
    api = KaggleApi()
    api.authenticate()
    metadata_file = api.dataset_metadata(dataset.rsplit("/", 1)[0], destination + "-metadata")
    metadata = json.loads(Path(metadata_file).read_text())
    assert metadata.get("info", metadata)["isPrivate"] is True
    api.dataset_download_files(dataset, path=destination, quiet=True, unzip=True)
    print("Private version-1 download complete")
except Exception as error:
    response = getattr(error, "response", None)
    print("Storage request failed:", type(error).__name__,
          "HTTP", getattr(response, "status_code", None))
    sys.exit(1)
'''

def download_private_index():
    token = UserSecretsClient().get_secret("KAGGLE_API_TOKEN").strip()
    env = dict(os.environ, KAGGLE_API_TOKEN=token, PYTHONPATH=str(storage_packages))
    try:
        result = subprocess.run(
            [sys.executable, "-c", download_code, DATASET, str(download_dir)],
            env=env, capture_output=True, text=True, timeout=600)
        print(result.stdout.replace(token, "[redacted]"))
        if result.returncode:
            raise RuntimeError("Private download failed; see the status above. Do not rebuild as a workaround")
    finally:
        del token, env

download_private_index()
```

Kaggle expands the ZIP into folders. Expect `download/7c4ed16a166a2f1c/` and
`download/backup-checksums.json`, **not** a file named `dev-index.zip`. The download path
is already writable under `/kaggle/working`; do not open Chroma directly in read-only
`/kaggle/input`. If using an attached Dataset instead, first copy its entire index
folder to a new writable directory and apply the same checks below.

## 4. Verify files, metadata and dev scope before opening Chroma

Checksum verification must precede the query: opening a writable Chroma store may alter
its database files. A checksum mismatch means stop and investigate, not edit the manifest.

```python
import hashlib

def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

checksums = json.loads((download_dir / "backup-checksums.json").read_text())
assert len(checksums) == 2169
for relative, expected in checksums.items():
    path = (download_dir / relative).resolve()
    assert path.is_relative_to(download_dir.resolve()), "Invalid checksum path"
    assert path.is_file() and file_sha256(path) == expected, "Missing/changed backup file"

index_dir = download_dir / INDEX_ID
checkpoint = json.loads((index_dir / "checkpoint.json").read_text())
manifest = json.loads((index_dir / "manifest.json").read_text())
assert checkpoint["status"] == "complete"
assert checkpoint["events"] == 100090
assert checkpoint["committed_parts"] == 276228
assert checkpoint["dimensions"] == 384 and checkpoint["max_tokens"] == 256
assert manifest["runtime"]["git_sha"] == COMMIT
assert manifest["runtime"]["git_dirty"] is False
assert manifest["runtime"]["runtime_platform"] == "kaggle"
assert manifest["revision"] == MODEL_REVISION

import csv
with (repo / "data/eval/splits/split_v1.csv").open(encoding="utf-8-sig", newline="") as stream:
    dev_ids = {row["capture_id"] for row in csv.DictReader(stream) if row["split"] == "dev"}
assert len(dev_ids) == 7 and set(checkpoint["captures"]) == dev_ids
print("PASS: 2,169 file checksums; complete index; exact seven-dev scope and build identity")
```

This reads the split's IDs, not gold labels. It does not regenerate any source logs.

## 5. Run one capture-scoped search — no Qwen

Run the existing pinned query script from the repository directory. It checks matching
package versions, one visible T4, clean commit and stored Chroma count before searching.
The first query may download the small pinned MiniLM snapshot. No 7B model is needed.

```python
import uuid

output = run_dir / ("query-" + uuid.uuid4().hex[:8] + ".json")
with (run_dir / "query.log").open("w") as log:
    query = subprocess.run(
        [sys.executable, "scripts/query_saved_index.py",
         "--index-dir", str(index_dir),
         "--capture-id", "SDWIN-201018195009",
         "--query", "What techniques occurred on WORKSTATION5?",
         "--top-k", "5", "--device", "cuda:0", "--platform", "kaggle",
         "--output", str(output)],
        cwd=repo, stdout=log, stderr=subprocess.STDOUT, timeout=600)
assert query.returncode == 0, "Query failed: inspect private query.log; do not bypass guards"
result = json.loads(output.read_text())
assert result["status"] == "completed"
assert result["indexed_parts"] == 276228 and len(result["results"]) == 5
print("PASS: 276,228 stored chunks; five capture-scoped hits; no rebuild or Qwen run")
print("Private evidence file:", output)
```

**Success means:** the recipient restored a compatible store and performed a scoped
search. It does not establish that all five hits are relevant, provide the correct
ATT&CK answer, or prove improved model accuracy. Raw result text stays in the private
output file; do not print it into a notebook shared with Michel.

## Finish and hand back

- Michael sends Xin pooled results: account access confirmed, code SHA, Dataset version,
  checksum/count checks passed, hit count, GPU type, session start/end and any errors.
- Preserve the private output/logs through an approved private backup before ending the
  session if the team needs the evidence. Code-only notebook saving is not file backup.
- **Stop the GPU session**, then confirm it shows stopped/off. Record the whole allocation,
  not just the query duration. No need to rerun the 46-minute build for this check.
- Optional full dev validation is a separate step in [KAGGLE_DEV_RUN](KAGGLE_DEV_RUN.md),
  using the pinned cleaner and seven development captures only. It is not needed for the
  recipient smoke test above. Qwen generation is a later integration task.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Dataset page inaccessible, HTTP 401/403 | Confirm the invited account and its own enabled Kaggle token. Ask Xin to check Dataset sharing; do not make it public or use another person's token. |
| HTTP 404 | Confirm the exact `/1` SDK handle and Dataset access. Latest/version 2 failed previously. Do not rebuild to mask a download failure. |
| Secret not found | Check the enabled secret's exact name. `Github token` and `GITHUB_TOKEN` are different names; values belong in Secrets only. |
| Git clone denied | Check repository membership, token expiry/read permissions and any organization approval. Resolve with the owner; do not widen token permissions blindly or paste raw auth diagnostics. |
| Old checkout/files exist | Inspect them or start a fresh session. Do not overwrite/delete another run automatically. |
| File/checksum/count/model/commit mismatch | Stop. Confirm version 1 and the exact index folder; use a new restore directory. Never patch the manifest or disable checks. |
| Package mismatch | Use the reference setup at the pinned commit. Keep the storage client's PYTHONPATH in its child process only. Do not bypass checks with an off-platform flag. |
| CUDA unavailable / two GPUs visible | Select T4 and set CUDA_VISIBLE_DEVICES=0 before imports; use a fresh session if needed. Switching accelerator may erase files, so rerun this restore guide from cell 1. |
| Query output already exists | Use a new output filename; preserve previous results. The example generates a fresh name. |
| Search works but evidence seems poor | Separate quality review from engineering acceptance. Michael/Xin inspect privately; do not tune against the 59 test captures. |

The operational download/check/query sequence above is based on the successful November 8
fresh-host run. These consolidated cells were syntax-checked locally; they have not yet
been rerun end-to-end by a recipient as this exact notebook sequence. Recipient access and
environment setup must still be confirmed. No new GPU run is implied by publishing this guide.
