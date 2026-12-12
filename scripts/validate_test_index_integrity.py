"""Role in the study: the acceptance check of the test index before it is used (report Appendix C; D19 amendment of
2026-11-22: "engineering integrity checks only" before the evaluation settings were frozen). It compares what the
index holds with the cleaned events it was built from: the counts of events and parts, and a sample of stored
parts and their vectors. It runs no search and reads no question or label, so it
checks count reconciliation and sampled content/vector integrity, not every stored vector's semantic
correctness. It says nothing about similarity-search candidate counts, ranking quality or answer accuracy.

Engineering-only test-index acceptance. No queries, labels or similarity search."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.run_kaggle_test_index import digest, test_ids
from attack_rag.ingest.chunk import read_cleaned_events, chunk_cleaned_event
from attack_rag.ingest.token_split import split_chunk
from attack_rag.retrieval.store import ChromaStore


def validate(index, cleaned, reports, output):
    selected = test_ids(Path('data/eval/splits/split_v1.csv'))
    manifest = json.loads((index / 'manifest.json').read_text())
    checkpoint = json.loads((index / 'checkpoint.json').read_text())
    if checkpoint['status'] != 'complete' or set(checkpoint['captures']) != set(selected):
        raise ValueError('Completed test-only checkpoint required')
    if checkpoint['max_tokens'] != 256 or checkpoint['dimensions'] != 384:
        raise ValueError('Unexpected representation')
    if manifest['revision'] != '1110a243fdf4706b3f48f1d95db1a4f5529b4d41':
        raise ValueError('Embedding snapshot changed')
    for name, expected in manifest['packages'].items():
        if version(name) != expected:
            raise ValueError('Package mismatch: ' + name)
    for name, expected in manifest['code'].items():
        if digest(name) != expected:
            raise ValueError('Index source changed: ' + name)
    store = ChromaStore(str(index / 'chroma'), 'cleaned_events')
    if store.collection.count() != checkpoint['committed_parts']:
        raise ValueError('Stored count mismatch')
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(manifest['model'], revision=manifest['revision'], local_files_only=True)
    count = lambda text: len(tokenizer(text, truncation=False, add_special_tokens=True)['input_ids'])
    summary = {'status': 'running', 'scope': 'test engineering only; no retrieval or scoring',
               'captures': [], 'parts': checkpoint['committed_parts'], 'events': 0}

    def save():
        output.write_text(json.dumps(summary, indent=2))

    save()
    try:
        if set(reports) != set(selected) or {p.stem for p in cleaned.glob('*.jsonl')} != set(selected):
            raise ValueError('Cleaning scope mismatch')
        total_parts = 0
        for number, capture in enumerate(selected, 1):
            path = cleaned / (capture + '.jsonl')
            expected_hashes = [h for p, h in manifest['sources'].items() if Path(p).name == path.name]
            if len(expected_hashes) != 1 or digest(path) != expected_hashes[0]:
                raise ValueError('Cleaned source hash mismatch')
            source_ids, samples, last = set(), [], None
            for position, row in enumerate(read_cleaned_events(path)):
                if row['capture_id'] != capture:
                    raise ValueError('Cleaned capture mismatch')
                key = 'event:' + row['event_key']
                if key in source_ids:
                    raise ValueError('Duplicate event key')
                source_ids.add(key)
                if position < 2:
                    samples.append(row)
                last = row
            if last is not None and len(source_ids) > 2:
                samples.append(last)
            report = reports[capture]['per_capture'][capture]
            if not report['reconciled'] or len(source_ids) != report['retained_events']:
                raise ValueError('Cleaning count mismatch')
            stored = store.collection.get(where={'capture_id': capture}, include=[])['ids']
            if {key.partition(':part:')[0] for key in stored} != source_ids:
                raise ValueError('Missing or stale stored event IDs')
            verified = 0
            for row in samples:
                parts = split_chunk(chunk_cleaned_event(row), count, 256, 128)
                actual = store.collection.get(ids=[p.chunk.chunk_id for p in parts],
                                               include=['documents', 'metadatas', 'embeddings'])
                lookup = {key: (text, meta, vector) for key, text, meta, vector in
                          zip(actual['ids'], actual['documents'], actual['metadatas'], actual['embeddings'])}
                if len(lookup) != len(parts):
                    raise ValueError('Missing sampled part')
                for part in parts:
                    text, meta, vector = lookup[part.chunk.chunk_id]
                    if text != part.chunk.text or meta != dict(part.chunk.metadata) or count(text) > 256:
                        raise ValueError('Sampled representation mismatch')
                    norm = math.sqrt(sum(float(x)**2 for x in vector))
                    if len(vector) != 384 or not math.isfinite(norm) or abs(norm-1) > 0.01:
                        raise ValueError('Sampled vector dimensions/normalization mismatch')
                verified += len(parts)
            total_parts += len(stored)
            summary['events'] += len(source_ids)
            summary['captures'].append({'capture_id': capture, 'events': len(source_ids),
                                        'parts': len(stored), 'sampled_parts': verified})
            save()
            print(f'Engineering integrity passed {number}/59 captures', flush=True)
        provenance_parts = 0
        for path in sorted(index.glob('provenance_*.json')):
            for row in json.loads(path.read_text()):
                if row['capture_id'] not in selected or not 0 < row['tokens'] <= 256:
                    raise ValueError('Provenance scope/token limit mismatch')
                provenance_parts += 1
        if total_parts != checkpoint['committed_parts'] or provenance_parts != total_parts:
            raise ValueError('Part/provenance counts do not reconcile')
        if summary['events'] != checkpoint['events']:
            raise ValueError('Event count mismatch')
        summary.update(status='completed', provenance_parts=provenance_parts,
                       ended_utc=datetime.now(timezone.utc).isoformat())
    except BaseException as error:
        summary.update(status='failed', error_type=type(error).__name__)
        raise
    finally:
        save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index-dir', type=Path, required=True)
    parser.add_argument('--input-dir', type=Path, required=True)
    parser.add_argument('--reports', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Preserve existing integrity receipt')
    validate(args.index_dir, args.input_dir, json.loads(args.reports.read_text()), args.output)


if __name__ == '__main__':
    main()
