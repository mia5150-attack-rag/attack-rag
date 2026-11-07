"""Pure metric checks; no model/index or held-out events are loaded."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("dev_validation", Path(__file__).parents[1] / "scripts/validate_dev_retrieval.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_reference_coverage_deduplicates_sibling_parts():
    assert module.reference_coverage(["event:a:part:001", "event:a:part:002", "event:b"], ["event:a", "event:c"]) == 1


def test_reference_coverage_no_hits():
    assert module.reference_coverage(["event:z"], ["event:a"]) == 0


def test_reference_coverage_whole_and_split_events():
    assert module.reference_coverage(["event:a", "event:b:part:009"], ["event:a", "event:b"]) == 2
