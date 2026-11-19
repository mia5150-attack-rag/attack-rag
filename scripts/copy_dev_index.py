"""Role in the study: tooling for the retrieval experiments. It copies one development capture's stored vectors
so that diagnostics can run locally without embedding again.

Copy one dev capture's stored vectors for local diagnostics, without re-embedding.

Not a Kaggle build or an ANN-ranking-equivalent replica. Source DB is read only
through scoped get calls; the original files are never overwritten by this tool.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
import hashlib
import json
import math
from pathlib import Path
import shutil
import time

from attack_rag.ingest.chunk import read_cleaned_events, chunk_cleaned_event
from attack_rag.ingest.token_split import split_chunk
from attack_rag.ingest.index_runtime import development_capture_ids, git_state
from attack_rag.retrieval.store import ChromaStore
from attack_rag.schemas import LogChunk
from index_cleaned_otrf import file_hash, save_json


def checked_chunks(result, capture, expected_ids):
    ids = result['ids']
    if len(ids) != len(expected_ids) or set(ids) != set(expected_ids):
        raise ValueError('Missing, duplicate or unexpected copied IDs')
    if any(len(result[k]) != len(ids) for k in ('documents', 'metadatas', 'embeddings')):
        raise ValueError('Incomplete stored payload')
    chunks = []
    for key, text, meta, vector in zip(ids, result['documents'], result['metadatas'], result['embeddings']):
        if meta.get('capture_id') != capture or len(vector) != 384:
            raise ValueError('Stored scope/dimension mismatch')
        chunk = LogChunk(key, capture, text, meta)
        chunk.validate()
        chunks.append(chunk)
    return chunks


def payload_matches(chunk, vector, copied):
    # Chroma cosine storage normalizes float32 vectors again on insertion.
    # Evidence/IDs/metadata remain exact; allow only bounded numeric roundoff.
    if copied is None or copied[:2] != (chunk.text, dict(chunk.metadata)):
        return False
    return len(vector) == len(copied[2]) and all(
        math.isclose(a, b, rel_tol=0, abs_tol=1e-7) for a, b in zip(vector, copied[2]))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source-index', type=Path, required=True)
    ap.add_argument('--capture-id', required=True)
    ap.add_argument('--output-root', type=Path, required=True)
    args = ap.parse_args()
    if args.capture_id not in development_capture_ids(Path('data/eval/splits/split_v1.csv')):
        raise ValueError('Only frozen development captures allowed')
    origin = args.source_index
    manifest = json.loads((origin/'manifest.json').read_text())
    checkpoint = json.loads((origin/'checkpoint.json').read_text())
    if checkpoint['status'] != 'complete' or args.capture_id not in checkpoint['captures']:
        raise ValueError('Completed matching source index required')
    for package, expected in manifest['packages'].items():
        if version(package) != expected:
            raise ValueError('Source package versions differ')
    for path, expected in manifest['code'].items():
        if path.startswith('src/') and file_hash(Path(path)) != expected:
            raise ValueError('Source evidence policy changed')
    source = Path('data/processed/otrf')/(args.capture_id+'.jsonl')
    if file_hash(source) != manifest['sources'].get(str(source)):
        raise ValueError('Cleaned source hash differs')
    source_events = set()
    for row in read_cleaned_events(source):
        if row['capture_id'] != args.capture_id or row['event_key'] in source_events:
            raise ValueError('Invalid cleaned scope/duplicate event')
        source_events.add(row['event_key'])
    identity = {**manifest, 'sources': {str(source): file_hash(source)},
        'selection': 'local-dev-vector-copy',
        'runtime': {**git_state(), 'runtime_platform': 'local', 'embedding_device': 'not-run'},
        'origin': {'index_id': origin.name, 'manifest_sha256': file_hash(origin/'manifest.json'),
                   'copy_script_sha256': file_hash(Path(__file__))},
        'caveat': 'No re-embedding; float32 cosine renormalization tolerance 1e-7; new ANN graph, local only.'}
    index_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:16]
    directory = args.output_root/index_id
    if directory.resolve() == origin.resolve():
        raise ValueError('Never overwrite source')
    directory.mkdir(parents=True, exist_ok=False)
    save_json(directory/'manifest.json', identity)
    state = {'status': 'copying', 'committed_parts': 0, 'batches': 0,
             'started_at': datetime.now(timezone.utc).isoformat(), 'gpu_hours': 0}
    start = time.monotonic()
    save_json(directory/'checkpoint.json', state)
    try:
        # Never scan the full index's provenance: files can mix dev/test prefixes.
        # Recreate spans from this selected dev file only, using the pinned tokenizer.
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(manifest['model'], revision=manifest['revision'], local_files_only=True)
        count = lambda text: len(tokenizer(text, truncation=False, verbose=False)['input_ids'])
        parts, expected_text = {}, {}
        for row in read_cleaned_events(source):
            for part in split_chunk(chunk_cleaned_event(row), count, checkpoint['max_tokens'], manifest['context_budget']):
                key = part.chunk.chunk_id
                if key in parts:
                    raise ValueError('Duplicate regenerated part')
                parts[key] = {'chunk_id':key, 'event_key':row['event_key'], 'capture_id':args.capture_id,
                    'source':row['source'], 'start':part.start, 'end':part.end, 'prefix':part.prefix,
                    'tokens':count(part.chunk.text)}
                expected_text[key] = (part.chunk.text, dict(part.chunk.metadata))
        print(f'Regenerated provenance for {len(parts)} dev-only parts', flush=True)
        # get_collection avoids accidentally creating an empty collection in the origin.
        import chromadb
        from chromadb.config import Settings
        client = chromadb.PersistentClient(path=str(origin/'chroma'), settings=Settings(anonymized_telemetry=False))
        original = client.get_collection('cleaned_events', embedding_function=None)
        if original.count() != checkpoint['committed_parts']:
            raise ValueError('Original stored count differs')
        ids = original.get(where={'capture_id': args.capture_id}, include=[])['ids']
        if not ids or {key.partition(':part:')[0] for key in ids} != {'event:'+key for key in source_events}:
            raise ValueError('Source stored event IDs differ')
        wanted = set(ids)
        if set(parts) != wanted:
            raise ValueError('Provenance/record IDs differ')
        destination = ChromaStore(str(directory/'chroma'), 'cleaned_events')
        ids.sort()
        for offset in range(0, len(ids), 512):
            if shutil.disk_usage(directory).free < 3*1024**3:
                raise RuntimeError('Under 3 GiB free; stopping copy')
            batch = ids[offset:offset+512]
            # IDs already came from one capture-filtered lookup. Repeating the
            # filter here forces costly full metadata scans in this large DB.
            # checked_chunks still verifies capture before any destination write.
            result = original.get(ids=batch, include=['documents', 'metadatas', 'embeddings'])
            chunks = checked_chunks(result, args.capture_id, batch)
            if any(expected_text[c.chunk_id] != (c.text, dict(c.metadata)) for c in chunks):
                raise ValueError('Stored evidence differs from regenerated dev text')
            vectors = result['embeddings'].tolist()
            destination.add(chunks, vectors)
            # Check serialization round-trip for every batch, not just count.
            actual = destination.collection.get(ids=result['ids'], include=['documents', 'metadatas', 'embeddings'])
            copied = {key: (text, meta, vector.tolist()) for key, text, meta, vector in
                      zip(actual['ids'], actual['documents'], actual['metadatas'], actual['embeddings'])}
            if any(not payload_matches(chunk, vector, copied.get(chunk.chunk_id))
                   for chunk, vector in zip(chunks, vectors)):
                raise ValueError('Copied payload/vector differs')
            save_json(directory/f"provenance_{state['batches']:06d}.json", [parts[k] for k in result['ids']])
            state['batches'] += 1
            state['committed_parts'] += len(batch)
            save_json(directory/'checkpoint.json', state)
            if state['batches'] % 20 == 0:
                print(f"Copied {state['committed_parts']}/{len(ids)} stored vectors", flush=True)
        if destination.collection.count() != len(ids):
            raise ValueError('Destination count differs')
        counts = Counter(part['event_key'] for part in parts.values())
        state.update(status='complete', events=len(source_events), captures=[args.capture_id],
                     split_events=sum(n>1 for n in counts.values()), max_tokens=checkpoint['max_tokens'], dimensions=384)
    except BaseException as error:
        state.update(status='failed', error=str(error))
        raise
    finally:
        state['elapsed_seconds'] = round(time.monotonic()-start, 3)
        save_json(directory/'checkpoint.json', state)
    print(f'Copied and verified: {directory}', flush=True)


if __name__ == '__main__':
    main()
