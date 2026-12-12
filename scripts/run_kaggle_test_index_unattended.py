"""Role in the study: runs the test-index build as one unattended Kaggle job: the build
(scripts/run_kaggle_test_index.py), the integrity check (scripts/validate_test_index_integrity.py), and a private
backup that is downloaded again and verified. This is the job whose duration the report gives for the index
(Appendix G.3, "Index"; D19 amendment of 2026-11-22). The build uses the embedding model, but no evaluation
question, technique label or generation model. It verifies the private backup after downloading and restoring it.

Foreground unattended Stage 1 build, integrity acceptance and private backup.

Run only from the dedicated owner-private Kaggle notebook via Save & Run All.
No historical trial cells, labels, evaluation queries or Qwen are executed.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from scripts.run_kaggle_timestamp_migration import package_opaque, unpack_opaque


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-commit', required=True)
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--scratch-dir', type=Path, required=True)
    args = parser.parse_args()
    root, scratch = args.run_dir.resolve(), args.scratch_dir.resolve()
    if not root.is_relative_to('/kaggle/working') or not scratch.is_relative_to('/tmp'):
        parser.error('Kaggle working and /tmp scratch paths required')
    if root.exists() or scratch.exists():
        parser.error('Preserve prior attempt; choose new directories')
    token = os.environ.pop('MIGRATION_KAGGLE_TOKEN', '').strip()
    if not token:
        parser.error('Private backup token required from Secrets')
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
    if sha != args.expected_commit or subprocess.check_output(['git', 'status', '--porcelain'], cwd=REPO, text=True).strip():
        parser.error('Exact clean commit required')
    root.mkdir()
    start = time.monotonic()
    state = {'status': 'running', 'stage': 'starting', 'commit': sha,
             'started_utc': datetime.now(timezone.utc).isoformat(), 'qwen_calls': 0,
             'evaluation_authorized': False, 'backup_verified': False}

    def record(stage, **fields):
        state.update(stage=stage, elapsed_seconds=round(time.monotonic()-start, 2), **fields)
        (root / 'status.json').write_text(json.dumps(state, indent=2))
        print('STAGE1', {k: state[k] for k in ('status', 'stage', 'elapsed_seconds', 'backup_verified')}, flush=True)

    def command(argv, stage, env=None, timeout=36000):
        record(stage)
        with (root / (stage + '.log')).open('w') as log:
            child = subprocess.Popen(argv, cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT)
            deadline = time.monotonic() + timeout
            while child.poll() is None:
                if time.monotonic() >= deadline:
                    child.terminate()
                    child.wait(timeout=30)
                    raise TimeoutError(stage)
                for cp in (root / 'build/indexes').glob('*/checkpoint.json'):
                    try:
                        c = json.loads(cp.read_text())
                        print('Indexed parts:', c.get('committed_parts'), 'checkpoint:', c.get('status'), flush=True)
                    except (OSError, json.JSONDecodeError):
                        pass
                print('Working free GiB:', round(shutil.disk_usage('/kaggle/working').free/1024**3, 2), flush=True)
                time.sleep(30)
            if child.returncode:
                raise RuntimeError(stage + ' failed; private log retained')

    try:
        # Isolated storage client. Never pass the credential to build/validation children.
        storage = Path('/tmp') / ('attack-rag-storage-' + uuid4().hex[:8])
        command([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check',
                 '--target', str(storage), 'kaggle==2.2.5'], 'storage-install', timeout=600)
        command([sys.executable, '-u', 'scripts/run_kaggle_test_index.py',
                 '--expected-commit', sha, '--run-dir', str(root / 'build'),
                 '--scratch-dir', str(scratch)], 'build')
        build = json.loads((root / 'build/status.json').read_text())
        if build['status'] != 'built_not_accepted':
            raise ValueError('Unexpected build status')
        index = root / 'build/indexes' / build['index_id']
        validate = [sys.executable, '-u', 'scripts/validate_test_index_integrity.py',
                    '--input-dir', build['processed_dir'], '--reports', str(root / 'build/cleaning-reports.json')]
        command(validate + ['--index-dir', str(index), '--output', str(root / 'integrity.json')], 'integrity', timeout=3600)
        receipt = json.loads((root / 'integrity.json').read_text())
        if receipt['status'] != 'completed' or len(receipt['captures']) != 59:
            raise ValueError('Engineering acceptance failed')
        record('accepted-awaiting-backup', events=build['events'], parts=build['parts'], index_id=build['index_id'])
        # Writers/validators have exited. Back up immutable index plus raw receipts;
        # scratch cleaned inputs are also retained for an independent restore check.
        receipts = scratch / 'receipts'
        receipts.mkdir()
        for directory in (root, root / 'build'):
            for p in list(directory.glob('*.json')) + list(directory.glob('*.log')):
                prefix = 'build-' if directory.name == 'build' else ''
                shutil.copy2(p, receipts / (prefix + p.name))
        upload = scratch / 'private-upload'
        record('package-private')
        hashes = package_opaque(upload, [(index, index.name), (receipts, 'receipts'),
                                         (Path(build['processed_dir']), 'processed/otrf')])
        ref = 'xindmia/attack-rag-test-stage1-' + uuid4().hex[:8]
        (upload / 'dataset-metadata.json').write_text(json.dumps({
            'id': ref, 'title': 'Attack RAG private test index Stage 1',
            'licenses': [{'name': 'other'}],
            'description': 'Private engineering-only 59-capture index and integrity receipts. No evaluation. No collaborators. Retain upstream terms; no additional license grant.'}))
        record('backup-upload', private_dataset=ref + '/1', backup_files=len(hashes))
        env = dict(os.environ, KAGGLE_API_TOKEN=token, PYTHONPATH=str(storage))
        helper = [sys.executable, 'scripts/run_kaggle_timestamp_migration.py']
        command(helper + ['--storage-op', 'create', '--reference', ref, '--folder', str(upload)],
                'backup-create', env=env, timeout=1800)
        restored = scratch / 'private-restored'
        command(helper + ['--storage-op', 'download-opaque', '--reference', ref + '/1', '--folder', str(restored)],
                'backup-download', env=env, timeout=1800)
        del env, token
        if unpack_opaque(restored) != len(hashes):
            raise ValueError('Backup checksum count mismatch')
        # Fresh process opens restored Chroma, rechecks IDs, documents and vectors.
        command(validate + ['--index-dir', str(restored / index.name), '--output', str(root / 'restored-integrity.json')],
                'restored-integrity', timeout=3600)
        if json.loads((root / 'restored-integrity.json').read_text())['status'] != 'completed':
            raise ValueError('Restored engineering acceptance failed')
        record('completed', status='completed', backup_verified=True,
               ended_utc=datetime.now(timezone.utc).isoformat())
        # Small final receipt is persisted in the owner-private notebook output.
        # The Dataset reference and every file checksum are included, no credentials.
        shutil.copy2(upload / 'backup-checksums.json', root / 'backup-checksums.json')
        print('STAGE1_SUCCESS', json.dumps({k: state[k] for k in
              ('status', 'index_id', 'events', 'parts', 'private_dataset', 'backup_files', 'backup_verified')}), flush=True)
    except BaseException as error:
        record(state['stage'], status='failed', error_type=type(error).__name__,
               ended_utc=datetime.now(timezone.utc).isoformat())
        raise


if __name__ == '__main__':
    main()
