"""Experimental same-vector development graph rebuild; no Qwen or gold labels.

Source must be a disposable restore. Destination must not exist. The resulting
index is experimental and must not replace the accepted Dataset automatically.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import time

import chromadb
import numpy as np
from sentence_transformers import SentenceTransformer
try:
    from scripts.audit_dev_vector_copy import compare_batches
except ModuleNotFoundError as error:
    if error.name != 'scripts':
        raise
    from audit_dev_vector_copy import compare_batches


# Explicit absolute bounds, not relative tolerances that grow with magnitude.
# Sampled Kaggle maxima: 1.49e-8 component, 4.87e-8 norm, 8.89e-16 cosine.
COPY_LIMITS = {'max_absolute_vector_delta': 1e-7,
               'max_norm_delta': 1e-7, 'max_cosine_deviation': 1e-12}


def read_capture(collection, capture, include, page_size=1000):
    """Bound each database read; collection must remain unchanged while paging."""
    combined = {'ids': [], **{key: [] for key in include}}
    offset = 0
    seen = set()
    while True:
        page = collection.get(where={'capture_id': capture}, include=include,
                              limit=page_size, offset=offset)
        ids = page['ids']
        assert len(ids) == len(set(ids)) and not seen.intersection(ids)
        seen.update(ids)
        combined['ids'].extend(ids)
        for key in include:
            assert len(page[key]) == len(ids)
            combined[key].extend(page[key])
        if 'metadatas' in include:
            assert all(m['capture_id'] == capture for m in page['metadatas'])
        if len(ids) < page_size:
            break
        offset += len(ids)
    return combined


def verify_copy(source, copied):
    check = compare_batches(source, copied)
    assert check['documents_equal'] and check['metadata_equal'], 'Payload changed'
    assert len(source['ids']) == len(set(source['ids']))
    assert len(copied['ids']) == len(set(copied['ids']))
    for field, limit in COPY_LIMITS.items():
        assert check[field] <= limit, f'Vector copy exceeds {field} bound'
    return check


def payload_digest(batch):
    """Canonical content fingerprint, including float32 stored vectors."""
    h = hashlib.sha256()
    for i in sorted(range(len(batch['ids'])), key=lambda i: batch['ids'][i]):
        record = [batch['ids'][i], batch['documents'][i], batch['metadatas'][i]]
        h.update(json.dumps(record, sort_keys=True, separators=(',', ':')).encode())
        h.update(np.asarray(batch['embeddings'][i], dtype='<f4').tobytes())
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source-index', type=Path, required=True)
    ap.add_argument('--output-index', type=Path, required=True)
    ap.add_argument('--validation-dir', type=Path, required=True)
    ap.add_argument('--report-dir', type=Path, required=True)
    a = ap.parse_args()
    assert not a.output_index.exists() and not a.report_dir.exists()
    assert a.source_index.resolve() != a.output_index.resolve()
    manifest = json.loads((a.source_index/'manifest.json').read_text())
    checkpoint = json.loads((a.source_index/'checkpoint.json').read_text())
    dev = {r['capture_id'] for r in csv.DictReader(Path('data/eval/splits/split_v1.csv').open()) if r['split'] == 'dev'}
    assert len(dev) == 7 and set(checkpoint['captures']) == dev and checkpoint['status'] == 'complete'
    queries = [json.loads(s) for s in Path('data/eval/queries/v0002_queries.jsonl').read_text().splitlines()]
    queries = [q for q in queries if q['capture_id'] in dev]
    saved = {r['query_id']: r for r in map(json.loads, (a.validation_dir/'retrieved_evidence.jsonl').read_text().splitlines()) if r['k'] == 50}
    assert len(queries) == 48 and set(saved) == {q['query_id'] for q in queries}
    a.output_index.mkdir(parents=True)
    a.report_dir.mkdir(parents=True)
    source = chromadb.PersistentClient(path=str(a.source_index/'chroma')).get_collection('cleaned_events', embedding_function=None)
    dest_client = chromadb.PersistentClient(path=str(a.output_index/'chroma'))
    dest = dest_client.create_collection('cleaned_events', embedding_function=None,
        configuration={'hnsw': {'space': 'cosine', 'ef_search': 100}})
    assert source.count() == checkpoint['committed_parts']
    started = time.monotonic()
    report = {'status': 'building', 'experimental': True, 'no_generation': True,
              'source_index_id': a.source_index.name, 'captures': [], 'queries': []}
    def save():
        (a.report_dir/'summary.json').write_text(json.dumps(report, indent=2))
    save()
    # Deterministic capture order and ID order; preserve every stored payload.
    for capture in sorted(dev):
        batch = read_capture(source, capture, ['embeddings', 'documents', 'metadatas'])
        order = sorted(range(len(batch['ids'])), key=lambda i: batch['ids'][i])
        for start in range(0, len(order), 2000):
            ii = order[start:start+2000]
            dest.add(ids=[batch['ids'][i] for i in ii],
                embeddings=np.asarray(batch['embeddings'])[ii].tolist(),
                documents=[batch['documents'][i] for i in ii],
                metadatas=[batch['metadatas'][i] for i in ii])
        restored = read_capture(dest, capture, ['embeddings', 'documents', 'metadatas'])
        check = compare_batches(batch, restored)
        report['captures'].append({'capture_id': capture, 'parts': len(order),
            'source_payload_sha256': payload_digest(batch),
            'copied_payload_sha256': payload_digest(restored),
            'copy_limits': COPY_LIMITS, 'copy_check': check})
        save()  # Retain measured differences even if the integrity gate fails.
        verify_copy(batch, restored)
        save()
        print('CAPTURE_REBUILT', capture, len(order), flush=True)
    assert dest.count() == source.count()
    report['build_seconds'] = time.monotonic()-started
    # Keep provenance explicit: source manifest is not a claim of a new original build.
    for name in ['manifest.json', 'checkpoint.json']:
        shutil.copy2(a.source_index/name, a.output_index/name)
    (a.output_index/'EXPERIMENTAL_REBUILD.json').write_text(json.dumps({
        'experimental': True, 'source_manifest_preserved': True, 'reembedded': False,
        'graph': 'new seven-capture cosine HNSW, ef_search=100',
        'insertion_order': 'capture_id then chunk ID', 'accepted_default': False}, indent=2))
    report['status'] = 'validating'; save()
    model = SentenceTransformer(manifest['model'], revision=manifest['revision'], device='cpu')
    embeddings = model.encode([q['text'] for q in queries], normalize_embeddings=True, convert_to_numpy=True)
    evidence = (a.report_dir/'retrieved_evidence.jsonl').open('w')
    # Exact search only within the query's development capture, never across test data.
    for capture in sorted(dev):
        batch = read_capture(dest, capture, ['embeddings'])
        vectors = np.asarray(batch['embeddings'], dtype=np.float32)
        norms = np.linalg.norm(vectors, axis=1)
        assert np.isfinite(vectors).all() and (norms > 0).all()
        for q, emb in zip(queries, embeddings):
            if q['capture_id'] != capture:
                continue
            sims = (vectors @ emb)/(norms*np.linalg.norm(emb))
            exact = [batch['ids'][i] for i in np.argsort(-sims, kind='stable')[:50]]
            row = {'query_id': q['query_id'], 'capture_id': capture, 'checks': []}
            for k in [5, 10, 20, 50]:
                began = time.monotonic()
                raw = dest.query(query_embeddings=[emb.tolist()], n_results=k,
                    where={'capture_id': {'$in': [capture]}}, include=['documents', 'metadatas', 'distances'])
                ids = raw['ids'][0]
                assert len(ids) == min(k, len(batch['ids'])) and len(set(ids)) == len(ids)
                assert all(m['capture_id'] == capture for m in raw['metadatas'][0])
                row['checks'].append({'k': k, 'returned': len(ids),
                    'overlap_exact_topk': len(set(ids)&set(exact[:k])), 'seconds': time.monotonic()-began})
                evidence.write(json.dumps({'query_id': q['query_id'], 'k': k, 'hits': [
                    {'id': i, 'text': t, 'metadata': m, 'distance': d}
                    for i,t,m,d in zip(ids,raw['documents'][0],raw['metadatas'][0],raw['distances'][0])]})+'\n')
                if k == 50:
                    old = {h['id'] for h in saved[q['query_id']]['hits']}
                    row.update(saved_count=len(old), retained_old_candidates=len(set(ids)&old),
                        removed_old_candidates=len(old-set(ids)), new_candidates=len(set(ids)-old),
                        old_overlap_exact50=len(old&set(exact)), exact_top50_ids=exact)
            report['queries'].append(row); save()
        del vectors, batch
    evidence.close()
    assert len(report['queries']) == 48
    report.update(status='completed', total_parts=dest.count(), total_seconds=time.monotonic()-started)
    save()
    print('DEV_GRAPH_REBUILD_COMPLETE', json.dumps({'parts': dest.count(), 'queries': 48,
        'seconds': report['total_seconds']}), flush=True)


if __name__ == '__main__':
    main()
