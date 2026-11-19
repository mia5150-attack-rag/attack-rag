"""Role in the study: a diagnostic from the retrieval experiments on the development captures. It checks how
much of the command-line evidence the retrieved log chunks cover. Experimental: it produces no reported
number, and no method tested here was adopted (docs/RETRIEVAL_IMPROVEMENT_LOG.md).

Evaluator-only command-field coverage for user-selected dev diagnostic terms.

Terms select non-exhaustive source references AFTER search; never feed retrieval.
Reference events/commands are not technique labels or query-specific answer keys.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from attack_rag.ingest.chunk import read_cleaned_events, chunk_cleaned_event
from attack_rag.ingest.index_runtime import development_capture_ids
from validate_dev_retrieval import digest


def covered_characters(intervals, start, end):
    clipped=sorted((max(start,a),min(end,b)) for a,b in intervals if a<end and b>start)
    total,position=0,start
    for a,b in clipped:
        if b>position:
            total+=b-max(a,position)
            position=b
    return total


def command_coverage(selected, references):
    complete,partial=[],[]
    for key,ref in references.items():
        covered=covered_characters(selected.get(key,()),ref['start'],ref['end'])
        if covered==ref['end']-ref['start']:
            complete.append(key)
        elif covered:
            partial.append(key)
    return {'reference_events_hit':len(set(selected)&set(references)),
            'complete_command_fields':len(complete),'partial_command_fields':len(partial),
            'complete_reference_keys':complete,'partial_reference_keys':partial}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--capture-id',required=True)
    ap.add_argument('--index-dir',required=True,type=Path)
    ap.add_argument('--rankings',required=True,type=Path)
    ap.add_argument('--term',action='append',required=True)
    ap.add_argument('--output',required=True,type=Path)
    a=ap.parse_args()
    if a.capture_id not in development_capture_ids(Path('data/eval/splits/split_v1.csv')):
        raise ValueError('Only development captures allowed')
    if any(not term.strip() for term in a.term):
        raise ValueError('Empty reference term')
    manifest=json.loads((a.index_dir/'manifest.json').read_text())
    origin=json.loads((a.rankings.parent/'summary.json').read_text())
    if origin['status']!='completed' or origin['index_id']!=a.index_dir.name:
        raise ValueError('Completed matching validation run required')
    for name,sha in manifest['code'].items():
        if name.startswith('src/') and digest(name)!=sha:
            raise ValueError('Indexed formatting policy changed')
    path=Path('data/processed/otrf')/(a.capture_id+'.jsonl')
    if digest(path)!=manifest['sources'][str(path)]:
        raise ValueError('Source hash mismatch')
    rows={r['event_key']:r for r in read_cleaned_events(path)}
    if any(r['capture_id']!=a.capture_id for r in rows.values()):
        raise ValueError('Out-of-scope source')
    provenance={}
    for p in sorted(a.index_dir.glob('provenance_*.json')):
        for part in json.loads(p.read_text()):
            if part['capture_id']!=a.capture_id or part['chunk_id'] in provenance:
                raise ValueError('Invalid provenance scope/duplicate')
            provenance[part['chunk_id']]=part
    formatted={}
    def event_text(key):
        if key not in formatted:
            formatted[key]=chunk_cleaned_event(rows[key]).text
        return formatted[key]
    refs={}
    for key,row in rows.items():
        cmd=row['event'].get('CommandLine')
        if row['canonical'].get('event_id') not in (1,4688) or not isinstance(cmd,str):
            continue
        if not any(term.casefold() in cmd.casefold() for term in a.term):
            continue
        needle='CommandLine: '+cmd
        start=event_text(key).find(needle)
        if start<0:
            raise ValueError('Reference command missing from formatted text')
        refs[key]={'source':row['source'],'start':start,'end':start+len(needle)}
    if not refs:
        raise ValueError('No source reference commands found')
    output={'capture_id':a.capture_id,'index_id':a.index_dir.name,'terms':a.term,
            'reference_events':len(refs),'reference_source_rows':[r['source'] for r in refs.values()],
            'source_sha256':digest(path),'rankings_sha256':digest(a.rankings),
            'script_sha256':digest(__file__),'outcomes':[],
            'caveat':'Exploratory non-exhaustive command references, not per-query relevance gold or attribution scores.'}
    for line in a.rankings.read_text().splitlines():
        r=json.loads(line)
        if not r['query_id'].startswith(a.capture_id+':'):
            raise ValueError('Out-of-scope query')
        selected=defaultdict(list)
        for hit in r['hits']:
            p=provenance[hit['id']]
            expected=p['prefix']+event_text(p['event_key'])[p['start']:p['end']]
            if hit['text']!=expected or hit['metadata']['capture_id']!=a.capture_id:
                raise ValueError('Returned text/provenance mismatch')
            selected[p['event_key']].append((p['start'],p['end']))
        output['outcomes'].append({'query_id':r['query_id'],'k':r['k'],
            **command_coverage(selected,refs),
            'hosts':dict(Counter(h['metadata'].get('host') for h in r['hits'])),
            'sources':dict(Counter(h['metadata'].get('log_source') for h in r['hits']))})
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x') as f:
        json.dump(output,f,indent=2)
        f.write('\n')
    print(f"Audited {len(output['outcomes'])} retrieval outputs against {len(refs)} source command references; saved private output")


if __name__=='__main__':
    main()
