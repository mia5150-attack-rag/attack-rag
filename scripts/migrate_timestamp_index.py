"""Role in the study: applies the time correction (D36) to the development index without embedding again. It
changes time metadata only and stops if any chunk text differs.

D36 dev-only metadata migration: preserve documents/vectors; fail if text changed.

Requires a quiescent restored baseline containing exactly the seven dev captures and
newly cleaned dev envelopes. Writes a separate identity-specific index. No document
embeddings are computed; optional paired searches compute query embeddings only.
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
import time
from uuid import uuid4

from attack_rag.ingest.chunk import chunk_cleaned_event, read_cleaned_events
from attack_rag.ingest.clean import DEFAULT_OFFSETS_PATH, parse_iso_timestamp
from attack_rag.ingest.index_runtime import development_capture_ids, git_state, validate_runtime
from attack_rag.ingest.token_split import split_chunk
from attack_rag.schemas import LogChunk
from attack_rag.retrieval.store import ChromaStore
from index_cleaned_otrf import file_hash, save_json


def timestamp_patch(previous, desired):
    """Only timestamp may change; explicit None removes old metadata in Chroma."""
    LogChunk('check', desired.get('capture_id', ''), 'check', desired).validate()
    LogChunk('check', previous.get('capture_id', ''), 'check', previous).validate()
    if {k: v for k, v in previous.items() if k != 'timestamp'} != {
            k: v for k, v in desired.items() if k != 'timestamp'}:
        raise ValueError('Non-timestamp metadata changed; use a separately reviewed rebuild')
    return {**desired, **({'timestamp': None} if 'timestamp' not in desired and 'timestamp' in previous else {})}


def checked_batch(collection, chunks):
    ids = [c.chunk_id for c in chunks]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate generated part')
    result = collection.get(ids=ids, include=['documents', 'metadatas', 'embeddings'])
    if len(result['ids']) != len(ids) or set(result['ids']) != set(ids):
        raise ValueError('Missing or unexpected baseline part IDs')
    if any(result.get(key) is None or len(result[key]) != len(ids)
           for key in ('documents', 'metadatas', 'embeddings')):
        raise ValueError('Incomplete baseline documents, metadata or vectors')
    stored = {key: (text, meta, vector) for key, text, meta, vector in zip(
        result['ids'], result['documents'], result['metadatas'], result['embeddings'])}
    updates, ordered = [], []
    for chunk in chunks:
        text, meta, vector = stored[chunk.chunk_id]
        if text != chunk.text:
            raise ValueError('Evidence text changed: do not reuse its embedding')
        if len(vector) != 384 or not all(math.isfinite(float(v)) for v in vector) or not any(vector):
            raise ValueError('Invalid baseline embedding')
        patch = timestamp_patch(meta, dict(chunk.metadata))
        if meta != dict(chunk.metadata):
            updates.append((chunk.chunk_id, patch, dict(chunk.metadata)))
        ordered.append((chunk.chunk_id, text, meta, vector))
    return updates, ordered


def vector_digest(rows):
    import numpy as np
    digest = hashlib.sha256()
    for key, _, _, vector in rows:
        digest.update(key.encode())
        digest.update(np.asarray(vector, dtype='<f4').tobytes())
    return digest.hexdigest()


def verify_updated_batch(collection, chunks, before_digest):
    _, rows = checked_batch(collection, chunks)
    if any(meta != dict(chunk.metadata) for chunk, (_, _, meta, _) in zip(chunks, rows)):
        raise ValueError('Metadata replacement/removal did not round-trip')
    if vector_digest(rows) != before_digest:
        raise ValueError('A document embedding changed during metadata migration')


def classify_time(previous, desired):
    if previous == desired:
        return 'unchanged'
    if desired is None:
        return 'became_unresolved'
    old, new = parse_iso_timestamp(previous), parse_iso_timestamp(desired)
    return 'format_only' if old is not None and old == new else 'time_changed_or_new'


def paired_searches(source, target, manifest, dev, output, device):
    """Same query vector to both stores; no time filters or question rewriting."""
    from attack_rag.retrieval.embed import build_embedder
    embedder = build_embedder({'model': manifest['model'], 'revision': manifest['revision'], 'device': device})
    questions = [json.loads(line) for line in Path('data/eval/queries/v0002_queries.jsonl').read_text().splitlines()]
    questions = [q for q in questions if q['capture_id'] in dev]
    if len(questions) != 48:
        raise ValueError('Expected the frozen 48 development questions')
    counts = Counter()
    with output.open('x') as log:
        for q in questions:
            vector = embedder.embed([q['text']])[0]
            for k in (5, 10, 20, 50):
                before = source.query(vector, k, [q['capture_id']])
                after = target.query(vector, k, [q['capture_id']])
                same_ids = [h.chunk.chunk_id for h in before] == [h.chunk.chunk_id for h in after]
                same_scores = same_ids and all(math.isclose(a.score, b.score, abs_tol=1e-7, rel_tol=0)
                                               for a, b in zip(before, after))
                scoped = bool(after) and all(h.chunk.capture_id == q['capture_id'] for h in after)
                counts['search_pairs'] += 1
                counts['same_ranked_ids'] += same_ids
                counts['same_scores'] += same_scores
                counts['scoped_nonempty'] += scoped
                # Private per-run detail makes future differences reconstructable;
                # the initial 2a33fae run recorded only the comparison booleans.
                detail = lambda hits: [{'id': h.chunk.chunk_id, 'score': h.score,
                                       'text_sha256': hashlib.sha256(h.chunk.text.encode()).hexdigest()} for h in hits]
                log.write(json.dumps({'query_id': q['query_id'], 'k': k, 'same_ranked_ids': same_ids,
                                      'same_scores': same_scores, 'scoped_nonempty': scoped,
                                      'before': detail(before), 'after': detail(after)}) + '\n')
                log.flush()
    return dict(counts)


def main():
    if not __debug__:
        raise RuntimeError('Invariant checks require Python without -O')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-index', type=Path, required=True)
    parser.add_argument('--input-dir', type=Path, required=True)
    parser.add_argument('--output-root', type=Path, required=True)
    parser.add_argument('--device', choices=('cpu', 'cuda:0'), default='cpu')
    parser.add_argument('--platform', choices=('local', 'kaggle'), default='local')
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--verify-searches', action='store_true')
    args = parser.parse_args()
    dev = development_capture_ids(Path('data/eval/splits/split_v1.csv'))
    origin = args.source_index.resolve()
    old_manifest = json.loads((origin / 'manifest.json').read_text())
    old_checkpoint = json.loads((origin / 'checkpoint.json').read_text())
    if old_checkpoint['status'] != 'complete' or set(old_checkpoint['captures']) != set(dev):
        raise ValueError('Require a completed dev-only baseline, not a full/test/local scoped index')
    if args.platform == 'kaggle' and old_manifest.get('runtime', {}).get('runtime_platform') != 'kaggle':
        raise ValueError('Reference migration requires a Kaggle-built baseline')
    for name, expected in old_manifest['packages'].items():
        if version(name) != expected:
            raise ValueError(f'Package mismatch: {name}')
    for name in ('src/attack_rag/ingest/chunk.py', 'src/attack_rag/ingest/field_policy.py',
                 'src/attack_rag/ingest/token_split.py', 'src/attack_rag/retrieval/embed.py'):
        if file_hash(Path(name)) != old_manifest['code'].get(name):
            raise ValueError('Baseline formatting/splitting/embedding code differs')
    import torch
    runtime = validate_runtime(args.device, args.platform, torch, git_state(), os.environ.get('EXPECTED_COMMIT'))
    files = [args.input_dir / (capture + '.jsonl') for capture in dev]
    sources = {str(p): file_hash(p) for p in files}
    code_paths = [*old_manifest['code'], 'src/attack_rag/ingest/clean.py', 'scripts/clean_otrf_data.py',
                  'scripts/prepare_dev_captures.py', 'scripts/migrate_timestamp_index.py']
    identity = {**old_manifest, 'sources': sources, 'code': {p: file_hash(Path(p)) for p in code_paths},
                'runtime': runtime, 'selection': 'dev',
                'split_sha256': file_hash(Path('data/eval/splits/split_v1.csv')),
                'timestamp_policy': 'D36-option-A-v1', 'offset_table_sha256': file_hash(DEFAULT_OFFSETS_PATH),
                'origin': {'manifest_sha256': file_hash(origin / 'manifest.json'), 'index_id': origin.name,
                           'git_sha': old_manifest['runtime']['git_sha'],
                           'method': 'copied Chroma store; timestamp-only metadata updates; no document embedding'}}
    index_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:16]
    directory = (args.output_root / index_id).resolve()
    if directory == origin or directory.is_relative_to(origin) or origin.is_relative_to(directory):
        raise ValueError('Destination must be separate from the baseline')
    if directory.exists():
        raise ValueError('Preserve the existing destination; use a new output root')
    if shutil.disk_usage(origin).free < sum(p.stat().st_size for p in origin.rglob('*') if p.is_file()) + 3*1024**3:
        raise RuntimeError('Insufficient space for a separate index and 3 GiB reserve')
    directory.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(origin, directory)
    history = directory / 'origin'; history.mkdir()
    for p in [directory / 'manifest.json', directory / 'checkpoint.json', directory / 'retrieval_smoke.json',
              *directory.glob('session_*.json')]:
        if p.exists():
            p.replace(history / p.name)
    save_json(directory / 'manifest.json', identity)
    state = {**old_checkpoint, 'status': 'migrating', 'elapsed_seconds': 0,
             'migration': 'D36-option-A-v1', 'document_embeddings_computed': 0}
    save_json(directory / 'checkpoint.json', state)
    started = time.monotonic()
    session_path = directory / ('session_' + uuid4().hex + '.json')
    session = {**runtime, 'index_checkpoint_id': index_id,
               'started_at': datetime.now(timezone.utc).isoformat(), 'status': 'running'}
    summary = {'status': 'running', 'events': 0, 'parts': 0, 'metadata_changes': 0,
               'document_embeddings_computed': 0, 'per_capture': {}}
    save_json(directory / 'timestamp_audit.json', summary)
    try:
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(identity['model'], revision=identity['revision'], local_files_only=args.offline)
        count = lambda text: len(tokenizer(text, truncation=False, verbose=False)['input_ids'])
        destination = ChromaStore(str(directory / 'chroma'), 'cleaned_events')
        if destination.collection.count() != old_checkpoint['committed_parts']:
            raise ValueError('Copied store count differs from the baseline')
        total_parts, split_events = 0, 0
        for capture, path in zip(dev, files):
            events, chunks, seen_events = 0, [], set()
            expected_ids = set()
            stats = Counter()
            def flush():
                nonlocal chunks
                if not chunks:
                    return
                updates, before = checked_batch(destination.collection, chunks)
                for chunk, (_, _, previous, _) in zip(chunks, before):
                    stats['part_' + classify_time(previous.get('timestamp'), chunk.metadata.get('timestamp'))] += 1
                if updates:
                    destination.collection.update(ids=[row[0] for row in updates],
                                                  metadatas=[row[1] for row in updates])
                verify_updated_batch(destination.collection, chunks, vector_digest(before))
                summary['metadata_changes'] += len(updates)
                summary['parts'] += len(chunks)
                chunks = []
            for row in read_cleaned_events(path):
                if row['capture_id'] != capture or row['event_key'] in seen_events:
                    raise ValueError('Invalid dev capture/event identity')
                seen_events.add(row['event_key']); events += 1
                canonical = row['canonical']
                stats['events_unresolved'] += canonical['timestamp'] is None
                stats['events_conflict_flagged'] += bool(canonical.get('timestamp_conflict'))
                offset = canonical.get('timestamp_offset') or {}
                stats['events_measured_nonzero_offset'] += bool(offset.get('seconds'))
                parts = split_chunk(chunk_cleaned_event(row), count, old_checkpoint['max_tokens'], identity['context_budget'])
                split_events += len(parts) > 1
                for part in parts:
                    if part.chunk.chunk_id in expected_ids:
                        raise ValueError('Duplicate part ID')
                    expected_ids.add(part.chunk.chunk_id)
                    chunks.append(part.chunk); total_parts += 1
                    if len(chunks) >= 512:
                        flush()
            flush()
            actual_ids = destination.collection.get(where={'capture_id': capture}, include=[])['ids']
            if len(actual_ids) != len(expected_ids) or set(actual_ids) != expected_ids:
                raise ValueError('Stored parts differ from the complete regenerated dev capture')
            summary['events'] += events
            summary['per_capture'][capture] = {'events': events, 'parts': len(expected_ids), **dict(stats)}
            save_json(directory / 'timestamp_audit.json', summary)
            print(f'Migrated dev capture {len(summary["per_capture"])}/7; verified parts {total_parts}', flush=True)
        if total_parts != old_checkpoint['committed_parts'] or summary['events'] != old_checkpoint['events']:
            raise ValueError('Migration counts differ from baseline')
        if destination.collection.count() != total_parts:
            raise ValueError('Final stored count changed')
        if args.verify_searches:
            source = ChromaStore(str(origin / 'chroma'), 'cleaned_events')
            summary['paired_searches'] = paired_searches(source, destination, identity, dev,
                                                         directory / 'paired_searches.jsonl', args.device)
        summary.update(status='complete', all_documents_identical=True, all_vectors_identical=True,
                       reused_document_vectors=total_parts,
                       caveat='Canonical metadata only. Original time fields, frozen questions and ranking policy unchanged; no hard time filters.')
        state.update(status='complete', events=summary['events'], committed_parts=total_parts,
                     split_events=split_events, elapsed_seconds=round(time.monotonic()-started, 3))
        session.update(status='completed')
    except BaseException as error:
        state.update(status='failed', error=str(error)); summary.update(status='failed', error=str(error))
        session.update(status='failed', error=str(error))
        raise
    finally:
        session.update(ended_at=datetime.now(timezone.utc).isoformat(), wall_seconds=round(time.monotonic()-started, 3))
        session['gpu_allocation_hours'] = session['wall_seconds']/3600 if args.device == 'cuda:0' else 0
        save_json(directory / 'checkpoint.json', state)
        save_json(directory / 'timestamp_audit.json', summary)
        save_json(session_path, session)
    print('Timestamp migration complete; no document embeddings recomputed. Index:', directory, flush=True)


if __name__ == '__main__':
    main()
