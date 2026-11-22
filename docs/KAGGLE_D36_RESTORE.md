# Restore and search the accepted D36 development index

For Xin/Michael and their coding agents. **No rebuild, cleaning pass or Qwen needed.**
Michel uses pooled status documents only (D6); the index and query files contain log evidence.
Notebook editor access does not grant private Dataset access. Xin must separately invite
Michael to the new index Dataset; no collaborators were added by the migration scripts.

## Frozen handoff pins

| Item | Value |
| --- | --- |
| Private index SDK handle | `xindmia/attack-rag-dev-d36-index-opaque-6185aa61/1` |
| Index folder | `34e71f6f168516b1` |
| Index build commit | `2a33faeca84587b7a42d860dd79000a8473d7333` |
| Restore/query code | `d7f7508e9d2aa4fd22105d22c8d75e18871eacee` |
| Storage recovery acceptance code | `46ceb807f9a658b3f7484d71bed8dc52f37262f4` |
| Timestamp policy | `D36-option-A-v1` |
| Contents | 7 dev captures; 100,090 events; 276,228 parts; 384 dimensions |
| Embedder / revision | `sentence-transformers/all-MiniLM-L6-v2` / `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` |
| Checksum count | 2,174 unpacked index files |
| Private validation records | `xindmia/attack-rag-dev-d36-checks-opaque-c3d7461d/1` |

The index build and restore code pins are intentionally different: the later commits fix
backup transport and add read-only qualification, not a different cleaner, chunk formatter
or embedder. Preserve the older baseline `xindmia/attack-rag-dev-baseline-55b62da3/1`.
Do **not** use `xindmia/attack-rag-dev-d36-index-002b0fd2/1` for this handoff: its metadata
and file listing worked, but bulk download returned 403/404. Do not treat “ready” as proof.

## Before allocating GPU

Open [private index version 1](https://www.kaggle.com/datasets/xindmia/attack-rag-dev-d36-index-opaque-6185aa61/versions/1)
with your own account to confirm access. Enable your own repository-read token and Kaggle
token as Secrets. Default names below are `GITHUB_TOKEN` and `KAGGLE_API_TOKEN`; Xin used
`Github token` for the former. Never paste credential values into cells, chat or GitHub.

Use a fresh private notebook session with Internet on and T4 x2. Expose GPU 0 only before
any torch/model import. Do not Run All in the shared historical trial notebook. Run these
cells one at a time. Installation can be preflighted on CPU before allocating GPU, but a
new GPU host must repeat setup and restore. Weekly account quota still applies.

## 1. Secure clone and reference setup

```python
import base64, json, os, subprocess, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path
from kaggle_secrets import UserSecretsClient

COMMIT = "d7f7508e9d2aa4fd22105d22c8d75e18871eacee"
ALLOW_D36_COMMENT_COMPATIBILITY = False  # historical pin: exact source hashes
BUILD_COMMIT = "2a33faeca84587b7a42d860dd79000a8473d7333"
DATASET = "xindmia/attack-rag-dev-d36-index-opaque-6185aa61/1"
INDEX_ID = "34e71f6f168516b1"
GITHUB_SECRET_NAME = "GITHUB_TOKEN"  # Xin: "Github token"
os.environ["CUDA_VISIBLE_DEVICES"] = "0"
os.environ["EXPECTED_COMMIT"] = COMMIT
repo = Path("/kaggle/working/attack-rag-d36-recipient")
assert not repo.exists(), "Preserve existing checkout; inspect it or start a fresh session"
run = Path(tempfile.mkdtemp(prefix="d36-recipient-", dir="/kaggle/working"))
started = datetime.now(timezone.utc).isoformat()
t0 = time.monotonic()

def clone():
    token = UserSecretsClient().get_secret(GITHUB_SECRET_NAME).strip()
    header = base64.b64encode(("x-access-token:" + token).encode()).decode()
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
               GIT_CONFIG_VALUE_0="Authorization: Basic " + header)
    try:
        result = subprocess.run(
            ["git", "clone", "https://github.com/mia5150-attack-rag/attack-rag.git", str(repo)],
            env=env, capture_output=True, timeout=180)
        assert result.returncode == 0, "Clone failed; credential diagnostics withheld"
    finally:
        del token, header, env

clone()
subprocess.run(["git", "checkout", "--detach", COMMIT], cwd=repo,
               capture_output=True, check=True)
assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip() == COMMIT
assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True).strip()
with (run / "setup.log").open("w") as log:
    setup = subprocess.run(["bash", "scripts/setup_gpu_host.sh"], cwd=repo,
                           stdout=log, stderr=subprocess.STDOUT, timeout=900)
assert setup.returncode == 0, "Inspect private setup.log; do not continue"
for line in (run / "setup.log").read_text().splitlines():
    if "passed" in line:
        print(line)
storage = run / "storage-client-packages"
with (run / "storage-install.log").open("w") as log:
    installed = subprocess.run([sys.executable, "-m", "pip", "install",
        "--disable-pip-version-check", "--target", str(storage), "kaggle==2.2.5"],
        stdout=log, stderr=subprocess.STDOUT, timeout=600)
assert installed.returncode == 0
print("Pinned code and isolated storage client ready")
```

## 2. Download two named files, unpack and verify

This uses the **individual-file** API, not bulk Dataset download. The opaque container
prevents Kaggle from silently expanding/reparenting its ZIP contents on upload. The
committed unpacker checks the format, rejects traversal/overwrites/symlinks, and verifies
every unpacked file against the checksum table. Do not open Chroma before this passes.

```python
download = run / "download"

def download_private():
    token = UserSecretsClient().get_secret("KAGGLE_API_TOKEN").strip()
    env = dict(os.environ, KAGGLE_API_TOKEN=token, PYTHONPATH=str(storage))
    try:
        result = subprocess.run(
            [sys.executable, "scripts/run_kaggle_timestamp_migration.py",
             "--storage-op", "download-opaque", "--reference", DATASET,
             "--folder", str(download)], cwd=repo, env=env,
            capture_output=True, text=True, timeout=600)
        assert result.returncode == 0, "Private download failed; check access/token privately"
    finally:
        del token, env

download_private()
verify_code = r'''
import json, sys
from pathlib import Path
from scripts.run_kaggle_timestamp_migration import unpack_opaque, sha
from attack_rag.ingest.index_runtime import development_capture_ids
root, index_id, build_commit = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
assert unpack_opaque(root) == 2174
index = root / index_id
manifest = json.loads((index / 'manifest.json').read_text())
checkpoint = json.loads((index / 'checkpoint.json').read_text())
assert manifest['timestamp_policy'] == 'D36-option-A-v1'
assert manifest['runtime']['git_sha'] == build_commit
assert manifest['runtime']['runtime_platform'] == 'kaggle'
assert manifest['runtime']['git_dirty'] is False
assert manifest['revision'] == '1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
assert checkpoint['status'] == 'complete'
assert checkpoint['events'] == 100090 and checkpoint['committed_parts'] == 276228
assert checkpoint['dimensions'] == 384 and checkpoint['max_tokens'] == 256
assert set(checkpoint['captures']) == set(development_capture_ids(Path('data/eval/splits/split_v1.csv')))
if sys.argv[4] == 'True':
    from scripts.verify_d36_source_compatibility import verify_sources
    compatibility = verify_sources(manifest, Path.cwd())
    (root.parent / 'source-compatibility.json').write_text(json.dumps(compatibility, indent=2))
else:
    assert all(sha(Path(p)) == expected for p, expected in manifest['code'].items() if p.startswith('src/'))
print('PASS: 2174 checksums, build identity, source policy and seven-dev scope')
'''
subprocess.run([sys.executable, "-c", verify_code, str(download), INDEX_ID, BUILD_COMMIT,
                str(ALLOW_D36_COMMENT_COMPATIBILITY)],
               cwd=repo, check=True)
index = download / INDEX_ID
```

If rerun, the unpacker deliberately refuses to overwrite extracted files. Use a new
download folder or fresh session; do not bypass checksum or overwrite guards. Downloaded
contents are a container plus checksum JSON, not a ready Chroma directory until unpacked.

**Using the newer evaluation code:** the default historical pin above keeps exact source
checks. For the development evaluation, choose a full commit containing
`scripts/verify_d36_source_compatibility.py` and set `ALLOW_D36_COMMENT_COMPATIBILITY = True`
in cell 1. This verifies original manifest hashes against Git blobs at the original build,
then checks current source. Only `ingest/clean.py` may differ, and only if both executable
AST and code tokens match after removing comments/docstrings. Other index source must
remain byte-identical. The private receipt is `run/source-compatibility.json`. No checksum,
scope or count guard is disabled; neither the index nor its manifest is rewritten.
Missing build history or an executable change is a stop condition. Source compatibility
does not establish that newly prepared data matches the saved index; validate that separately.

## 3. Run one scoped search

```python
output = run / "query.json"
with (run / "query.log").open("w") as log:
    result = subprocess.run([sys.executable, "scripts/query_saved_index.py",
        "--index-dir", str(index), "--capture-id", "SDWIN-201018195009",
        "--query", "What techniques occurred on WORKSTATION5?", "--top-k", "5",
        "--device", "cuda:0", "--platform", "kaggle", "--output", str(output)],
        cwd=repo, stdout=log, stderr=subprocess.STDOUT, timeout=600)
assert result.returncode == 0, "Inspect private query.log; do not bypass guards"
query = json.loads(output.read_text())
assert query["status"] == "completed" and query["indexed_parts"] == 276228
assert len(query["results"]) == 5
session = {"commit": COMMIT, "index_build_commit": BUILD_COMMIT, "dataset": DATASET,
           "started_utc": started, "ended_utc": datetime.now(timezone.utc).isoformat(),
           "wall_seconds": time.monotonic()-t0, "allocation": "T4 x2; GPU 0 visible",
           "stored_parts": 276228, "hits": 5}
(run / "recipient-session.json").write_text(json.dumps(session, indent=2))
print("PASS: restored D36 index; five scoped hits; no rebuild or Qwen")
print("Private outputs:", run)
```

Keep result text private, retain run records as needed, log your allocation hours including
startup/idle/save time, and stop the GPU session. If saving notebook code, choose Quick
Save with outputs **Never**. A successful smoke search establishes operability, not answer
accuracy or relevance of every hit. These recipe cells use the verified recovery components;
independent recipient execution is still pending.
