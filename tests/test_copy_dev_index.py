"""What these tests check: copying one development capture's stored vectors for local diagnostics
(scripts/copy_dev_index.py). They run without the project's capture data, a model or a GPU.
"""
import importlib.util
from pathlib import Path
import sys
import pytest

spec = importlib.util.spec_from_file_location('copy_dev', Path(__file__).parents[1]/'scripts/copy_dev_index.py')
module = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(Path(__file__).parents[1]/'scripts'))
try:
    spec.loader.exec_module(module)
finally:
    sys.path.pop(0)


def payload():
    return dict(ids=['event:a'], documents=['evidence'], metadatas=[{'capture_id':'dev'}], embeddings=[[0.1]*384])


def test_copied_scope_and_identity():
    assert module.checked_chunks(payload(), 'dev', ['event:a'])[0].text == 'evidence'
    with pytest.raises(ValueError, match='IDs'):
        module.checked_chunks(payload(), 'dev', ['event:b'])
    with pytest.raises(ValueError, match='scope'):
        module.checked_chunks(payload(), 'other', ['event:a'])


def test_copied_metadata_and_dimensions_fail_closed():
    result = payload()
    result['metadatas'][0]['technique'] = 'forbidden'
    with pytest.raises(ValueError, match='leakage'):
        module.checked_chunks(result, 'dev', ['event:a'])
    result = payload()
    result['embeddings'] = [[1.0]]
    with pytest.raises(ValueError, match='dimension'):
        module.checked_chunks(result, 'dev', ['event:a'])


def test_incomplete_copy_rejected():
    result = payload()
    result['documents'] = []
    with pytest.raises(ValueError, match='Incomplete'):
        module.checked_chunks(result, 'dev', ['event:a'])


def test_roundtrip_requires_exact_evidence_and_bounded_roundoff():
    chunk = module.checked_chunks(payload(), 'dev', ['event:a'])[0]
    assert module.payload_matches(chunk, [0.1], ('evidence', {'capture_id':'dev'}, [0.10000001]))
    assert not module.payload_matches(chunk, [0.1], ('evidence', {'capture_id':'dev'}, [0.10001]))
    assert not module.payload_matches(chunk, [0.1], ('changed', {'capture_id':'dev'}, [0.1]))
    assert not module.payload_matches(chunk, [0.1], ('evidence', {'capture_id':'dev'}, [float('nan')]))
    assert not module.payload_matches(chunk, [0.1], None)
