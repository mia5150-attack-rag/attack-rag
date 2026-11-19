"""What these tests check: the guards of the index build: only development captures unless allowed, and a
recorded runtime (D5, D20). They run without the project's capture data, a model or a GPU.
"""
import csv
from types import SimpleNamespace

import pytest

from attack_rag.ingest.index_runtime import (development_capture_ids, validate_runtime,
                                           validate_development_scope)


def test_development_selection_never_includes_test(tmp_path):
    path = tmp_path / "split.csv"
    rows = [{"capture_id": f"dev{i}", "split": "dev"} for i in range(7)]
    rows += [{"capture_id": "held-out", "split": "test"}]
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("capture_id", "split"))
        writer.writeheader()
        writer.writerows(rows)
    assert development_capture_ids(path) == [f"dev{i}" for i in range(7)]
    with path.open("a") as stream:
        stream.write("dev0,dev\n")
    with pytest.raises(ValueError, match="Duplicate"):
        development_capture_ids(path)


def fake_torch(count=1, available=True, name="Tesla T4"):
    return SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: available,
        device_count=lambda: count, get_device_name=lambda i: name))


def test_kaggle_development_scope_blocks_test_and_fixture():
    validate_development_scope(["dev1"], ["dev1", "dev2"])
    with pytest.raises(ValueError, match="test captures"):
        validate_development_scope(["dev1", "test1"], ["dev1"])
    with pytest.raises(ValueError, match="fixture"):
        validate_development_scope([], ["dev1"])
    validate_development_scope(["test1"], ["dev1"], allow_test=True)


def test_reference_device_guards_and_runtime_record():
    git = {"git_sha": "a" * 40, "git_dirty": False}
    result = validate_runtime("cuda:0", "kaggle", fake_torch(), git, "a" * 12)
    assert result["gpu"] == "Tesla T4" and result["embedding_device"] == "cuda:0"
    with pytest.raises(ValueError, match="CUDA unavailable"):
        validate_runtime("cuda:0", "local", fake_torch(available=False), git, None)
    with pytest.raises(ValueError, match="one GPU"):
        validate_runtime("cuda:0", "kaggle", fake_torch(count=2), git, "a")
    with pytest.raises(ValueError, match="T4"):
        validate_runtime("cuda:0", "kaggle", fake_torch(name="P100"), git, "a")
    with pytest.raises(ValueError, match="clean"):
        validate_runtime("cuda:0", "kaggle", fake_torch(), {**git, "git_dirty": True}, "a")
    with pytest.raises(ValueError, match="EXPECTED_COMMIT"):
        validate_runtime("cuda:0", "kaggle", fake_torch(), git, "wrong")
    assert validate_runtime("cpu", "local", fake_torch(available=False), git, None)["gpu"] is None
