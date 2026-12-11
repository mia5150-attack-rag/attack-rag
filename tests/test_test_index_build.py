"""What these tests check: the safeguards of the test-index build (scripts/run_kaggle_test_index.py; D5, D19): the
build takes the test captures only, stops if a frozen input has changed or if the build authorization is not the
recorded one, and runs no search. They run without the project's capture data, a model or a GPU.
"""
import csv
import json
from pathlib import Path

import pytest

from scripts.run_kaggle_test_index import check_capacity, check_freeze, test_ids as selected_test_ids


def test_index_recipe_matches_sources():
    receipt = check_freeze(Path(__file__).resolve().parents[1])
    assert receipt['embedding_revision'] == '1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
    assert receipt['evaluation_authorized'] is False


def test_selection_excludes_development():
    root = Path(__file__).resolve().parents[1]
    assert len(selected_test_ids(root / 'data/eval/splits/split_v1.csv')) == 59


def test_rejects_duplicate_split(tmp_path):
    path = tmp_path / 'split.csv'
    with path.open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=['capture_id', 'split'])
        writer.writeheader()
        writer.writerows([{'capture_id': 'same', 'split': 'test'}] * 66)
    with pytest.raises(ValueError, match='unique'):
        selected_test_ids(path)


def test_rejects_fabricated_evaluation_authorization(tmp_path):
    (tmp_path / 'configs').mkdir()
    (tmp_path / 'configs/index_freeze.json').write_text(json.dumps({
        'status': 'index_only_authorized', 'authorized_by': ['Xin'],
        'evaluation_authorized': True, 'sha256': {}}))
    with pytest.raises(ValueError, match='index-only'):
        check_freeze(tmp_path)


def test_rejects_changed_frozen_source(tmp_path):
    (tmp_path / 'configs').mkdir()
    (tmp_path / 'policy').write_text('changed')
    (tmp_path / 'configs/index_freeze.json').write_text(json.dumps({
        'status': 'index_only_authorized', 'authorized_by': ['Xin'],
        'evaluation_authorized': False, 'sha256': {'policy': '0' * 64}}))
    with pytest.raises(ValueError, match='Frozen input changed'):
        check_freeze(tmp_path)


def test_engineering_build_skips_retrieval(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from scripts import index_cleaned_otrf as indexer
    (tmp_path / 'checkpoint.json').write_text(json.dumps({
        'status': 'complete', 'committed_parts': 0, 'captures': ['test']}))
    monkeypatch.setattr(indexer, 'build_embedder', lambda _: object())
    store = SimpleNamespace(collection=SimpleNamespace(count=lambda: 0))
    monkeypatch.setattr(indexer, 'ChromaStore', lambda *args: store)

    def forbidden(*args):
        raise AssertionError('Engineering-only build must not retrieve')

    monkeypatch.setattr(indexer, 'retrieve', forbidden)
    args = SimpleNamespace(device='cpu', offline=True, skip_smoke_query=True)
    indexer.run_index(args, [], tmp_path, 'unused', 'unused')
    assert not (tmp_path / 'retrieval_smoke.json').exists()


def test_capacity_requires_distinct_scratch_for_small_working_disk():
    gib = 1024**3
    check_capacity(19 * gib, 100 * gib, False)
    with pytest.raises(ValueError, match='35 GiB'):
        check_capacity(19 * gib, 100 * gib, True)
    with pytest.raises(ValueError, match='18 GiB'):
        check_capacity(17 * gib, 100 * gib, False)
    with pytest.raises(ValueError, match='scratch'):
        check_capacity(19 * gib, 20 * gib, False)
