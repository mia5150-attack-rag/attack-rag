"""Role in the study: Kaggle operations for the development index (D19). It saves the index built with the
corrected times as a private dataset and verifies the saved copy.

Persist the completed D36 store using individual-file downloads, then qualify it.

No re-indexing, re-embedding, permission changes or test captures. Requires a clean
named Kaggle checkout, the preserved completed migration and a Secret in child env.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

from run_kaggle_timestamp_migration import package_opaque, unpack_opaque


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--migration-run', type=Path, required=True)
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--owner', default='xindmia')
    args = parser.parse_args()
    token = os.environ.pop('MIGRATION_KAGGLE_TOKEN')
    os.environ.pop('KAGGLE_API_TOKEN', None)
    args.run_dir.mkdir(parents=True, exist_ok=False)
    from attack_rag.ingest.index_runtime import git_state, validate_runtime
    import torch
    runtime = validate_runtime('cuda:0', 'kaggle', torch, git_state(), os.environ.get('EXPECTED_COMMIT'))
    original_state = json.loads((args.migration_run / 'status.json').read_text())
    index = args.migration_run / 'indexes' / original_state['index_id']
    audit = json.loads((index / 'timestamp_audit.json').read_text())
    if (audit['status'] != 'complete' or not audit['all_documents_identical'] or not audit['all_vectors_identical']
            or audit['parts'] != 276228 or audit['events'] != 100090):
        raise ValueError('Require the completed, fully verified D36 migration')
    state = {**runtime, 'status': 'running', 'stage': 'preflight',
             'started_utc': datetime.now(timezone.utc).isoformat(), 'index_id': index.name,
             'index_build_commit': original_state['commit'], 'events': audit['events'], 'parts': audit['parts'],
             'paired_searches': audit['paired_searches'], 'metadata_changes': audit['metadata_changes'],
             'previous_bulk_download_dataset_not_accepted': original_state['index_dataset'],
             'storage_method': 'private opaque container; official individual-file downloads; exact version 1'}
    started = time.monotonic()

    def record(stage, **fields):
        state.update(stage=stage, elapsed_seconds=round(time.monotonic()-started, 2), **fields)
        (args.run_dir / 'status.json').write_text(json.dumps(state, indent=2) + '\n')
        print('D36_RECOVERY_STAGE', stage, flush=True)

    def command(argv, name, env=None, timeout=900):
        record(name)
        with (args.run_dir / (name + '.log')).open('w') as log:
            result = subprocess.run(argv, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
        if result.returncode:
            raise RuntimeError(name + ' failed')

    def save_private(inputs, label):
        upload = args.run_dir / ('upload-' + label)
        hashes = package_opaque(upload, inputs)
        ref = args.owner + '/attack-rag-dev-d36-' + label + '-opaque-' + uuid4().hex[:8]
        (upload / 'dataset-metadata.json').write_text(json.dumps({
            'id': ref, 'title': 'Attack RAG private D36 ' + label,
            'licenses': [{'name': 'other'}], 'description':
            'Private seven-dev D36 opaque backup. Individual-file restore; no additional license grant; retain source terms. No collaborators; not for blinded query author.'}))
        record('save-' + label, **{label + '_dataset': ref + '/1'})
        env = dict(os.environ, KAGGLE_API_TOKEN=token,
                   PYTHONPATH=str(args.migration_run / 'storage-client-packages'))
        helper = str(Path(__file__).with_name('run_kaggle_timestamp_migration.py').resolve())
        restored = args.run_dir / ('restored-' + label)
        try:
            for operation, reference, folder in (('create', ref, upload), ('download-opaque', ref + '/1', restored)):
                command([sys.executable, helper, '--storage-op', operation, '--reference', reference,
                         '--folder', str(folder)], operation + '-' + label, env=env)
        finally:
            del env
        if unpack_opaque(restored) != len(hashes):
            raise ValueError('Restored checksum count differs')
        record('verified-' + label, **{label + '_checksum_files': len(hashes)})
        return restored

    try:
        record('preflight')
        restored = save_private([(index, index.name)], 'index') / index.name
        validation = args.run_dir / 'validation'
        command([sys.executable, 'scripts/validate_dev_retrieval.py', '--index-dir', str(restored),
                 '--input-dir', str(args.migration_run / 'cleaned-dev'), '--device', 'cuda:0',
                 '--platform', 'kaggle', '--output-dir', str(validation)], 'validate-restored-index')
        summary = json.loads((validation / 'summary.json').read_text())
        if summary['status'] != 'completed' or len(summary['captures']) != 7 or len(summary['queries']) != 48:
            raise ValueError('Development validation failed')
        searches = sum(len(q['results']) for q in summary['queries'])
        if searches != 192:
            raise ValueError('Expected 192 development searches')
        smoke = args.run_dir / 'smoke'; smoke.mkdir()
        command([sys.executable, 'scripts/query_saved_index.py', '--index-dir', str(restored),
                 '--capture-id', 'SDWIN-201018195009', '--query', 'What techniques occurred on WORKSTATION5?',
                 '--device', 'cuda:0', '--platform', 'kaggle', '--output', str(smoke / 'query.json')], 'query-restored-index')
        result = json.loads((smoke / 'query.json').read_text())
        if result['status'] != 'completed' or len(result['results']) != 5:
            raise ValueError('Restored smoke search failed')
        qualification = args.run_dir / 'qualification'
        command([sys.executable, 'scripts/audit_timestamp_search_differences.py',
                 '--source-index', str(args.migration_run / 'baseline/7c4ed16a166a2f1c'),
                 '--migrated-index', str(index), '--restored-index', str(restored),
                 '--paired-log', str(index / 'paired_searches.jsonl'), '--output-dir', str(qualification)], 'qualify-rank-differences')
        qualified = json.loads((qualification / 'summary.json').read_text())
        record('validation-passed', capture_audits=7, queries=48, searches=searches,
               restored_hits=5, qualification=qualified['pooled'])
        receipts = args.run_dir / 'receipts'; receipts.mkdir()
        (receipts / 'run-before-final-save.json').write_text(json.dumps(state, indent=2))
        for name in ('validate-restored-index', 'query-restored-index', 'qualify-rank-differences'):
            (receipts / (name + '.log')).write_bytes((args.run_dir / (name + '.log')).read_bytes())
        (receipts / 'previous-run-status.json').write_bytes((args.migration_run / 'status.json').read_bytes())
        save_private([(validation, 'validation'), (smoke, 'smoke'), (qualification, 'qualification'),
                      (receipts, 'receipts')], 'checks')
        record('completed', status='completed', ended_utc=datetime.now(timezone.utc).isoformat(),
               recovery_gpu_allocation_hours=(time.monotonic()-started)/3600)
        print('D36_RECOVERY_COMPLETE', json.dumps(state, sort_keys=True), flush=True)
    except BaseException as error:
        record(state['stage'], status='failed', error_type=type(error).__name__)
        print('D36_RECOVERY_FAILED', state['stage'], type(error).__name__, flush=True)
        return 1
    finally:
        del token
    return 0


if __name__ == '__main__':
    sys.exit(main())
