"""Role in the study: a check on the time correction (D36). It examines the development searches whose results
changed after the index metadata was moved to the corrected times. It verifies the index and makes no claim
about accuracy.

Read-only qualification of D36's non-identical development search pairs.

No ranking/policy changes. Reports ties, evidence/vector equivalence and repeated-query
stability without printing question text or evidence. Private per-query IDs stay on disk.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

from attack_rag.ingest.index_runtime import development_capture_ids, git_state, validate_runtime
from attack_rag.retrieval.embed import build_embedder
from attack_rag.retrieval.store import ChromaStore
from run_kaggle_timestamp_migration import package_opaque, unpack_opaque


def compare_hits(before, after):
    """Equal scores/embeddings are not proof that different log evidence is equivalent."""
    old_ids, new_ids = [r['id'] for r in before], [r['id'] for r in after]
    return {
        'ranked_ids_equal': old_ids == new_ids,
        'membership_equal': set(old_ids) == set(new_ids),
        'retained_ids': len(set(old_ids) & set(new_ids)),
        'ranked_text_equal': [r['text_sha256'] for r in before] == [r['text_sha256'] for r in after],
        'score_multiset_equal': len(before) == len(after) and all(
            math.isclose(a, b, abs_tol=1e-7, rel_tol=0)
            for a, b in zip(sorted(r['score'] for r in before), sorted(r['score'] for r in after))),
        'text_multiset_equal': Counter(r['text_sha256'] for r in before) == Counter(r['text_sha256'] for r in after),
        'vector_multiset_equal': Counter(r['vector_sha256'] for r in before) == Counter(r['vector_sha256'] for r in after),
    }


def records(store, hits):
    if not hits:
        return []
    import numpy as np
    result = store.collection.get(ids=[h.chunk.chunk_id for h in hits], include=['embeddings'])
    vectors = {key: hashlib.sha256(np.asarray(vector, dtype='<f4').tobytes()).hexdigest()
               for key, vector in zip(result['ids'], result['embeddings'])}
    return [{'id': h.chunk.chunk_id, 'score': h.score,
             'text_sha256': hashlib.sha256(h.chunk.text.encode()).hexdigest(),
             'vector_sha256': vectors[h.chunk.chunk_id]} for h in hits]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-index', type=Path, required=True)
    parser.add_argument('--migrated-index', type=Path, required=True)
    parser.add_argument('--restored-index', type=Path, required=True)
    parser.add_argument('--paired-log', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--all-pairs', action='store_true', help='Qualify every frozen dev search, not only initial differences')
    parser.add_argument('--previous-attempt-dir', type=Path, help='Preserve an earlier partial private audit in the new backup')
    parser.add_argument('--storage-packages', type=Path, help='Optional isolated Kaggle client; enables private backup')
    parser.add_argument('--owner', default='xindmia')
    args = parser.parse_args()
    token = os.environ.pop('MIGRATION_KAGGLE_TOKEN', None)
    os.environ.pop('KAGGLE_API_TOKEN', None)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    if args.previous_attempt_dir:
        previous = args.previous_attempt_dir / 'differences.jsonl'
        shutil.copyfile(previous, args.output_dir / 'previous_failed_pairs.jsonl')
        (args.output_dir / 'previous_attempt.json').write_text(json.dumps({
            'commit': 'd12fa4f563b2636b6c834acea55d5be18b2f8c01',
            'completed_pairs': sum(1 for _ in previous.open()),
            'failure': 'Unexpected scope/count assertion; exact returned counts were not recorded'}))
    started = time.monotonic()
    import torch
    runtime = validate_runtime('cuda:0', 'kaggle', torch, git_state(), os.environ.get('EXPECTED_COMMIT'))
    dev = development_capture_ids(Path('data/eval/splits/split_v1.csv'))
    migration_audit = json.loads((args.migrated_index / 'timestamp_audit.json').read_text())
    if migration_audit['status'] != 'complete' or set(migration_audit['per_capture']) != set(dev):
        raise ValueError('Require the completed seven-dev migration audit')
    source, migrated, restored = [ChromaStore(str(p / 'chroma'), 'cleaned_events') for p in
                                  (args.source_index, args.migrated_index, args.restored_index)]
    manifests = [json.loads((p / 'manifest.json').read_text()) for p in
                 (args.source_index, args.migrated_index, args.restored_index)]
    for path, manifest, store in zip((args.source_index, args.migrated_index, args.restored_index),
                                     manifests, (source, migrated, restored)):
        checkpoint = json.loads((path / 'checkpoint.json').read_text())
        if (checkpoint['status'] != 'complete' or set(checkpoint['captures']) != set(dev) or
                store.collection.count() != 276228 or manifest['runtime']['runtime_platform'] != 'kaggle'):
            raise ValueError('Require completed seven-dev Kaggle indexes')
        for name, expected in manifest['packages'].items():
            if version(name) != expected:
                raise ValueError('Reference package mismatch')
        if (manifest['model'], manifest['revision']) != (manifests[0]['model'], manifests[0]['revision']):
            raise ValueError('Embedding identity differs')
    pairs = [json.loads(line) for line in args.paired_log.read_text().splitlines()]
    if len(pairs) != 192 or len({(row['query_id'], row['k']) for row in pairs}) != 192:
        raise ValueError('Require the complete 192-pair development record')
    selected = pairs if args.all_pairs else [row for row in pairs if not row['same_ranked_ids'] or not row['same_scores']]
    queries = {row['query_id']: row for row in map(json.loads,
        Path('data/eval/queries/v0002_queries.jsonl').read_text().splitlines()) if row['capture_id'] in dev}
    if len(queries) != 48 or any(row['query_id'] not in queries or row['k'] not in (5, 10, 20, 50) for row in selected):
        raise ValueError('Out-of-scope development query')
    embedder = build_embedder({'model': manifests[0]['model'], 'revision': manifests[0]['revision'],
                              'device': 'cuda:0', 'local_files_only': True})
    pooled = Counter()
    (args.output_dir / 'run.json').write_text(json.dumps({**runtime, 'selected_pairs': len(selected),
        'started_utc': datetime.now(timezone.utc).isoformat(), 'index_id': args.migrated_index.name}, indent=2))
    with (args.output_dir / 'differences.jsonl').open('x') as output:
        for pair in selected:
            q = queries[pair['query_id']]; k = pair['k']
            vector = embedder.embed([q['text']])[0]
            runs = {}
            returned_counts = {}
            expected = min(k, migration_audit['per_capture'][q['capture_id']]['parts'])
            for label, store in (('baseline', source), ('migrated', migrated), ('restored', restored)):
                hits = store.query(vector, k, [q['capture_id']])
                again = store.query(vector, k, [q['capture_id']])
                if any(h.chunk.capture_id != q['capture_id'] for h in hits + again):
                    raise ValueError('Unexpected capture scope: stop qualification')
                if len(hits) > k or len(again) > k:
                    raise ValueError('Backend returned more than requested k')
                # Underfilled ANN results are a measured retrieval limitation, not
                # something the audit may hide or replace with synthetic hits.
                returned_counts[label] = {'first': len(hits), 'repeat': len(again), 'expected': expected}
                pooled[label + '_underfilled'] += len(hits) < expected
                pooled[label + '_repeat_underfilled'] += len(again) < expected
                pooled[label + '_empty'] += not hits
                pooled[label + '_returned_hits'] += len(hits)
                runs[label] = records(store, hits)
                pooled[label + '_repeat_ranked_ids_equal'] += [h.chunk.chunk_id for h in hits] == [h.chunk.chunk_id for h in again]
            comparisons = {'baseline_vs_migrated': compare_hits(runs['baseline'], runs['migrated']),
                           'migrated_vs_restored': compare_hits(runs['migrated'], runs['restored'])}
            pooled['audited_pairs'] += 1
            for label, values in comparisons.items():
                for key, value in values.items():
                    if isinstance(value, bool):
                        pooled[label + '_' + key] += value
            output.write(json.dumps({'query_id': q['query_id'], 'k': k, 'returned_counts': returned_counts,
                                     'comparisons': comparisons, 'runs': runs}) + '\n')
            output.flush()
            (args.output_dir / 'progress.json').write_text(json.dumps({'completed_pairs': pooled['audited_pairs'],
                'selected_pairs': len(selected), 'wall_seconds': round(time.monotonic()-started, 2)}))
    summary = {**runtime, 'status': 'completed', 'selected_pairs': len(selected), 'pooled': dict(pooled),
               'scope': 'all 192 development searches' if args.all_pairs else 'initially differing development searches',
               'ended_utc': datetime.now(timezone.utc).isoformat(),
               'wall_seconds': round(time.monotonic()-started, 3),
               'caveat': 'Diagnostic only; tied scores/vectors do not establish equivalent security evidence. No ranking change.'}
    (args.output_dir / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    if args.storage_packages:
        if not token:
            raise ValueError('Private backup requested without Kaggle Secret in child environment')
        upload = args.output_dir.parent / (args.output_dir.name + '-upload')
        hashes = package_opaque(upload, [(args.output_dir, 'qualification')])
        ref = args.owner + '/attack-rag-dev-d36-search-audit-' + uuid4().hex[:8]
        (upload / 'dataset-metadata.json').write_text(json.dumps({
            'id': ref, 'title': 'Attack RAG D36 private search qualification', 'licenses': [{'name': 'other'}],
            'description': 'Private dev-only rank-difference qualification. No collaborators. Not for blinded query author. No additional license grant; retain source terms.'}))
        env = dict(os.environ, KAGGLE_API_TOKEN=token, PYTHONPATH=str(args.storage_packages))
        helper = str(Path(__file__).with_name('run_kaggle_timestamp_migration.py').resolve())
        restored_dir = args.output_dir.parent / (args.output_dir.name + '-restored')
        for operation, reference, folder in (('create', ref, upload), ('download-opaque', ref + '/1', restored_dir)):
            result = subprocess.run([sys.executable, helper, '--storage-op', operation, '--reference', reference,
                                     '--folder', str(folder)], env=env, capture_output=True, text=True, timeout=600)
            if result.returncode:
                raise RuntimeError('Private qualification backup failed; sanitized storage diagnostics: ' + result.stdout)
        if unpack_opaque(restored_dir) != len(hashes):
            raise ValueError('Qualification backup count differs')
        summary.update(private_dataset=ref + '/1', private_files_verified=len(hashes))
        (args.output_dir / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
        del env
    del token
    print('D36_SEARCH_QUALIFICATION', json.dumps(summary, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
