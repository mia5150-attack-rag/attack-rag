"""What these tests check: the Kaggle runner for the time-correction migration of the development index (D36).
They run without the project's capture data, a model or a GPU.
"""
import importlib.util
import json
from pathlib import Path
import zipfile

import pytest

spec = importlib.util.spec_from_file_location(
    'kaggle_timestamp_runner', Path(__file__).parents[1] / 'scripts/run_kaggle_timestamp_migration.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_private_package_round_trip_and_tamper_detection(tmp_path):
    original = tmp_path / 'index'; original.mkdir()
    (original / 'manifest.json').write_text('{"policy": "D36"}')
    upload = tmp_path / 'upload'
    hashes = runner.package(upload, [(original, 'index-id')])
    restored = tmp_path / 'restored'; restored.mkdir()
    with zipfile.ZipFile(upload / 'private-artifact.zip') as archive:
        archive.extractall(restored)
    (restored / 'backup-checksums.json').write_text(json.dumps(hashes))
    assert runner.verify_backup(restored, 1) == 1
    (restored / 'index-id/manifest.json').write_text('changed')
    with pytest.raises(ValueError, match='mismatch'):
        runner.verify_backup(restored)


def test_backup_rejects_path_traversal_and_wrong_counts(tmp_path):
    folder = tmp_path / 'download'; folder.mkdir()
    outside = tmp_path / 'outside'; outside.write_text('not in artifact')
    (folder / 'backup-checksums.json').write_text(json.dumps({'../outside': runner.sha(outside)}))
    with pytest.raises(ValueError, match='path mismatch'):
        runner.verify_backup(folder)
    with pytest.raises(ValueError, match='checksum count'):
        runner.verify_backup(folder, 2)


def test_opaque_backup_round_trip_without_server_extraction(tmp_path):
    original = tmp_path / 'index'; original.mkdir()
    (original / 'manifest.json').write_text('{"policy":"D36"}')
    upload = tmp_path / 'opaque'
    runner.package_opaque(upload, [(original, 'new-index')])
    assert (upload / runner.OPAQUE_NAME).read_bytes().startswith(runner.OPAQUE_HEADER)
    assert runner.unpack_opaque(upload) == 1
    with pytest.raises(ValueError, match='overwriting'):
        runner.unpack_opaque(upload)


def test_opaque_backup_rejects_traversal(tmp_path):
    folder = tmp_path / 'bad'; folder.mkdir()
    container = folder / runner.OPAQUE_NAME
    container.write_bytes(runner.OPAQUE_HEADER)
    with zipfile.ZipFile(container, 'a') as archive:
        archive.writestr('../escape', 'not allowed')
    with pytest.raises(ValueError, match='Unsafe'):
        runner.unpack_opaque(folder)
    assert not (tmp_path / 'escape').exists()
