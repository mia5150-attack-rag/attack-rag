"""What these tests check: the measures used in the retrieval checks on the development captures
(scripts/validate_dev_retrieval.py). They run without the project's capture data, a model or a GPU.

Pure metric checks; no model/index or held-out events are loaded.
"""
import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("dev_validation", Path(__file__).parents[1] / "scripts/validate_dev_retrieval.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_reference_coverage_deduplicates_sibling_parts():
    assert module.reference_coverage(["event:a:part:001", "event:a:part:002", "event:b"], ["event:a", "event:c"]) == 1


def test_reference_coverage_no_hits():
    assert module.reference_coverage(["event:z"], ["event:a"]) == 0


def test_reference_coverage_whole_and_split_events():
    assert module.reference_coverage(["event:a", "event:b:part:009"], ["event:a", "event:b"]) == 2


def test_streaming_digest(tmp_path):
    path = tmp_path / "fixture"
    path.write_bytes(b"abc")
    assert module.digest(path) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_selected_subset_is_development_only():
    assert module.select_development(["dev1", "dev2"], ["dev2", "dev2"]) == ["dev2"]
    assert module.select_development(["dev1", "dev2"], None) == ["dev1", "dev2"]


def test_test_selection_is_rejected():
    with pytest.raises(ValueError, match="Only development"):
        module.select_development(["dev1"], ["test1"])


def test_resume_requires_same_identity_and_scope():
    record = dict.fromkeys(("index_id", "model", "revision", "split_sha256", "query_sha256", "stored_parts", "code_checks"), "same")
    record["captures"] = [{"capture_id": "dev1"}]
    assert list(module.reusable_audits(record, record, ["dev1"])) == ["dev1"]
    with pytest.raises(ValueError, match="index_id changed"):
        module.reusable_audits(record, {**record, "index_id": "different"}, ["dev1"])
    with pytest.raises(ValueError, match="out-of-scope"):
        module.reusable_audits(record, record, ["dev2"])
    with pytest.raises(ValueError, match="cannot reuse local"):
        module.reusable_audits(record, {**record, "runtime_platform": "kaggle"}, ["dev1"])
