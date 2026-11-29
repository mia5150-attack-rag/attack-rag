"""Small development-only vector-copy audit. Does not approve a rebuilt index."""
import argparse
import csv
import json
from pathlib import Path
import chromadb
import numpy as np


def compare_batches(source, copied):
    same_ids = set(source['ids']) == set(copied['ids'])
    assert same_ids, 'Missing or extra copied IDs'
    lookup = {key: i for i, key in enumerate(copied['ids'])}
    order = [lookup[key] for key in source['ids']]
    a = np.asarray(source['embeddings'], dtype=np.float32)
    b = np.asarray(copied['embeddings'], dtype=np.float32)[order]
    assert np.isfinite(a).all() and np.isfinite(b).all()
    na = np.linalg.norm(a.astype(np.float64), axis=1)
    nb = np.linalg.norm(b.astype(np.float64), axis=1)
    assert (na > 0).all() and (nb > 0).all()
    cos = np.sum(a.astype(np.float64)*b, axis=1)/(na*nb)
    return dict(parts=len(order), ids_equal=same_ids,
        documents_equal=source['documents'] == [copied['documents'][i] for i in order],
        metadata_equal=source['metadatas'] == [copied['metadatas'][i] for i in order],
        vectors_byte_equal=bool(np.array_equal(a, b)),
        changed_vector_values=int(np.count_nonzero(a != b)),
        max_absolute_vector_delta=float(np.max(np.abs(a-b))),
        max_norm_delta=float(np.max(np.abs(na-nb))),
        max_cosine_deviation=float(np.max(np.abs(1-cos))))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source-index', type=Path, required=True)
    ap.add_argument('--output-dir', type=Path, required=True)
    args = ap.parse_args()
    assert not args.output_dir.exists()
    cp = json.loads((args.source_index/'checkpoint.json').read_text())
    dev = {r['capture_id'] for r in csv.DictReader(Path('data/eval/splits/split_v1.csv').open()) if r['split']=='dev'}
    assert len(dev)==7 and set(cp['captures'])==dev and cp['status']=='complete'
    args.output_dir.mkdir(parents=True)
    source = chromadb.PersistentClient(path=str(args.source_index/'chroma')).get_collection('cleaned_events', embedding_function=None)
    client = chromadb.PersistentClient(path=str(args.output_dir/'audit-chroma'))
    report = {'status':'running', 'no_generation':True, 'approves_rebuild':False, 'captures':[]}
    for n,capture in enumerate(sorted(dev)):
        batch = source.get(where={'capture_id':capture}, limit=32, include=['documents','metadatas','embeddings'])
        dest = client.create_collection('copy_audit_'+str(n), embedding_function=None,
            configuration={'hnsw':{'space':'cosine','ef_search':100}})
        dest.add(ids=batch['ids'], documents=batch['documents'], metadatas=batch['metadatas'],
            embeddings=np.asarray(batch['embeddings']).tolist())
        copy = dest.get(include=['documents','metadatas','embeddings'])
        report['captures'].append(dict(capture_id=capture, **compare_batches(batch,copy)))
        (args.output_dir/'copy-audit.json').write_text(json.dumps(report,indent=2))
    report['status']='completed'
    (args.output_dir/'copy-audit.json').write_text(json.dumps(report,indent=2))
    print('VECTOR_COPY_AUDIT', json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
