# D36 timestamp migration on Kaggle

For Xin/Michael, not the blinded query author. This is a **new index variant**;
the accepted baseline remains `xindmia/attack-rag-dev-baseline-55b62da3/1`.
Read [TIMESTAMP_OFFSETS](TIMESTAMP_OFFSETS.md) for the policy and unresolved limits.
Read [PIPELINE_STATUS](PIPELINE_STATUS.md) for actual run acceptance and artifact IDs.

## Execution pin and prerequisites

- Accepted index build code: `2a33faeca84587b7a42d860dd79000a8473d7333`.
- Current runner/transport/qualification code: `d7f7508e9d2aa4fd22105d22c8d75e18871eacee`.
- For ordinary team use, prefer [restore and search](KAGGLE_D36_RESTORE.md), not this
  migration exercise. The saved index was restored/validated on Kaggle under `46ceb80`.
- Private notebook `smichelhebert/attack-rag-trial`; do **not** Run All. Older trial
  and debugging cells are historical. Only the new D36 launcher/monitor are needed.
- Internet on, T4 x2 allocation, `CUDA_VISIBLE_DEVICES=0` before torch imports.
- Per-account enabled Secrets: repository-read GitHub token and `KAGGLE_API_TOKEN`.
  Xin's repository Secret is named `Github token`; never copy token values to source.
- Weekly Kaggle quota still applies; the old separate 20-hour project limit was removed.
- New unique checkout/run paths: never clone over a teammate's or previous session's work.

## Launch from a verified checkout

Securely clone/check out the current runner SHA above, using the first-cell authentication pattern
in [KAGGLE_RESTORE_QUICKSTART](KAGGLE_RESTORE_QUICKSTART.md), with the new SHA and a new
checkout path such as `/kaggle/working/attack-rag-d36`. The clone must be clean.
Do not use a credential-bearing remote URL. Then run this operational wrapper:

```python
import os, subprocess, sys
from pathlib import Path
from kaggle_secrets import UserSecretsClient

COMMIT = "d7f7508e9d2aa4fd22105d22c8d75e18871eacee"
repo = Path("/kaggle/working/attack-rag-d36")
run = Path("/kaggle/working/runs/d36-migration-NEW")
os.environ["EXPECTED_COMMIT"] = COMMIT
os.environ["CUDA_VISIBLE_DEVICES"] = "0"
assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip() == COMMIT
assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True).strip()
assert not run.exists()

def start():
    token = UserSecretsClient().get_secret("KAGGLE_API_TOKEN").strip()
    env = dict(os.environ, MIGRATION_KAGGLE_TOKEN=token)
    try:
        with Path(str(run) + "-worker.log").open("w") as log:
            return subprocess.Popen(
                [sys.executable, "-u", "scripts/run_kaggle_timestamp_migration.py",
                 "--run-dir", str(run)], cwd=repo, env=env,
                stdout=log, stderr=subprocess.STDOUT)
    finally:
        del token, env

process = start()
print("Started pinned D36 migration; monitor private status.json")
```

The runner defaults to Xin's account for **new private Dataset ownership** (`--owner
xindmia`). Michael must explicitly select his own authenticated owner if creating his
own copy. Baseline download requires existing access; this script does not grant access.
It does not add Dataset collaborators or change notebook sharing.

## What the committed runner does

1. Install the pinned reference environment and pass its tests. Install storage-only
   Kaggle 2.2.5 into an isolated target directory/process, not the embedding environment.
2. Download baseline version 1 and verify 2,169 file checksums before opening Chroma.
3. Regenerate only the seven dev captures from committed archives and offset table.
4. Copy the baseline to a new identity-specific folder; regenerate every token part
   and require identical text/IDs/non-time metadata. Update timestamp metadata only,
   including deletion of old guessed times when the new canonical value is unresolved.
5. Verify all document vectors are unchanged, counts/scope match, and compare the
   same 48 query vectors on both stores at k=5/10/20/50. Report ranking differences.
6. Immediately save a **new private version-1 index Dataset** as an opaque container,
   download its two named files through the individual-file API, unpack/verify it,
   verify all checksums, then run seven-dev integrity/search validation and a scoped
   five-hit smoke query on that restored copy.
7. Save and verify a separate private checks Dataset. Index and check artifacts have
   different handles; record both. The index artifact includes the timestamp audit,
   per-run runtime manifest and baseline origin records.

Tokens are removed from the runner's environment before pip/model subprocesses.
Only isolated storage subprocesses receive the Kaggle credential. Raw SDK exceptions,
signed URLs and evidence are not printed into notebook output.

## Monitor and acceptance

```python
import json
print("Worker exit:", process.poll())
state = json.loads((run / "status.json").read_text())
for key in ("status", "stage", "elapsed_seconds", "events", "parts", "metadata_changes",
            "paired_searches", "index_id", "index_dataset", "index_checksum_files",
            "searches", "restored_hits", "checks_dataset", "checks_checksum_files", "error_type"):
    if key in state:
        print(key, state[key])
```

Completion requires worker exit 0, status completed, downloaded/checksummed new index,
7 audits / 48 queries / 192 searches, five scoped smoke hits, and verified checks backup.
Record differing paired ranks/scores honestly; this is not a relevance/accuracy score.
Check `timestamp_audit.json` privately for per-capture clock categories. No Qwen is run.
Count all GPU allocation time, not just model work. Stop the session after backup checks.
Save notebook **code only** (Quick Save, outputs Never); do not Save & Run All.

The full equivalence check is CPU-heavy even in the reference GPU session: it regenerates
token parts and reads every stored vector. Aggregate audit totals update after each
capture, not every batch. A large capture can therefore take several minutes with no
visible change in those totals. Do not rerun the launcher over an active job; inspect
child CPU usage and recent database-write times using read-only diagnostics if needed.

If any document or non-time metadata differs, migration stops: do not bypass the guard.
A reviewed full rebuild may then be needed. Preserve the failed run and old baseline.
If an upload is created but not yet downloadable, keep the session/run available until
its explicit version-1 download works. A creation response alone is not acceptance.

## Recorded transport repair

The original `2a33fae` full migration completed, but its bulk ZIP Dataset download
returned 403/404 despite private metadata, a file listing and “ready” status. The
individual-file endpoint worked. Recovery code `46ceb80` saved the unchanged store
as a header-marked `private-backup.bin` plus `backup-checksums.json`; the committed
unpacker verifies the archive and rejects traversal, symlinks and overwrites.
The saved copy passed all 2,174 hashes, seven dev audits, 192 searches and a five-hit
query. No second chunking/indexing pass or document embedding was performed.

The current runner uses this transport. The index still records its true build
commit `2a33fae`; the recovery and later diagnostic commits do not retroactively
change that identity. Newly rebuilding from the current runner creates a new identity.
