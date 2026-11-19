"""What these tests check: the migration that applies the time correction to an existing index without changing
chunk text or vectors (D36). They run without the project's capture data, a model or a GPU.
"""
import importlib.util
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
try:
    spec = importlib.util.spec_from_file_location('timestamp_migration', ROOT / 'scripts/migrate_timestamp_index.py')
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
finally:
    sys.path.pop(0)


def test_timestamp_patch_preserves_other_fields_and_deletes_unresolved():
    old = {'capture_id': 'dev', 'host': 'host', 'timestamp': 'old'}
    assert migration.timestamp_patch(old, {'capture_id': 'dev', 'host': 'host'}) == {
        'capture_id': 'dev', 'host': 'host', 'timestamp': None}
    assert migration.timestamp_patch(old, {**old, 'timestamp': 'new'})['timestamp'] == 'new'
    with pytest.raises(ValueError, match='Non-timestamp'):
        migration.timestamp_patch(old, {**old, 'host': 'other'})
    with pytest.raises(ValueError, match='leakage'):
        migration.timestamp_patch(old, {**old, 'technique': 'forbidden'})


def test_classify_timestamp_normalization_and_uncertainty():
    assert migration.classify_time('2020-01-01 00:00:00', '2020-01-01T00:00:00Z') == 'format_only'
    assert migration.classify_time('2020-01-01T00:00:00Z', None) == 'became_unresolved'
    assert migration.classify_time(None, None) == 'unchanged'
    assert migration.classify_time(None, '2020-01-01T00:00:00Z') == 'time_changed_or_new'


def test_real_chroma_metadata_deletion_keeps_documents_and_vectors(tmp_path):
    pytest.importorskip('chromadb')
    from attack_rag.schemas import LogChunk
    from attack_rag.retrieval.store import ChromaStore
    store = ChromaStore(str(tmp_path / 'store'), 'cleaned_events')
    old = [LogChunk('event:a', 'dev', 'original evidence', {'capture_id': 'dev', 'timestamp': 'old'}),
           LogChunk('event:b', 'dev', 'other evidence', {'capture_id': 'dev', 'timestamp': 'old'})]
    store.add(old, [[1.0] + [0.0]*383, [0.0, 1.0] + [0.0]*382])
    desired = [LogChunk('event:a', 'dev', 'original evidence', {'capture_id': 'dev'}),
               LogChunk('event:b', 'dev', 'other evidence', {'capture_id': 'dev', 'timestamp': 'new'})]
    updates, before = migration.checked_batch(store.collection, desired)
    store.collection.update(ids=[r[0] for r in updates], metadatas=[r[1] for r in updates])
    migration.verify_updated_batch(store.collection, desired, migration.vector_digest(before))
    with pytest.raises(ValueError, match='Evidence text changed'):
        migration.checked_batch(store.collection, [LogChunk('event:a', 'dev', 'different', {'capture_id': 'dev'})])
    with pytest.raises(ValueError, match='Missing'):
        migration.checked_batch(store.collection, [LogChunk('event:missing', 'dev', 'original evidence', {'capture_id': 'dev'})])
