"""Role in the study: retrieval experiment E6. It compares the retrieval methods tried so far (dense, sibling
parts, related events, keyword, hybrid) on the seven development captures under the same token budgets.
Experimental: it produces no reported number, and no method tested here was adopted
(docs/RETRIEVAL_IMPROVEMENT_LOG.md).

Replay fixed existing retrieval arms across all seven dev captures.

Local exploratory comparisons, not Qwen scores or reported Kaggle results.
Private cases/catalogs contain paths and evidence; do not commit them or send to Michel.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import time

from attack_rag.ingest.chunk import read_cleaned_events, chunk_cleaned_event
from attack_rag.ingest.index_runtime import development_capture_ids, git_state
from attack_rag.retrieval.store import ChromaStore
from attack_rag.schemas import LogChunk
from attack_rag.retrieval.context_expansion import parent_event_id, sibling_candidates, pack_context, render_context
from attack_rag.retrieval.related_events import build_process_links, related_candidates
from attack_rag.retrieval.lexical import BM25Index, reciprocal_rank_fusion
from attack_rag.eval.retrieval_regression import compare_evidence
from audit_reference_fields import reference_field_spans, field_coverage
from validate_dev_retrieval import digest
from index_cleaned_otrf import save_json

BUDGETS = (1024, 2048, 4096)


def load_capture_chunks(collection, capture, expected_count, batch_size=512):
    if batch_size < 1:
        raise ValueError('Positive batch size required')
    ids = collection.get(where={'capture_id':capture}, include=[])['ids']
    if len(ids) != expected_count or len(set(ids)) != len(ids) or collection.count() != expected_count:
        raise ValueError('Stored count/scope mismatch')
    chunks = {}
    for offset in range(0, len(ids), batch_size):
        batch = ids[offset:offset+batch_size]
        data = collection.get(ids=batch, include=['documents','metadatas'])
        if len(data['ids']) != len(batch) or set(data['ids']) != set(batch):
            raise ValueError('Missing/duplicate stored IDs')
        if any(len(data[k]) != len(batch) for k in ('documents','metadatas')):
            raise ValueError('Incomplete stored payload')
        for key, text, meta in zip(data['ids'],data['documents'],data['metadatas']):
            if meta.get('capture_id') != capture:
                raise ValueError('Stored scope mismatch')
            chunk = LogChunk(key,capture,text,meta)
            chunk.validate()
            chunks[key] = chunk
    return chunks


def run_case(case, questions, tokenizer, context_output, experimental_embedder=None):
    capture = case['capture_id']
    root, rankings_path = Path(case['index_dir']), Path(case['rankings'])
    manifest = json.loads((root/'manifest.json').read_text())
    checkpoint = json.loads((root/'checkpoint.json').read_text())
    baseline = json.loads((rankings_path.parent/'summary.json').read_text())
    if checkpoint['status'] != 'complete' or checkpoint['captures'] != [capture] or baseline['status'] != 'completed':
        raise ValueError('Completed single-dev-capture baseline required')
    if baseline['index_id'] != root.name or baseline['query_sha256'] != digest('data/eval/queries/v0002_queries.jsonl'):
        raise ValueError('Index/questions differ from baseline')
    if any(manifest[k] != baseline[k] for k in ('model','revision')):
        raise ValueError('Baseline model mismatch')
    for path, sha in manifest['code'].items():
        if path.startswith('src/') and digest(path) != sha:
            raise ValueError('Evidence policy changed')
    for name, expected in manifest['packages'].items():
        if version(name) != expected:
            raise ValueError('Environment differs')
    source = Path('data/processed/otrf')/(capture+'.jsonl')
    if digest(source) != manifest['sources'][str(source)]:
        raise ValueError('Source hash changed')
    records = list(read_cleaned_events(source))
    start = time.monotonic()
    links = build_process_links(records, capture)
    link_build_seconds = time.monotonic()-start
    store = ChromaStore(str(root/'chroma'), 'cleaned_events')
    # Large scoped get(include=documents/metadatas) can exceed SQLite's parameter
    # limit. Resolve scoped IDs once and read bounded, individually checked batches.
    chunks = load_capture_chunks(store.collection,capture,checkpoint['committed_parts'])
    siblings = defaultdict(list)
    for key, chunk in chunks.items():
        siblings[parent_event_id(key)].append(chunk)
    start = time.monotonic()
    lexical = BM25Index(list(chunks.values()), k1=1.2, b=.75)
    lexical_build_seconds = time.monotonic()-start
    selector_provenance = None
    parent_index = None
    experimental_build_seconds = 0
    if experimental_embedder is not None:
        from experimental_search_arms import ParentLexical
        start = time.monotonic()
        selector_provenance = {}
        for path in sorted(root.glob('provenance_*.json')):
            for part in json.loads(path.read_text()):
                if part['capture_id']!=capture or part['chunk_id'] in selector_provenance:
                    raise ValueError('Selector provenance scope/duplicate')
                selector_provenance[part['chunk_id']]=part
        if set(selector_provenance)!=set(chunks):
            raise ValueError('Selector provenance incomplete')
        parent_index = ParentLexical(records,chunks,selector_provenance)
        experimental_build_seconds = time.monotonic()-start
    rows = [json.loads(line) for line in rankings_path.read_text().splitlines()]
    rows = [r for r in rows if r['k'] == 50]
    expected_queries = {q for q, value in questions.items() if value['capture_id'] == capture}
    if len(rows) != len(expected_queries) or {r['query_id'] for r in rows} != expected_queries:
        raise ValueError('Incomplete/duplicate frozen query set')
    count = lambda text: len(tokenizer(text, truncation=False, verbose=False)['input_ids'])
    selections, candidates, timings = [], [], []
    # Fixed selectors cannot access the reference catalog. Load it only afterward.
    for row in rows:
        dense = []
        for hit in row['hits']:
            chunk = chunks[hit['id']]
            if (chunk.text, dict(chunk.metadata)) != (hit['text'], hit['metadata']):
                raise ValueError('Saved ranking differs from stored evidence')
            dense.append(chunk)
        if len(dense) != 50 or len({c.chunk_id for c in dense}) != 50:
            raise ValueError('Expected 50 unique candidates')
        start = time.monotonic()
        keyword = [chunks[key] for key, score in lexical.query(questions[row['query_id']]['text'],50)]
        lexical_seconds = time.monotonic()-start
        start = time.monotonic()
        hybrid = [chunks[key] for key in reciprocal_rank_fusion([[c.chunk_id for c in dense], [c.chunk_id for c in keyword]],50,60)]
        fusion_seconds = time.monotonic()-start
        start = time.monotonic()
        sibling = sibling_candidates(dense,siblings,5)
        sibling_seconds = time.monotonic()-start
        start = time.monotonic()
        related = related_candidates(dense,siblings,links,5,8)
        related_seconds = time.monotonic()-start
        arms = [('dense_only',dense), ('siblings',sibling), ('related_plus_siblings',related),
                ('lexical_only',keyword), ('hybrid_rrf',hybrid)]
        if experimental_embedder is not None:
            from experimental_search_arms import extra_arms
            start = time.monotonic()
            arms.extend(extra_arms(questions[row['query_id']]['text'],dense,chunks,parent_index,
                                   store.collection,experimental_embedder))
            experimental_query_seconds = time.monotonic()-start
        else:
            experimental_query_seconds = None
        timings.append({'query_id':row['query_id'], 'lexical_query_seconds':lexical_seconds,
            'fusion_only_seconds':fusion_seconds,'sibling_expand_seconds':sibling_seconds,
            'related_expand_seconds':related_seconds,'experimental_query_seconds':experimental_query_seconds,
            'excludes':'baseline vector search, data loading and shared auxiliary-index builds; experimental time includes query embedding/filtered searches'})
        for arm, ranked in arms:
            base = {'capture_id':capture,'query_id':row['query_id'],'use':questions[row['query_id']]['use'],'arm':arm}
            candidates.append({**base,'chunk_ids':[c.chunk_id for c in ranked]})
            for budget in BUDGETS:
                start = time.monotonic()
                selected, tokens, skipped = pack_context(ranked, count, budget)
                selections.append({**base,'budget':budget,'tokens':tokens,'chunk_ids':[c.chunk_id for c in selected],
                                   'skipped_chunk_ids':skipped,'packing_seconds':time.monotonic()-start,
                                   'context':render_context(selected)})
    catalog_path = Path(case['catalog'])
    catalog = json.loads(catalog_path.read_text())
    if catalog['capture_id'] != capture or catalog['source_sha256'] != digest(source):
        raise ValueError('Reference catalog source/scope differs')
    by_key = {r['event_key']:r for r in records}
    references, omitted = {}, []
    reference_events = set()
    for ref in catalog['references']:
        key = ref['event_key']
        record = by_key[key]
        if record['source'] != ref['source']:
            raise ValueError('Reference source provenance differs')
        retained, missing = reference_field_spans(key,chunk_cleaned_event(record).text,record['event'],ref['fields'])
        if (set(retained)|set(missing)) & (set(references)|set(omitted)):
            raise ValueError('Duplicate reference field')
        references.update(retained)
        omitted.extend(missing)
        reference_events.add('event:'+key)
    provenance = selector_provenance
    if provenance is None:
        provenance = {}
        for path in sorted(root.glob('provenance_*.json')):
            for part in json.loads(path.read_text()):
                if part['capture_id'] != capture or part['chunk_id'] in provenance:
                    raise ValueError('Provenance scope/duplicate')
                provenance[part['chunk_id']] = part
    if set(provenance) != set(chunks):
        raise ValueError('Incomplete provenance')
    formatted_cache = {}
    def evaluate(ids):
        spans = defaultdict(list)
        for key in ids:
            p = provenance[key]
            record = by_key[p['event_key']]
            if p['event_key'] not in formatted_cache:
                formatted_cache[p['event_key']] = chunk_cleaned_event(record).text
            if p['source'] != record['source'] or chunks[key].text != p['prefix']+formatted_cache[p['event_key']][p['start']:p['end']]:
                raise ValueError('Selected evidence/provenance differs')
            spans[p['event_key']].append((p['start'],p['end']))
        coverage = field_coverage(spans, references)
        events = {parent_event_id(key) for key in ids}
        selected_ids = set(ids)
        return {'reference_event_ids_hit':sorted(events & reference_events),
            'reference_event_ids_complete':sorted(e for e in reference_events if {c.chunk_id for c in siblings[e]} <= selected_ids),
            **coverage, 'evidence_probes':{name:name in coverage['complete_field_ids'] for name in references}}
    outcomes = []
    for row in selections:
        metric = {k:v for k,v in row.items() if k != 'context'}
        metric.update(evaluate(row['chunk_ids']))
        outcomes.append(metric)
        context_output.write(json.dumps({**metric,'context':row['context']})+'\n')
    context_output.flush()
    candidate_metrics = [{**r, **evaluate(r['chunk_ids'])} for r in candidates]
    groups = defaultdict(dict)
    for row in outcomes:
        groups[(row['query_id'],row['budget'])][row['arm']] = row
    paired = []
    for (query,budget), group in groups.items():
        for before, after in [('dense_only',a) for a in group if a!='dense_only'] + [('siblings','related_plus_siblings')]:
            paired.append({'capture_id':capture,'query_id':query,'budget':budget,'before':before,'after':after,
                           **compare_evidence(group[before],group[after])})
    return {'capture_id':capture,'index_id':root.name,'model':manifest['model'],'revision':manifest['revision'],
            'rankings_sha256':digest(rankings_path),'catalog_sha256':digest(catalog_path),
            'manifest_sha256':digest(root/'manifest.json'),'source_sha256':digest(source),
            'lexical_build_seconds':lexical_build_seconds,'link_build_seconds':link_build_seconds,
            'experimental_build_seconds':experimental_build_seconds,'selector_timings':timings,
            'reference_events':len(reference_events),'retained_reference_fields':len(references),
            'omitted_field_ids':omitted,'outcomes':outcomes,'candidates':candidate_metrics,'paired_changes':paired}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cases', required=True, type=Path)
    ap.add_argument('--output-dir', required=True, type=Path)
    ap.add_argument('--experimental-retrieval',action='store_true',help='E7 parent keywords and E8 filtered diversification, baseline index unchanged')
    args = ap.parse_args()
    cases = json.loads(args.cases.read_text())
    dev = set(development_capture_ids(Path('data/eval/splits/split_v1.csv')))
    if len(cases) != 7 or {c['capture_id'] for c in cases} != dev:
        raise ValueError('Exactly all seven frozen dev captures required')
    args.output_dir.mkdir(parents=True, exist_ok=False)
    summary = {'status':'running','started_at':datetime.now(timezone.utc).isoformat(),**git_state(),
        'platform':'local','reported_result':False,'gpu_hours':0,'budgets':BUDGETS,'cases':[],
        'cases_sha256':digest(args.cases),'script_sha256':digest(__file__),
        'protocol_sha256':digest('docs/E7_E8_EXPERIMENT_PROTOCOL.md' if args.experimental_retrieval else 'docs/E6_ALL_DEV_COMPARISON.md'),
        'experimental_retrieval':args.experimental_retrieval,
        'experimental_code_sha256':digest('scripts/experimental_search_arms.py') if args.experimental_retrieval else None,
        'query_sha256':digest('data/eval/queries/v0002_queries.jsonl'),
        'split_sha256':digest('data/eval/splits/split_v1.csv'),
        'code_sha256':{p:digest(p) for p in ('src/attack_rag/retrieval/context_expansion.py',
          'src/attack_rag/retrieval/related_events.py','src/attack_rag/retrieval/lexical.py','scripts/audit_reference_fields.py')},
        'caveat':'Exploratory non-exhaustive capture-wide fields, not per-query gold or accuracy. MiniLM proxy-token budgets, not Qwen. Cached replay times exclude vector search. No adoption.'}
    started = time.monotonic()
    def save():
        summary['wall_seconds'] = time.monotonic()-started
        save_json(args.output_dir/'summary.json', summary)
    save()
    try:
        questions = {r['query_id']:r for r in map(json.loads,Path('data/eval/queries/v0002_queries.jsonl').read_text().splitlines()) if r['capture_id'] in dev}
        if len(questions) != 48:
            raise ValueError('Expected 48 frozen dev queries')
        from transformers import AutoTokenizer
        first = json.loads((Path(cases[0]['index_dir'])/'manifest.json').read_text())
        tokenizer = AutoTokenizer.from_pretrained(first['model'],revision=first['revision'],local_files_only=True)
        experimental_embedder = None
        if args.experimental_retrieval:
            from attack_rag.retrieval.embed import build_embedder
            experimental_embedder = build_embedder({'model':first['model'],'revision':first['revision'],'device':'cpu','local_files_only':True})
        with (args.output_dir/'contexts.jsonl').open('x') as output:
            for case in cases:
                m = json.loads((Path(case['index_dir'])/'manifest.json').read_text())
                if any(m[k] != first[k] for k in ('model','revision')):
                    raise ValueError('Mixed model versions')
                summary['cases'].append(run_case(case,questions,tokenizer,output,experimental_embedder))
                save()
                print(f"Completed fixed-method replay {len(summary['cases'])}/7",flush=True)
        summary['status'] = 'completed'
    except BaseException as error:
        summary.update(status='failed',error=str(error))
        raise
    finally:
        save()


if __name__ == '__main__':
    main()
