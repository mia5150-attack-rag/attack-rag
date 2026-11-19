"""Role in the study: retrieval experiment E4. It tests keyword search (BM25) merged with vector search on
development captures. Experimental: it produces no reported number, and no method tested here was adopted
(docs/RETRIEVAL_IMPROVEMENT_LOG.md).

E4: fixed BM25/RRF replay on three reviewed dev captures. Private outputs only.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import time

from attack_rag.ingest.chunk import read_cleaned_events,chunk_cleaned_event
from attack_rag.ingest.index_runtime import development_capture_ids,git_state
from attack_rag.retrieval.store import ChromaStore
from attack_rag.retrieval.lexical import BM25Index,reciprocal_rank_fusion
from attack_rag.retrieval.context_expansion import pack_context,render_context
from attack_rag.schemas import LogChunk
from audit_command_coverage import command_coverage
from validate_dev_retrieval import digest
from experiment_sibling_context import metrics as pilot_metrics
from attack_rag.eval.retrieval_regression import compare_evidence

CASES = (
    ('SDWIN-201018195009','data/processed/dev_validation_trial_index/2a60da9de6238835',
     'runs/dev_validation_trial_final_20261107','command_audit_e4.json'),
    ('SDWIN-191027223020','data/processed/dev_review_index/b686e16d4e37a7d0',
     'runs/dev_review_191027_20261107','command_audit_final.json'),
    ('SDWIN-190518213907','data/processed/dev_review_index/4e1ab45a4d4b089a',
     'runs/dev_review_190518_20261107','command_audit_final.json'),
)


def changes(before,after):
    result={}
    for key in ('reference_event_keys_hit','complete_reference_keys'):
        old,new=set(before[key]),set(after[key])
        result[key]={'gained':sorted(new-old),'lost':sorted(old-new)}
    result['has_gain']=any(x['gained'] for x in result.values())
    result['has_loss']=any(x['lost'] for x in result.values() if isinstance(x,dict))
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output-dir',type=Path,required=True)
    a=ap.parse_args()
    a.output_dir.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    summary={'experiment':'E4','status':'running','started_at':datetime.now(timezone.utc).isoformat(),
             **git_state(),'platform':'local','gpu_hours':0,'reported_result':False,
             'protocol_sha256':digest('docs/E4_HYBRID_PROTOCOL.md'),
             'script_sha256':digest(__file__),'lexical_sha256':digest('src/attack_rag/retrieval/lexical.py'),
             'packer_sha256':digest('src/attack_rag/retrieval/context_expansion.py'),
             'evaluator_sha256':digest('scripts/audit_command_coverage.py'),
             'query_sha256':digest('data/eval/queries/v0002_queries.jsonl'),
             'split_sha256':digest('data/eval/splits/split_v1.csv'),
             'settings':{'bm25_k1':1.2,'bm25_b':0.75,'rrf_constant':60,'branch_top_k':50,
                         'final_top_k':50,'budgets':[1024,2048,4096],
                         'token_unit':'pinned MiniLM tokenizer proxy, not Qwen'},
             'cases':[],'candidate_outcomes':[],'context_outcomes':[],'paired_changes':[]}
    def save():
        summary['wall_seconds']=round(time.monotonic()-start,3)
        (a.output_dir/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    save()
    try:
        dev=development_capture_ids(Path('data/eval/splits/split_v1.csv'))
        questions={q['query_id']:q for q in (json.loads(l) for l in Path('data/eval/queries/v0002_queries.jsonl').read_text().splitlines()) if q['capture_id'] in dev}
        selections=[]
        candidate_records=[]
        datasets={}
        tokenizer=None
        for capture,index_path,run_path,audit_name in CASES:
            if capture not in dev:
                raise ValueError('Held-out capture blocked')
            root,run=Path(index_path),Path(run_path)
            manifest=json.loads((root/'manifest.json').read_text())
            checkpoint=json.loads((root/'checkpoint.json').read_text())
            origin=json.loads((run/'summary.json').read_text())
            if checkpoint['status']!='complete' or checkpoint['captures']!=[capture]:
                raise ValueError('Completed single-dev-capture index required')
            if origin['status']!='completed' or origin['index_id']!=root.name or any(origin[k]!=manifest[k] for k in ('model','revision')):
                raise ValueError('Dense source/index/model mismatch')
            for package,expected in manifest['packages'].items():
                if version(package)!=expected:
                    raise ValueError('Package mismatch: '+package)
            for name,sha in manifest['code'].items():
                if name.startswith('src/') and digest(name)!=sha:
                    raise ValueError('Indexed source policy changed')
            if tokenizer is None:
                from transformers import AutoTokenizer
                tokenizer=AutoTokenizer.from_pretrained(manifest['model'],revision=manifest['revision'],local_files_only=True)
                summary.update(model=manifest['model'],revision=manifest['revision'])
            elif any(summary[k]!=manifest[k] for k in ('model','revision')):
                raise ValueError('Mixed embedding/tokenizer versions')
            count=lambda text:len(tokenizer(text,add_special_tokens=True,truncation=False,verbose=False)['input_ids'])
            store=ChromaStore(str(root/'chroma'),'cleaned_events')
            if store.collection.count()!=checkpoint['committed_parts']:
                raise ValueError('Stored count mismatch')
            data=store.collection.get(where={'capture_id':capture},include=['documents','metadatas'])
            if len(data['ids'])!=checkpoint['committed_parts']:
                raise ValueError('Unexpected capture membership')
            chunks={key:LogChunk(key,meta['capture_id'],text,meta) for key,text,meta in zip(data['ids'],data['documents'],data['metadatas'])}
            index_start=time.monotonic()
            lexical=BM25Index(list(chunks.values()),k1=1.2,b=0.75)
            build_seconds=time.monotonic()-index_start
            rows=[json.loads(l) for l in (run/'retrieved_evidence.jsonl').read_text().splitlines()]
            rows=[r for r in rows if r['k']==50]
            if len(rows)!=6 or len({r['query_id'] for r in rows})!=6:
                raise ValueError('Six frozen questions required per case')
            for row in rows:
                question=questions[row['query_id']]
                if question['capture_id']!=capture:
                    raise ValueError('Question/capture mismatch')
                dense=[]
                for h in row['hits']:
                    c=chunks[h['id']]
                    if c.text!=h['text'] or dict(c.metadata)!=h['metadata']:
                        raise ValueError('Saved dense evidence mismatch')
                    dense.append(c.chunk_id)
                if len(dense)!=50 or len(set(dense))!=50:
                    raise ValueError('Expected 50 unique dense candidates')
                lexical_start=time.monotonic()
                keyword=[key for key,score in lexical.query(question['text'],50)]
                hybrid=reciprocal_rank_fusion([dense,keyword],50,60)
                lexical_seconds=time.monotonic()-lexical_start
                for arm,ids in (('dense_only',dense),('lexical_only',keyword),('hybrid_rrf',hybrid)):
                    ranked=[chunks[key] for key in ids]
                    base={'capture_id':capture,'query_id':question['query_id'],'use':question['use'],'arm':arm}
                    candidate_records.append({**base,'ids':ids})
                    for budget in summary['settings']['budgets']:
                        selected,tokens,skipped=pack_context(ranked,count,budget)
                        selections.append({**base,'budget':budget,'tokens':tokens,'chunk_ids':[c.chunk_id for c in selected],
                                           'context':render_context(selected),'skipped_chunk_ids':skipped})
                summary.setdefault('lexical_query_seconds',{})[question['query_id']]=lexical_seconds
            datasets[capture]=(root,run,audit_name,manifest)
            summary['cases'].append({'capture_id':capture,'index_id':root.name,'stored_parts':len(chunks),
                                     'rankings_sha256':digest(run/'retrieved_evidence.jsonl'),
                                     'lexical_build_seconds':build_seconds})
            save()
            print(f"Selected contexts for dev capture {len(summary['cases'])}/3",flush=True)
        # All candidate/context selection is complete BEFORE reference catalogs are read.
        evaluators={}
        for capture,(root,run,audit_name,manifest) in datasets.items():
            path=Path('data/processed/otrf')/(capture+'.jsonl')
            if digest(path)!=manifest['sources'][str(path)]:
                raise ValueError('Source hash mismatch')
            catalog=json.loads((run/audit_name).read_text())
            if catalog['capture_id']!=capture or catalog['source_sha256']!=digest(path):
                raise ValueError('Evaluator catalog mismatch')
            wanted={(r['archive_sha256'],r['member_index'],r['line']) for r in catalog['reference_source_rows']}
            references={}
            for record in read_cleaned_events(path):
                r=record['source']
                if (r['archive_sha256'],r['member_index'],r['line']) not in wanted:
                    continue
                text=chunk_cleaned_event(record).text
                needle='CommandLine: '+record['event']['CommandLine']
                pos=text.find(needle)
                if pos<0:
                    raise ValueError('Command reference not preserved')
                references[record['event_key']]={'start':pos,'end':pos+len(needle)}
            if len(references)!=catalog['reference_events']:
                raise ValueError('Reference count mismatch')
            parts={p['chunk_id']:p for f in sorted(root.glob('provenance_*.json')) for p in json.loads(f.read_text())}
            evaluators[capture]=(parts,references)
            summary.setdefault('reference_catalog_sha256',{})[capture]=digest(run/audit_name)
        def evaluate(capture,ids):
            parts,refs=evaluators[capture]
            spans=defaultdict(list)
            for key in ids:
                p=parts[key]
                if p['capture_id']!=capture:
                    raise ValueError('Evaluator provenance scope mismatch')
                spans[p['event_key']].append((p['start'],p['end']))
            return {**command_coverage(spans,refs),'reference_event_keys_hit':sorted(set(spans)&set(refs)),
                    'reference_count':len(refs),'chunks':len(ids)}
        for row in candidate_records:
            summary['candidate_outcomes'].append({**row,**evaluate(row['capture_id'],row['ids'])})
        with (a.output_dir/'contexts.jsonl').open('x') as f:
            for row in selections:
                metrics=evaluate(row['capture_id'],row['chunk_ids'])
                summary['context_outcomes'].append({k:v for k,v in {**row,**metrics}.items() if k not in ('context','skipped_chunk_ids')})
                f.write(json.dumps({**row,**metrics})+'\n')
        (a.output_dir/'candidates.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in candidate_records))
        for stage,rows in (('candidates',summary['candidate_outcomes']),('contexts',summary['context_outcomes'])):
            grouped=defaultdict(dict)
            for row in rows:
                grouped[(row['query_id'],row.get('budget'))][row['arm']]=row
            for (query,budget),group in grouped.items():
                for before,after in (('dense_only','lexical_only'),('dense_only','hybrid_rrf'),('lexical_only','hybrid_rrf')):
                    old,new=group[before],group[after]
                    summary['paired_changes'].append({'stage':stage,'query_id':query,'capture_id':old['capture_id'],
                        'use':old['use'],'budget':budget,'before':before,'after':after,**changes(old,new),
                        'dropped_context_ids':sorted(set(old.get('chunk_ids',old.get('ids',[])))-set(new.get('chunk_ids',new.get('ids',[]))))})
        # Secondary compatibility check added after the first E4 run. It cannot
        # change ranking/packing; retain it explicitly as post-hoc diagnostics.
        pilot=CASES[0][0]
        root=Path(CASES[0][1])
        pstore=ChromaStore(str(root/'chroma'),'cleaned_events')
        pdata=pstore.collection.get(where={'capture_id':pilot},include=['documents','metadatas'])
        pc={key:LogChunk(key,meta['capture_id'],text,meta) for key,text,meta in zip(pdata['ids'],pdata['documents'],pdata['metadatas'])}
        groups=defaultdict(list)
        for c in pc.values():groups[c.chunk_id.partition(':part:')[0]].append(c)
        refs={}
        probes=defaultdict(set)
        for r in read_cleaned_events(Path('data/processed/otrf')/(pilot+'.jsonl')):
            line=r['source']['line']
            if r['source']['member_index']!=0 or line not in {17,74,75,76,83,107}:continue
            key='event:'+r['event_key']
            refs[key]=[c.chunk_id for c in groups[key]]
            for c in groups[key]:
                text=c.text.lower()
                if line in {17,107} and 'minidump' in text and 'comsvcs.dll' in text:probes['launch_command'].add(c.chunk_id)
                if line==75 and 'targetfilename:' in text and 'lsass-comsvcs.dmp' in text:probes['dump_file_creation'].add(c.chunk_id)
                if line in {74,76} and 'calltrace' in text and 'comsvcs.dll' in text:probes['access_call_trace'].add(c.chunk_id)
                if line==83 and 'imageloaded:' in text and 'comsvcs.dll' in text:probes['module_load'].add(c.chunk_id)
        if len(refs)!=6 or len(probes)!=4:raise ValueError('Secondary pilot references changed')
        secondary=[]
        for row in selections:
            if row['capture_id']==pilot:
                secondary.append({'query_id':row['query_id'],'budget':row['budget'],'arm':row['arm'],
                                  **pilot_metrics([pc[key] for key in row['chunk_ids']],refs,probes)})
        paired=[]
        by_query=defaultdict(dict)
        for r in secondary:by_query[(r['query_id'],r['budget'])][r['arm']]=r
        for (query,budget),group in by_query.items():
            paired.append({'query_id':query,'budget':budget,**compare_evidence(group['dense_only'],group['hybrid_rrf'])})
        old=[json.loads(l) for l in Path('runs/sibling_context_20261107_repeat/contexts.jsonl').read_text().splitlines()]
        prior={(r['query_id'],r['budget']):(r['chunk_ids'],r['context'],r['tokens']) for r in old if r['arm']=='dense_only'}
        current={(r['query_id'],r['budget']):(r['chunk_ids'],r['context'],r['tokens']) for r in selections if r['capture_id']==pilot and r['arm']=='dense_only'}
        if prior!=current:raise ValueError('Earlier pilot dense controls changed')
        summary['secondary_pilot_audit']={'post_hoc':True,'prior_dense_contexts_identical':True,
                                          'outcomes':secondary,'hybrid_vs_dense':paired}
        summary.update(status='completed',caveat='Three explored dev captures, no incident queries; small non-exhaustive command references, not accuracy or exhaustive recall. Dense rankings replayed; no end-to-end latency or Qwen result. Secondary pilot audit is post-hoc. No policy adopted.')
    except BaseException as error:
        summary.update(status='failed',error=str(error))
        raise
    finally:
        save()
    print(f"Completed {len(summary['context_outcomes'])} private contexts and {len(summary['candidate_outcomes'])} candidate lists")


if __name__=='__main__':
    main()
