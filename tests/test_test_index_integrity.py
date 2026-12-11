"""What these tests check: the acceptance check of the test index (scripts/validate_test_index_integrity.py) runs
without any search, and the unattended build job (scripts/run_kaggle_test_index_unattended.py) never starts an
evaluation run (D5, D19). They run without the project's capture data, a model or a GPU.
"""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from scripts import validate_test_index_integrity as integrity


@pytest.mark.parametrize('fault', [None, 'ids', 'text', 'vector', 'tokens', 'hash'])
def test_engineering_acceptance_without_search(tmp_path, monkeypatch, fault):
    fixture = Path(__file__).parent / 'fixtures/cleaned_events_v1/cleaned_sample.jsonl'
    first = fixture.read_text().splitlines()[0]
    record = json.loads(first)
    capture = record['capture_id']
    cleaned, index = tmp_path / 'cleaned', tmp_path / 'index'
    cleaned.mkdir()
    index.mkdir()
    source = cleaned / (capture + '.jsonl')
    source.write_text(first + '\n')
    count = lambda text: len(text.split()) + 2
    parts = integrity.split_chunk(integrity.chunk_cleaned_event(record), count, 256, 128)
    ids = [part.chunk.chunk_id for part in parts]
    manifest = {'model': 'fixture', 'revision': '1110a243fdf4706b3f48f1d95db1a4f5529b4d41',
                'sources': {str(source): integrity.digest(source)}, 'code': {}, 'packages': {}}
    if fault == 'hash':
        manifest['sources'][str(source)] = 'wrong'
    (index / 'manifest.json').write_text(json.dumps(manifest))
    (index / 'checkpoint.json').write_text(json.dumps({'status': 'complete', 'captures': [capture],
        'max_tokens': 256, 'dimensions': 384, 'committed_parts': len(parts), 'events': 1}))
    (index / 'provenance_000000.json').write_text(json.dumps([
        {'capture_id': capture, 'tokens': 257 if fault == 'tokens' else count(p.chunk.text)} for p in parts]))

    class Collection:
        def count(self):
            return len(parts)

        def get(self, **kwargs):
            if 'where' in kwargs:
                return {'ids': ['wrong'] if fault == 'ids' else ids}
            return {'ids': ids,
                    'documents': ['changed' if fault == 'text' else p.chunk.text for p in parts],
                    'metadatas': [dict(p.chunk.metadata) for p in parts],
                    'embeddings': [[2.0 if fault == 'vector' else 1.0] + [0.0]*383 for _ in parts]}

        def query(self, *args, **kwargs):
            raise AssertionError('Held-out similarity search is forbidden')

    monkeypatch.setattr(integrity, 'test_ids', lambda _: [capture])
    monkeypatch.setattr(integrity, 'ChromaStore', lambda *args: SimpleNamespace(collection=Collection()))
    tokenizer = lambda text, **kwargs: {'input_ids': list(range(count(text)))}
    monkeypatch.setitem(sys.modules, 'transformers', SimpleNamespace(
        AutoTokenizer=SimpleNamespace(from_pretrained=lambda *args, **kwargs: tokenizer)))
    reports = {capture: {'per_capture': {capture: {'reconciled': True, 'retained_events': 1}}}}
    output = tmp_path / 'acceptance.json'
    if fault:
        with pytest.raises(ValueError):
            integrity.validate(index, cleaned, reports, output)
        assert json.loads(output.read_text())['status'] == 'failed'
    else:
        integrity.validate(index, cleaned, reports, output)
        assert json.loads(output.read_text())['status'] == 'completed'


def test_unattended_runner_never_launches_evaluation():
    source = (Path(__file__).parents[1] / 'scripts/run_kaggle_test_index_unattended.py').read_text()
    assert 'run_eval.py' not in source
    assert "os.environ.pop('MIGRATION_KAGGLE_TOKEN'" in source
    assert 'download-opaque' in source
    assert 'unpack_opaque(restored)' in source
