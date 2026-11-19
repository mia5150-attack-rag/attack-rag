"""Role in the study: Kaggle operations for the development index (D19, D36). It runs the time-correction
migration on Kaggle at a fixed commit, backs the index up, restores it and checks it.

Pinned Kaggle D36 runner: separate dev index, private backup, restore and checks.

Launch from a clean pinned checkout; pass MIGRATION_KAGGLE_TOKEN via the child
environment, never CLI arguments. This script removes it before setup/model jobs.
Does not publish outputs into the shared notebook or change Dataset collaborators.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4
import zipfile

BASELINE = 'xindmia/attack-rag-dev-baseline-55b62da3/1'
BASELINE_ID = '7c4ed16a166a2f1c'
OPAQUE_NAME = 'private-backup.bin'
OPAQUE_HEADER = b'ATTACK-RAG-PRIVATE-BACKUP-V1\n'


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8*1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def verify_backup(folder, expected_count=None):
    hashes = json.loads((folder / 'backup-checksums.json').read_text())
    if not hashes or (expected_count is not None and len(hashes) != expected_count):
        raise ValueError('Unexpected backup checksum count')
    for relative, expected in hashes.items():
        path = (folder / relative).resolve()
        if not path.is_relative_to(folder.resolve()) or not path.is_file() or sha(path) != expected:
            raise ValueError('Backup checksum/path mismatch')
    return len(hashes)


def package(folder, inputs):
    """Package only explicitly selected quiescent folders, with per-file hashes."""
    folder.mkdir(parents=True, exist_ok=False)
    hashes = {}
    with zipfile.ZipFile(folder / 'private-artifact.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for root, name in inputs:
            for path in sorted(root.rglob('*')):
                if path.is_file():
                    relative = str(Path(name) / path.relative_to(root))
                    if relative in hashes:
                        raise ValueError('Duplicate artifact path')
                    hashes[relative] = sha(path)
                    archive.write(path, relative)
    (folder / 'backup-checksums.json').write_text(json.dumps(hashes, indent=2) + '\n')
    return hashes


def package_opaque(folder, inputs):
    """Opaque container avoids server-side ZIP expansion; download two named files."""
    folder.mkdir(parents=True, exist_ok=False)
    container = folder / OPAQUE_NAME
    container.write_bytes(OPAQUE_HEADER)
    hashes = {}
    with zipfile.ZipFile(container, 'a', zipfile.ZIP_DEFLATED) as archive:
        for root, name in inputs:
            for path in sorted(root.rglob('*')):
                if path.is_file():
                    relative = str(Path(name) / path.relative_to(root))
                    if relative in hashes:
                        raise ValueError('Duplicate artifact path')
                    hashes[relative] = sha(path)
                    archive.write(path, relative)
    (folder / 'backup-checksums.json').write_text(json.dumps(hashes, indent=2) + '\n')
    return hashes


def unpack_opaque(folder):
    container = folder / OPAQUE_NAME
    with container.open('rb') as stream:
        if stream.read(len(OPAQUE_HEADER)) != OPAQUE_HEADER:
            raise ValueError('Unrecognised private backup format')
    with zipfile.ZipFile(container) as archive:
        for entry in archive.infolist():
            target = (folder / entry.filename).resolve()
            if (not target.is_relative_to(folder.resolve()) or target.exists() or
                    (entry.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError('Unsafe/overwriting archive entry')
        archive.extractall(folder)
    return verify_backup(folder)


def storage_operation(operation, reference, folder):
    """Only called in the isolated storage process, never the RAG environment."""
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi(); api.authenticate()
    if operation == 'create':
        if api.get_config_value('username').lower() != reference.split('/')[0].lower():
            raise ValueError('Private upload owner differs from the authenticated account')
        response = api.dataset_create_new(str(folder), public=False, quiet=True, convert_to_csv=False)
        if getattr(response, 'error', None):
            raise RuntimeError('Private Dataset creation returned an error')
    else:
        for attempt in range(18):
            try:
                metadata_path = api.dataset_metadata(reference.rsplit('/', 1)[0], str(folder) + '-metadata')
                metadata = json.loads(Path(metadata_path).read_text())
                if metadata.get('info', metadata)['isPrivate'] is not True:
                    raise ValueError('Dataset is not private')
                if operation == 'download-opaque':
                    folder.mkdir(parents=True, exist_ok=True)
                    for name in ('backup-checksums.json', OPAQUE_NAME):
                        api.dataset_download_file(reference, name, path=str(folder), quiet=True)
                else:
                    api.dataset_download_files(reference, path=str(folder), quiet=True, unzip=True)
                break
            except Exception as error:
                code = getattr(getattr(error, 'response', None), 'status_code', None)
                own_opaque = (operation == 'download-opaque' and
                              api.get_config_value('username').lower() == reference.split('/')[0].lower())
                # Bounded read-only retries for our own newly uploaded private files;
                # no credential/permission changes, and 401 is always fatal.
                if isinstance(error, ValueError) or code == 401 or (code == 403 and not own_opaque) or attempt == 17:
                    raise
                time.sleep(10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path)
    parser.add_argument('--owner', default='xindmia')
    parser.add_argument('--storage-op', choices=('create', 'download', 'download-opaque'), help=argparse.SUPPRESS)
    parser.add_argument('--reference', help=argparse.SUPPRESS)
    parser.add_argument('--folder', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError('Do not use Python -O')
    if args.storage_op:
        try:
            storage_operation(args.storage_op, args.reference, args.folder)
        except Exception as error:
            # SDK exceptions can contain signed URLs. Never print the exception itself.
            print('Storage failure:', type(error).__name__, 'HTTP',
                  getattr(getattr(error, 'response', None), 'status_code', None), flush=True)
            return 1
        return 0
    token = os.environ.pop('MIGRATION_KAGGLE_TOKEN')
    os.environ.pop('KAGGLE_API_TOKEN', None)
    run = args.run_dir.resolve()
    if not run.is_relative_to(Path('/kaggle/working')):
        raise ValueError('Use a private run directory under /kaggle/working')
    run.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    state = {'status': 'running', 'stage': 'preflight', 'commit': commit,
             'started_utc': datetime.now(timezone.utc).isoformat(), 'baseline_dataset': BASELINE,
             'timestamp_policy': 'D36-option-A-v1', 'allocation': 'T4 x2; GPU 0 visible',
             'note': 'Account for startup, setup, idle, storage and save time as well as this runner.'}

    def record(stage, **fields):
        state.update(stage=stage, elapsed_seconds=round(time.monotonic()-started, 2), **fields)
        (run / 'status.json').write_text(json.dumps(state, indent=2) + '\n')
        print('D36_STAGE', stage, flush=True)

    def command(argv, name, timeout=1800, env=None):
        record(name)
        with (run / (name + '.log')).open('w') as log:
            result = subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT,
                                    timeout=timeout, env=env)
        if result.returncode:
            raise RuntimeError(name + ' failed; inspect private log')

    storage_packages = run / 'storage-client-packages'

    def storage(operation, ref, folder, name):
        env = dict(os.environ, KAGGLE_API_TOKEN=token, PYTHONPATH=str(storage_packages))
        try:
            command([sys.executable, str(Path(__file__).resolve()), '--storage-op', operation,
                     '--reference', ref, '--folder', str(folder)], name, env=env)
        finally:
            del env

    def save_private(inputs, label):
        upload = run / ('upload-' + label)
        hashes = package_opaque(upload, inputs)
        reference = args.owner + '/attack-rag-dev-d36-' + label + '-' + uuid4().hex[:8]
        metadata = {'id': reference, 'title': 'Attack RAG D36 dev ' + label,
                    'licenses': [{'name': 'other'}],
                    'description': 'Private seven-dev-capture D36 artifact at commit ' + commit +
                    '. Log evidence: not for blinded query author. No additional license grant; retain source terms. No collaborators initially.'}
        (upload / 'dataset-metadata.json').write_text(json.dumps(metadata))
        record('save-private-' + label, **{label + '_dataset': reference + '/1'})
        storage('create', reference, upload, 'create-private-' + label)
        restored = run / ('restored-' + label)
        storage('download-opaque', reference + '/1', restored, 'restore-private-' + label)
        if unpack_opaque(restored) != len(hashes):
            raise ValueError('Restored file count differs')
        record('verified-private-' + label, **{label + '_checksum_files': len(hashes)})
        return restored

    try:
        record('preflight')
        if os.environ.get('EXPECTED_COMMIT') != commit:
            raise ValueError('EXPECTED_COMMIT must be the full current commit')
        if subprocess.check_output(['git', 'status', '--porcelain'], text=True).strip():
            raise ValueError('Execution checkout must be clean')
        if os.environ.get('CUDA_VISIBLE_DEVICES') != '0':
            raise ValueError('Expose GPU 0 only before any torch imports')
        command(['bash', 'scripts/setup_gpu_host.sh'], 'setup', timeout=900)
        for line in (run / 'setup.log').read_text().splitlines():
            if 'passed' in line and 'xfailed' in line:
                print('D36_TESTS', line, flush=True)
        command([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check',
                 '--target', str(storage_packages), 'kaggle==2.2.5'], 'storage-install', timeout=600)
        baseline = run / 'baseline'
        storage('download', BASELINE, baseline, 'download-baseline-v1')
        verify_backup(baseline, 2169)
        cleaned = run / 'cleaned-dev'
        command([sys.executable, 'scripts/prepare_dev_captures.py', '--output-dir', str(cleaned)], 'clean-seven-dev')
        output_root = run / 'indexes'
        command([sys.executable, 'scripts/migrate_timestamp_index.py', '--source-index', str(baseline / BASELINE_ID),
                 '--input-dir', str(cleaned), '--output-root', str(output_root), '--device', 'cuda:0',
                 '--platform', 'kaggle', '--verify-searches'], 'migrate-timestamps', timeout=3600)
        indexes = list(output_root.iterdir())
        if len(indexes) != 1:
            raise ValueError('Expected exactly one new index')
        index = indexes[0]
        audit = json.loads((index / 'timestamp_audit.json').read_text())
        if audit['status'] != 'complete' or audit['parts'] != 276228 or audit['events'] != 100090:
            raise ValueError('Unexpected migration audit')
        record('migration-passed', index_id=index.name, events=audit['events'], parts=audit['parts'],
               metadata_changes=audit['metadata_changes'], paired_searches=audit.get('paired_searches'),
               document_embeddings_computed=0)
        # Persist immediately: the migration process has exited, so Chroma is quiescent.
        restored = save_private([(index, index.name)], 'index')
        restored_index = restored / index.name
        validation = run / 'validation'
        command([sys.executable, 'scripts/validate_dev_retrieval.py', '--index-dir', str(restored_index),
                 '--input-dir', str(cleaned), '--device', 'cuda:0', '--platform', 'kaggle',
                 '--output-dir', str(validation)], 'validate-restored-index')
        summary = json.loads((validation / 'summary.json').read_text())
        if (summary['status'] != 'completed' or len(summary['captures']) != 7 or
                len(summary['queries']) != 48 or sum(len(q['results']) for q in summary['queries']) != 192):
            raise ValueError('Development validation did not complete')
        smoke = run / 'smoke'; smoke.mkdir()
        command([sys.executable, 'scripts/query_saved_index.py', '--index-dir', str(restored_index),
                 '--capture-id', 'SDWIN-201018195009', '--query', 'What techniques occurred on WORKSTATION5?',
                 '--device', 'cuda:0', '--platform', 'kaggle', '--output', str(smoke / 'query.json')], 'query-restored-index')
        result = json.loads((smoke / 'query.json').read_text())
        if result['status'] != 'completed' or len(result['results']) != 5 or result['indexed_parts'] != 276228:
            raise ValueError('Restored query did not pass')
        record('validation-passed', capture_audits=7, queries=48, searches=192, restored_hits=5)
        receipts = run / 'receipts'; receipts.mkdir()
        (receipts / 'run-status-before-final-backup.json').write_text(json.dumps(state, indent=2))
        for name in ('setup', 'migrate-timestamps', 'validate-restored-index', 'query-restored-index'):
            (receipts / (name + '.log')).write_bytes((run / (name + '.log')).read_bytes())
        save_private([(validation, 'validation'), (smoke, 'smoke'), (receipts, 'receipts')], 'checks')
        record('completed', status='completed', ended_utc=datetime.now(timezone.utc).isoformat(),
               runner_gpu_allocation_hours=(time.monotonic()-started)/3600)
        print('D36_COMPLETE', json.dumps(state, sort_keys=True), flush=True)
    except BaseException as error:
        record(state['stage'], status='failed', error_type=type(error).__name__)
        print('D36_FAILED', state['stage'], type(error).__name__, flush=True)
        return 1
    finally:
        del token
    return 0


if __name__ == '__main__':
    sys.exit(main())
