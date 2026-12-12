"""Role in the study: builds the vector index of the 59 test captures on Kaggle, the index the reported test runs
search (report Appendix C, "test index fa10450efb3ce959"; Appendix G.3, "Index"; D19 and its amendment of
2026-11-22). It cleans the test captures and indexes them with the frozen index recipe (configs/index_freeze.json).
It reads no evaluation question or technique label, runs no similarity search and calls no generation model;
it does run the embedding model. This separates index construction from test-answer evaluation (D5), but is
not itself proof against every possible source of leakage. Steps and acceptance: docs/KAGGLE_TEST_INDEX_BUILD.md.

Stage 1 engineering-only test-index build. No questions, labels or Qwen.

Uses Xin's explicit index-only authorization, never another teammate's approval.
Logs and capture-level receipts remain private; stdout is pooled progress only.
The resulting index still needs engineering acceptance and verified private backup.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def test_ids(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 66 or len({r['capture_id'] for r in rows}) != 66:
        raise ValueError('Expected 66 unique capture IDs')
    if {r['split'] for r in rows} != {'dev', 'test'}:
        raise ValueError('Unexpected split assignment')
    selected = sorted(r['capture_id'] for r in rows if r['split'] == 'test')
    if len(selected) != 59:
        raise ValueError('Expected 59 test captures and seven development captures')
    return selected


def check_freeze(repo):
    receipt = json.loads((repo / 'configs/index_freeze.json').read_text())
    if (receipt['status'] != 'index_only_authorized' or receipt['authorized_by'] != ['Xin']
            or receipt['evaluation_authorized'] is not False):
        raise ValueError('Explicit index-only authorization required')
    for name, expected in receipt['sha256'].items():
        if digest(repo / name) != expected:
            raise ValueError('Frozen input changed: ' + name)
    return receipt


def check_capacity(working_free, scratch_free, same_filesystem):
    gib = 1024**3
    if same_filesystem:
        if working_free < 35 * gib:
            raise ValueError('Need 35 GiB for live build plus backup/restore on one filesystem')
    elif working_free < 18 * gib or scratch_free < 35 * gib:
        raise ValueError('Need 18 GiB live-index space and 35 GiB separate scratch space')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--expected-commit', required=True)
    parser.add_argument('--scratch-dir', type=Path,
                        help='New directory under /tmp for cleaned inputs and backup staging')
    args = parser.parse_args()
    root = args.run_dir.resolve()
    if not Path('/kaggle/working').is_dir() or not root.is_relative_to('/kaggle/working'):
        parser.error('Kaggle working directory required')
    if root.exists():
        parser.error('Preserve existing attempt; use a new directory')
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
    if sha != args.expected_commit or subprocess.check_output(
            ['git', 'status', '--porcelain'], cwd=REPO, text=True).strip():
        parser.error('Exact clean commit required')
    if os.environ.get('EXPECTED_COMMIT') != sha or os.environ.get('CUDA_VISIBLE_DEVICES') != '0':
        parser.error('Set EXPECTED_COMMIT and CUDA_VISIBLE_DEVICES=0')
    receipt = check_freeze(REPO)
    selected = test_ids(REPO / 'data/eval/splits/split_v1.csv')
    scratch = args.scratch_dir.resolve() if args.scratch_dir else root
    if args.scratch_dir and (not scratch.is_relative_to('/tmp') or scratch.exists()):
        parser.error('Scratch must be a new directory below /tmp')
    scratch_parent = Path('/tmp') if args.scratch_dir else Path('/kaggle/working')
    check_capacity(shutil.disk_usage('/kaggle/working').free,
                   shutil.disk_usage(scratch_parent).free,
                   Path('/kaggle/working').stat().st_dev == scratch_parent.stat().st_dev)
    root.mkdir()
    if scratch != root:
        scratch.mkdir()
    start = time.monotonic()
    state = {'status': 'running', 'stage': 'preflight', 'commit': sha,
             'started_utc': datetime.now(timezone.utc).isoformat(),
             'selection': '59 test captures; engineering only', 'qwen_calls': 0,
             'evaluation_authorized': False, 'authorized_by': ['Xin'],
             'scratch_dir': str(scratch), 'processed_dir': str(scratch / 'processed/otrf')}

    def record(stage, **fields):
        state.update(stage=stage, elapsed_seconds=round(time.monotonic()-start, 2), **fields)
        target = root / 'status.json'
        temporary = target.with_suffix('.tmp')
        temporary.write_text(json.dumps(state, indent=2))
        temporary.replace(target)

    def command(argv, stage):
        record(stage)
        with (root / (stage + '.log')).open('w') as log:
            result = subprocess.run(argv, cwd=REPO, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(stage + ' failed; private log retained')

    try:
        record('preflight')
        from attack_rag.ingest.index_runtime import validate_runtime, git_state
        import torch
        runtime = validate_runtime('cuda:0', 'kaggle', torch, git_state(), sha)
        from importlib.metadata import version
        build_receipt = dict(receipt, build_commit=sha, runtime=runtime,
            started_utc=state['started_utc'], capture_ids=selected,
            packages={n: version(n) for n in ('torch', 'transformers', 'sentence-transformers', 'chromadb')})
        (root / 'build-receipt.json').write_text(json.dumps(build_receipt, indent=2))
        # Existing cleaner verifies every raw archive against the committed manifest.
        cleaned = scratch / 'processed/otrf'
        cleaned.mkdir(parents=True)
        reports = {}
        for number, capture in enumerate(selected, 1):
            command([sys.executable, 'scripts/clean_otrf_data.py', '--capture-id', capture,
                     '--output-dir', str(cleaned)], f'clean-{number:02d}')
            report = json.loads((cleaned / 'cleaning_report.json').read_text())
            if report['captures_processed'] != 1 or set(report['per_capture']) != {capture}:
                raise ValueError('Cleaning scope mismatch')
            if not report['per_capture'][capture]['reconciled']:
                raise ValueError('Cleaning counts do not reconcile')
            reports[capture] = report
            (root / 'cleaning-reports.json').write_text(json.dumps(reports, indent=2))
            record('cleaning', cleaned_captures=number)
            print(f'Prepared {number}/59 captures', flush=True)
        if {p.stem for p in cleaned.glob('*.jsonl')} != set(selected):
            raise ValueError('Cleaned selection mismatch')
        command([sys.executable, 'scripts/index_cleaned_otrf.py', '--device', 'cuda:0',
                 '--platform', 'kaggle', '--revision', receipt['embedding_revision'],
                 '--allow-test-after-freeze', '--skip-smoke-query',
                 '--input-dir', str(cleaned), '--output-dir', str(root / 'indexes')]
                + [item for capture in selected for item in ('--capture-id', capture)], 'index')
        checkpoints = list((root / 'indexes').glob('*/checkpoint.json'))
        if len(checkpoints) != 1:
            raise ValueError('Expected exactly one checkpoint')
        checkpoint = json.loads(checkpoints[0].read_text())
        expected_events = sum(r['per_capture'][c]['retained_events'] for c, r in reports.items())
        if (checkpoint['status'] != 'complete' or set(checkpoint['captures']) != set(selected)
                or checkpoint['events'] != expected_events):
            raise ValueError('Completed checkpoint does not reconcile')
        record('built-awaiting-acceptance', status='built_not_accepted',
               index_id=checkpoints[0].parent.name, events=checkpoint['events'],
               parts=checkpoint['committed_parts'], backup_verified=False,
               ended_utc=datetime.now(timezone.utc).isoformat())
        print('Build complete; engineering acceptance and private backup remain pending', flush=True)
    except BaseException as error:
        record(state['stage'], status='failed', error_type=type(error).__name__,
               ended_utc=datetime.now(timezone.utc).isoformat())
        raise


if __name__ == '__main__':
    main()
