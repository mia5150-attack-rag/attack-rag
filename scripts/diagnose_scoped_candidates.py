"""Kaggle development-index diagnostic. No Qwen, gold labels or held-out index.

--index-dir must be a disposable restored development copy: Chroma may write
runtime state, and this script changes its search effort and adds a test
collection. Never point at the accepted artifact or an attached input Dataset.
"""
import argparse
from importlib.metadata import version
import hashlib
import json
from pathlib import Path
import time

import chromadb
import numpy as np
from sentence_transformers import SentenceTransformer


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--index-dir',type=Path,required=True)
    ap.add_argument('--validation-dir',type=Path,required=True)
    ap.add_argument('--output-dir',type=Path,required=True)
    ap.add_argument('--device',choices=['cpu','cuda:0'],default='cpu')
    a=ap.parse_args()
    a.output_dir.mkdir(exist_ok=False)
    manifest=json.loads((a.index_dir/'manifest.json').read_text())
    checkpoint=json.loads((a.index_dir/'checkpoint.json').read_text())
    import csv
    dev={r['capture_id'] for r in csv.DictReader(Path('data/eval/splits/split_v1.csv').open()) if r['split']=='dev'}
    assert len(dev)==7 and set(checkpoint['captures'])==dev and checkpoint['status']=='complete'
    questions={q['query_id']:q for q in map(json.loads,Path('data/eval/queries/v0002_queries.jsonl').read_text().splitlines()) if q['capture_id'] in dev}
    pools={r['query_id']:r for r in map(json.loads,(a.validation_dir/'retrieved_evidence.jsonl').read_text().splitlines()) if r['k']==50}
    assert len(pools)==48 and set(pools)==set(questions)
    short={q:r for q,r in pools.items() if len(r['hits'])<50}
    assert len(short)==5
    client=chromadb.PersistentClient(path=str(a.index_dir/'chroma'))
    collection=client.get_collection('cleaned_events',embedding_function=None)
    assert collection.count()==checkpoint['committed_parts']
    model=SentenceTransformer(manifest['model'],revision=manifest['revision'],device=a.device,local_files_only=False)
    qids=list(short)
    embs=model.encode([questions[q]['text'] for q in qids],normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False)
    result=dict(status='running',platform='kaggle',device=a.device,no_generation=True,scope='seven development captures only',
                model=manifest['model'],revision=manifest['revision'],
                packages={p:version(p) for p in ['torch','sentence-transformers','transformers','chromadb','numpy']},
                query_sha256=digest(Path('data/eval/queries/v0002_queries.jsonl')),results=[])
    def save():
        (a.output_dir/'diagnostic.json').write_text(json.dumps(result,indent=2))
    save()
    captures={}
    for qid,emb in zip(qids,embs):
        capture=questions[qid]['capture_id']
        if capture not in captures:
            batch=collection.get(where={'capture_id':capture},include=['embeddings','metadatas'])
            vectors=np.asarray(batch['embeddings'],dtype=np.float64)
            assert np.isfinite(vectors).all() and all(m['capture_id']==capture for m in batch['metadatas'])
            captures[capture]=(batch,vectors)
        batch,vectors=captures[capture]
        norms=np.linalg.norm(vectors,axis=1);assert (norms>0).all()
        sims=(vectors@emb)/(norms*np.linalg.norm(emb))
        order=np.argsort(-sims,kind='stable');exact=[batch['ids'][i] for i in order[:50]]
        row=dict(query_id=qid,capture_id=capture,stored_count=len(vectors),unique_vectors=len(np.unique(vectors,axis=0)),
                 saved_count=len(pools[qid]['hits']),query_vector_sha256=hashlib.sha256(emb.tobytes()).hexdigest(),
                 exact_top50_ids=exact,searches=[])
        for effort in [100,1000,10000]:
            collection.modify(configuration={'hnsw':{'ef_search':effort}})
            for form,where in [('in',{'capture_id':{'$in':[capture]}}),('equal',{'capture_id':capture})]:
                for k in ([5,10,20,50,100,200] if effort==100 else [50]):
                    start=time.monotonic()
                    raw=collection.query(query_embeddings=[emb.tolist()],n_results=k,where=where,include=['documents','metadatas','distances'])
                    assert all(m['capture_id']==capture for m in raw['metadatas'][0])
                    row['searches'].append(dict(ef_search=effort,filter=form,k=k,
                        lengths={key:len(raw[key][0]) for key in ['ids','documents','metadatas','distances']},
                        ids=raw['ids'][0],overlap_exact50=len(set(raw['ids'][0])&set(exact)),seconds=time.monotonic()-start))
        result['results'].append(row);save()
        print('SCOPED_QUERY_CHECKED',qid,flush=True)
    result['fresh_checks']=[]
    for n,(capture,(batch,vectors)) in enumerate(captures.items()):
        fresh=client.create_collection('diagnostic_capture_'+str(n),embedding_function=None,configuration={'hnsw':{'space':'cosine','ef_search':100}})
        fresh.add(ids=batch['ids'],embeddings=vectors.tolist(),metadatas=batch['metadatas'])
        for qid,emb in zip(qids,embs):
            if questions[qid]['capture_id']!=capture:continue
            raw=fresh.query(query_embeddings=[emb.tolist()],n_results=50,where={'capture_id':capture},include=['distances'])
            exact=next(r['exact_top50_ids'] for r in result['results'] if r['query_id']==qid)
            result['fresh_checks'].append(dict(query_id=qid,returned=len(raw['ids'][0]),overlap_exact50=len(set(raw['ids'][0])&set(exact))))
    result['status']='completed';save()
    print('CANDIDATE_DIAGNOSTIC_COMPLETE',json.dumps(dict(queries=len(qids),fresh_checks=result['fresh_checks'])),flush=True)


if __name__=='__main__':main()
