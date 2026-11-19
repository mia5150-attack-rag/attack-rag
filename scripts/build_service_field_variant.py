"""Role in the study: a retrieval experiment on the development captures. It builds a separate copy of the
index text with additional event fields kept, to test whether they help. Experimental: it produces no
reported number, and no method tested here was adopted (docs/RETRIEVAL_IMPROVEMENT_LOG.md).

Dev-only copy-on-write field-retention experiment; never alter baseline policy.
"""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import time
from attack_rag.ingest.chunk import read_cleaned_events, chunk_cleaned_event
from attack_rag.ingest.token_split import split_chunk
from attack_rag.ingest.index_runtime import development_capture_ids, git_state
from attack_rag.retrieval.embed import build_embedder
from attack_rag.retrieval.store import ChromaStore
from index_cleaned_otrf import save_json, file_hash

EXTRA_FIELDS = ('ServiceFileName','ImagePath')


def variant_chunk(record):
    chunk = chunk_cleaned_event(record)
    extra = []
    for field in EXTRA_FIELDS:
        value = record['event'].get(field)
        if value is not None and value != '':
            rendered = json.dumps(value,ensure_ascii=False,sort_keys=True) if isinstance(value,(dict,list)) else str(value)
            extra.append(field+': '+rendered)
    return replace(chunk,text=chunk.text+'\n'+'\n'.join(extra)) if extra else chunk


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cases',required=True,type=Path)
    ap.add_argument('--output-root',required=True,type=Path)
    a = ap.parse_args()
    cases = json.loads(a.cases.read_text())
    dev = set(development_capture_ids(Path('data/eval/splits/split_v1.csv')))
    if len(cases)!=7 or {c['capture_id'] for c in cases}!=dev:
        raise ValueError('Exactly seven frozen dev captures required')
    size = sum(p.stat().st_size for c in cases for p in Path(c['index_dir']).rglob('*') if p.is_file())
    free = shutil.disk_usage(a.output_root.parent).free
    if free < 2*size+8*1024**3:
        raise RuntimeError('Insufficient space for copy, growth allowance and 8-GiB reserve')
    a.output_root.mkdir(exist_ok=False)
    summary = {'status':'running',**git_state(),'started_at':datetime.now(timezone.utc).isoformat(),
        'free_bytes_before':free,'baseline_bytes':size,'extra_fields':EXTRA_FIELDS,'cases':[],
        'script_sha256':file_hash(Path(__file__)),'protocol_sha256':file_hash(Path('docs/E7_E8_EXPERIMENT_PROTOCOL.md')),
        'scope':'dev only; experimental, not adopted; local CPU; no timestamp changes','gpu_hours':0}
    started = time.monotonic()
    embedder = None
    loaded_model = None
    try:
        for case in cases:
            capture = case['capture_id']
            origin = Path(case['index_dir'])
            manifest = json.loads((origin/'manifest.json').read_text())
            cp = json.loads((origin/'checkpoint.json').read_text())
            if cp['status']!='complete' or cp['captures']!=[capture]:
                raise ValueError('Completed dev-only source index required')
            for path, sha in manifest['code'].items():
                if path.startswith('src/') and file_hash(Path(path))!=sha:
                    raise ValueError('Baseline formatting policy changed')
            source = Path('data/processed/otrf')/(capture+'.jsonl')
            if file_hash(source)!=manifest['sources'][str(source)]:
                raise ValueError('Source hash changed')
            changes = {}
            for record in read_cleaned_events(source):
                if record['capture_id']!=capture:
                    raise ValueError('Source scope mismatch')
                if any(record['event'].get(f) not in (None,'') for f in EXTRA_FIELDS):
                    changes[record['event_key']] = record
            identity = {**manifest,'policy':'cleaned-expanded-v1+service-paths-experimental-v1',
                'experimental_fields':EXTRA_FIELDS,'variant_script_sha256':summary['script_sha256'],
                'baseline_manifest_sha256':file_hash(origin/'manifest.json'),'baseline_index_id':origin.name,
                'runtime':{**git_state(),'runtime_platform':'local','embedding_device':'cpu'},
                'embedding_reuse':'copied unchanged database; re-embed changed events only'}
            name = hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:16]
            directory = a.output_root/name
            if shutil.disk_usage(a.output_root).free < 8*1024**3:
                raise RuntimeError('Under 8 GiB free; stop before copying')
            shutil.copytree(origin,directory)
            # Historical baseline manifests/smokes remain historical; replace active metadata.
            save_json(directory/'manifest.json',identity)
            state = {**cp,'status':'building','baseline_index_id':origin.name,'changed_events':len(changes)}
            save_json(directory/'checkpoint.json',state)
            store = ChromaStore(str(directory/'chroma'),'cleaned_events')
            if store.collection.count()!=cp['committed_parts']:
                raise ValueError('Copied index count differs')
            before_ids = set(store.collection.get(where={'capture_id':capture},include=[])['ids'])
            if len(before_ids)!=cp['committed_parts']:
                raise ValueError('Copied index scope differs')
            changed_parents = {'event:'+k for k in changes}
            old_ids = {key for key in before_ids if key.partition(':part:')[0] in changed_parents}
            if changes and {k.partition(':part:')[0] for k in old_ids}!={'event:'+k for k in changes}:
                raise ValueError('Changed source event absent from baseline')
            for path in sorted(directory.glob('provenance_*.json')):
                parts = json.loads(path.read_text())
                if any(p['capture_id']!=capture for p in parts):
                    raise ValueError('Copied provenance is not dev-capture scoped')
                kept = [p for p in parts if p['event_key'] not in changes]
                if len(kept)!=len(parts): save_json(path,kept)
            new_parts, provenance = [], []
            if changes:
                if embedder is None:
                    embedder = build_embedder({'model':manifest['model'],'revision':manifest['revision'],'device':'cpu','local_files_only':True})
                    loaded_model = (manifest['model'],manifest['revision'])
                if loaded_model!=(manifest['model'],manifest['revision']):
                    raise ValueError('Mixed model revisions')
                count = lambda text:len(embedder.model.tokenizer(text,truncation=False,verbose=False)['input_ids'])
                for key, record in sorted(changes.items()):
                    chunk = variant_chunk(record)
                    for part in split_chunk(chunk,count,256,128):
                        new_parts.append(part.chunk)
                        provenance.append({'chunk_id':part.chunk.chunk_id,'event_key':key,'capture_id':capture,
                            'source':record['source'],'start':part.start,'end':part.end,'prefix':part.prefix,'tokens':count(part.chunk.text)})
                # All deletions target resolved IDs in the newly copied database only.
                for offset in range(0,len(old_ids),512):
                    store.collection.delete(ids=sorted(old_ids)[offset:offset+512])
                for offset in range(0,len(new_parts),128):
                    batch = new_parts[offset:offset+128]
                    store.add(batch,embedder.embed([c.text for c in batch]))
                save_json(directory/'provenance_variant.json',provenance)
            expected = (before_ids-old_ids)|{c.chunk_id for c in new_parts}
            actual = set(store.collection.get(where={'capture_id':capture},include=[])['ids'])
            if actual!=expected or store.collection.count()!=len(expected):
                raise ValueError('Variant stored-ID reconciliation failed')
            for offset in range(0,len(new_parts),512):
                batch = new_parts[offset:offset+512]
                got = store.collection.get(ids=[c.chunk_id for c in batch],include=['documents','metadatas'])
                lookup = {k:(t,m) for k,t,m in zip(got['ids'],got['documents'],got['metadatas'])}
                if any(lookup.get(c.chunk_id)!=(c.text,dict(c.metadata)) for c in batch):
                    raise ValueError('Variant evidence round-trip failed')
            state.update(status='complete',committed_parts=len(expected),reused_parts=len(before_ids-old_ids),
                         removed_parts=len(old_ids),newly_embedded_parts=len(new_parts),
                         batches=len(list(directory.glob('provenance_*.json'))))
            save_json(directory/'checkpoint.json',state)
            if file_hash(origin/'manifest.json')!=identity['baseline_manifest_sha256'] or json.loads((origin/'checkpoint.json').read_text())!=cp:
                raise ValueError('Baseline changed during copy')
            if embedder is None:
                embedder = build_embedder({'model':manifest['model'],'revision':manifest['revision'],'device':'cpu','local_files_only':True})
                loaded_model = (manifest['model'],manifest['revision'])
            if loaded_model!=(manifest['model'],manifest['revision']):
                raise ValueError('Mixed model revisions')
            reopened = ChromaStore(str(directory/'chroma'),'cleaned_events')
            hits = reopened.query(embedder.embed(['What activity occurred on the host?'])[0],5,[capture])
            if not hits or any(h.chunk.capture_id!=capture for h in hits):
                raise ValueError('Variant smoke search scope/empty failure')
            save_json(directory/'retrieval_smoke.json',{'index_id':name,'experimental':True,'capture_id':capture,
                'returned':len(hits),'scope_verified':True,'caveat':'Technical smoke, not retrieval quality.'})
            result = {'capture_id':capture,'index_dir':str(directory),'baseline_index_dir':str(origin),
                      'events':cp['events'],'changed_events':len(changes),'parts':len(expected),
                      'newly_embedded_parts':len(new_parts),'reused_parts':len(before_ids-old_ids)}
            summary['cases'].append(result)
            save_json(a.output_root/'summary.json',summary)
            print(f"Variant {len(summary['cases'])}/7: {len(changes)} changed events, {len(new_parts)} new embeddings",flush=True)
        summary['status']='completed'
    except BaseException as error:
        summary.update(status='failed',error=str(error))
        raise
    finally:
        summary.update(wall_seconds=time.monotonic()-started,free_bytes_after=shutil.disk_usage(a.output_root).free)
        save_json(a.output_root/'summary.json',summary)


if __name__=='__main__': main()
