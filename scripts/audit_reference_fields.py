"""Role in the study: a diagnostic from the retrieval experiments on the development captures. It checks which
reference event fields the retrieved log chunks contain. Experimental: it produces no reported number, and
no method tested here was adopted (docs/RETRIEVAL_IMPROVEMENT_LOG.md).

Private post-selection field-span audit using an explicit diagnostic catalog.

Catalog is evaluator-only, never a retrieval input. References are non-exhaustive
and not per-query answer keys; time-window applicability needs human review.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from attack_rag.ingest.chunk import read_cleaned_events, chunk_cleaned_event
from attack_rag.ingest.index_runtime import development_capture_ids
from audit_command_coverage import covered_characters
from validate_dev_retrieval import digest


def field_span(text, field, value):
    rendered = json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (dict, list)) else str(value)
    needle = field+': '+rendered
    # Match a field at the start of its line, not a substring in another field.
    start = 0
    while True:
        start = text.find(needle, start)
        if start < 0:
            raise ValueError('Reference field missing from formatted evidence')
        if start == 0 or text[start-1] == '\n':
            return start, start+len(needle)
        start += 1


def field_coverage(selected, references):
    complete, partial = [], []
    for name, ref in references.items():
        size = covered_characters(selected.get(ref['event_key'], ()), ref['start'], ref['end'])
        if size == ref['end']-ref['start']:
            complete.append(name)
        elif size:
            partial.append(name)
    return {'complete_field_ids': sorted(complete), 'partial_field_ids': sorted(partial)}


def reference_field_spans(key, formatted, event, fields):
    retained, omitted = {}, []
    for field in fields:
        value = event[field]  # Missing SOURCE field is a catalog error, not omission.
        name = key+':'+field
        try:
            start, end = field_span(formatted, field, value)
        except ValueError:
            omitted.append(name)
        else:
            retained[name] = {'event_key':key, 'start':start, 'end':end}
    return retained, omitted


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--catalog', type=Path, required=True)
    ap.add_argument('--index-dir', type=Path, required=True)
    ap.add_argument('--rankings', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    a = ap.parse_args()
    catalog = json.loads(a.catalog.read_text())
    capture = catalog['capture_id']
    if capture not in development_capture_ids(Path('data/eval/splits/split_v1.csv')):
        raise ValueError('Only development references allowed')
    manifest = json.loads((a.index_dir/'manifest.json').read_text())
    checkpoint = json.loads((a.index_dir/'checkpoint.json').read_text())
    baseline = json.loads((a.rankings.parent/'summary.json').read_text())
    if checkpoint['status'] != 'complete' or baseline['status'] != 'completed' or baseline['index_id'] != a.index_dir.name:
        raise ValueError('Completed matching index/baseline required')
    for name, sha in manifest['code'].items():
        if name.startswith('src/') and digest(name) != sha:
            raise ValueError('Indexed policy changed')
    source = Path('data/processed/otrf')/(capture+'.jsonl')
    if digest(source) != catalog['source_sha256'] or digest(source) != manifest['sources'][str(source)]:
        raise ValueError('Source/catalog hashes differ')
    rows = {r['event_key']: r for r in read_cleaned_events(source)}
    if any(r['capture_id'] != capture for r in rows.values()):
        raise ValueError('Source scope mismatch')
    formatted = {}
    def text(key):
        if key not in formatted:
            formatted[key] = chunk_cleaned_event(rows[key]).text
        return formatted[key]
    refs, omitted = {}, []
    for ref in catalog['references']:
        key = ref['event_key']
        if rows[key]['source'] != ref['source']:
            raise ValueError('Reference provenance differs')
        retained, missing = reference_field_spans(key, text(key), rows[key]['event'], ref['fields'])
        if (set(retained) | set(missing)) & (set(refs) | set(omitted)):
            raise ValueError('Duplicate reference field')
        refs.update(retained)
        omitted.extend(missing)
    if not refs and not omitted:
        raise ValueError('Empty reference catalog')
    provenance = {}
    for path in sorted(a.index_dir.glob('provenance_*.json')):
        for part in json.loads(path.read_text()):
            if part['capture_id'] != capture or part['chunk_id'] in provenance:
                raise ValueError('Provenance scope/duplicate')
            provenance[part['chunk_id']] = part
    output = {'capture_id':capture, 'index_id':a.index_dir.name, 'script_sha256':digest(__file__),
              'catalog_sha256':digest(a.catalog), 'rankings_sha256':digest(a.rankings),
              'reference_events':len(catalog['references']), 'reference_fields':len(refs)+len(omitted),
              'retained_reference_fields':len(refs), 'omitted_formatted_field_ids':sorted(omitted),
              'caveat':'Non-exhaustive diagnostic references, not query-specific relevance gold; human/time review pending.',
              'outcomes':[]}
    reference_keys = {r['event_key'] for r in catalog['references']}
    for line in a.rankings.read_text().splitlines():
        row = json.loads(line)
        if not row['query_id'].startswith(capture+':'):
            raise ValueError('Query scope mismatch')
        selected = defaultdict(list)
        for hit in row['hits']:
            p = provenance[hit['id']]
            if hit['metadata']['capture_id'] != capture or hit['text'] != p['prefix']+text(p['event_key'])[p['start']:p['end']]:
                raise ValueError('Stored text/provenance mismatch')
            selected[p['event_key']].append((p['start'], p['end']))
        output['outcomes'].append({'query_id':row['query_id'], 'k':row['k'],
            'reference_event_keys_hit':sorted(set(selected)&reference_keys), **field_coverage(selected, refs),
            'hosts':dict(Counter(h['metadata'].get('host') for h in row['hits'])),
            'sources':dict(Counter(h['metadata'].get('log_source') for h in row['hits']))})
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('x') as stream:
        json.dump(output, stream, indent=2)
        stream.write('\n')
    print(f"Audited {len(output['outcomes'])} searches: {len(refs)} retained reference fields, {len(omitted)} omitted before retrieval", flush=True)


if __name__ == '__main__':
    main()
