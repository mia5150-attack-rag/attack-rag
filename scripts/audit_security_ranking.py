"""Audit all saved development top-50 pools without Qwen generation."""
import argparse
import json
from pathlib import Path

from transformers import AutoTokenizer
from attack_rag.pipeline.prompt import pack_to_budget, format_context
from attack_rag.retrieval.security_rank import security_rerank, evidence_features
from attack_rag.schemas import LogChunk, RetrievedChunk


def scoped_hits(row, query_captures):
    """Validator rows have query_id/k/hits; capture scope is in hit metadata."""
    capture = query_captures[row['query_id']]
    hits = []
    for h in row['hits']:
        if h['metadata'].get('capture_id') != capture:
            raise ValueError('Saved retrieval hit is outside the development query scope')
        hits.append(RetrievedChunk(LogChunk(h['id'], capture, h['text'], h['metadata']),h['score']))
    return capture, hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--validation-dir', type=Path, required=True)
    args = ap.parse_args()
    tokenizer = AutoTokenizer.from_pretrained('Qwen/Qwen2.5-7B-Instruct', revision='a09a35458c702b33eeacc393d103063234e8bc28')
    count = lambda text: len(tokenizer.encode(text, add_special_tokens=False))
    render = lambda chunks: format_context([RetrievedChunk(c, 0.0) for c in chunks])
    output = args.validation_dir/'security-ranking-audit.jsonl'
    import csv
    dev = {r['capture_id'] for r in csv.DictReader(Path('data/eval/splits/split_v1.csv').open()) if r['split']=='dev'}
    query_captures = {q['query_id']:q['capture_id'] for q in map(json.loads,Path('data/eval/queries/v0002_queries.jsonl').read_text().splitlines()) if q['capture_id'] in dev}
    records = []
    for line in (args.validation_dir/'retrieved_evidence.jsonl').read_text().splitlines():
        row = json.loads(line)
        if row['k'] != 50:
            continue
        capture, hits = scoped_hits(row, query_captures)
        ranked = security_rerank(hits)
        assert ranked == security_rerank(hits)
        assert {h.chunk.chunk_id for h in hits} == {h.chunk.chunk_id for h in ranked}
        assert all(h.chunk.capture_id == capture for h in ranked)
        before = pack_to_budget([h.chunk for h in hits],count,3000)
        after = pack_to_budget([h.chunk for h in ranked],count,3000)
        assert count(render(after)) <= 3000
        a,b = [c.chunk_id for c in before], [c.chunk_id for c in after]
        records.append(dict(query_id=row['query_id'],capture_id=capture,before=a,after=b,
                            added=sorted(set(b)-set(a)),lost=sorted(set(a)-set(b)),
                            before_tokens=count(render(before)),after_tokens=count(render(after)),
                            ranked=[dict(id=h.chunk.chunk_id,features=evidence_features(h.chunk.text)) for h in ranked]))
    assert len(records)==48 and len({r['capture_id'] for r in records})==7
    with output.open('x') as f:
        for r in records:
            f.write(json.dumps(r)+'\n')
    print(json.dumps(dict(status='passed',queries=48,captures=7,
                         changed=sum(r['before']!=r['after'] for r in records),
                         added=sum(len(r['added']) for r in records),lost=sum(len(r['lost']) for r in records))))


if __name__ == '__main__':
    main()
