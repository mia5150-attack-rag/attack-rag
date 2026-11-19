"""What these tests check: project infrastructure: configuration changes from the command line, cache keys,
evidence rendering, run manifests and the split field of a query. They run without the project's capture
data, a model or a GPU.

Tests for behaviour added after the Brief and handbook review.
"""
import json
from pathlib import Path

import pytest

from attack_rag.config import load_config
from attack_rag.llm.cache import cache_key
from attack_rag.pipeline.prompt import format_context
from attack_rag.runlog import finish_manifest, write_manifest
from attack_rag.schemas import EvalQuery, LogChunk, RetrievedChunk, validate_chunks

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "default.yaml"


# --- config ---------------------------------------------------------------

def test_defaults_match_proposal_and_handbook():
    cfg = load_config(CONFIG)
    assert cfg.llm["provider"] == "local"
    assert cfg.llm["quantization"] == "4bit"
    assert cfg.llm["adapter_path"] is None          # frozen arm by default
    assert cfg.data["subsample_fraction"] == 1.0
    assert cfg.evaluation["hand_review_sample"] == 10


def test_overrides_apply_with_types():
    cfg = load_config(CONFIG, overrides=["retrieval.top_k=5", "llm.adapter_path=null",
                                         "data.subsample_fraction=0.01"])
    assert cfg.retrieval["top_k"] == 5
    assert cfg.llm["adapter_path"] is None
    assert cfg.data["subsample_fraction"] == 0.01


def test_override_typo_raises_instead_of_creating_a_key():
    with pytest.raises(KeyError):
        load_config(CONFIG, overrides=["retrieval.topk=5"])
    with pytest.raises(KeyError):
        load_config(CONFIG, overrides=["nosuchsection.x=1"])
    with pytest.raises(ValueError):
        load_config(CONFIG, overrides=["retrieval.top_k"])


def test_override_changes_config_hash():
    assert load_config(CONFIG).hash() != load_config(CONFIG, ["retrieval.top_k=5"]).hash()


def test_storage_root_resolves_paths_beneath_it():
    cfg = load_config(CONFIG, ["paths.storage_root=/durable"])
    assert cfg.path("runs") == Path("/durable") / "runs"
    assert load_config(CONFIG).path("runs") == Path("runs")


# --- cache key ------------------------------------------------------------

BASE = dict(model="m", adapter=None, quantization="4bit", prompt="p", system=None,
            max_tokens=1024, temperature=0.0, seed=42)


def test_cache_key_is_deterministic():
    assert cache_key(**BASE) == cache_key(**BASE)


@pytest.mark.parametrize("field,value", [
    ("model", "other"), ("adapter", "adapters/run1"), ("quantization", "8bit"),
    ("prompt", "q"), ("system", "s"), ("max_tokens", 512), ("temperature", 0.7), ("seed", 7),
])
def test_cache_key_changes_when_any_input_changes(field, value):
    assert cache_key(**{**BASE, field: value}) != cache_key(**BASE)


# --- schemas and leakage guard -------------------------------------------

def test_split_accepts_train_dev_test_only():
    for split in ("train", "dev", "test"):
        EvalQuery("q", "text", ("c1",), frozenset({"T1078"}), split)
    with pytest.raises(ValueError):
        EvalQuery("q", "text", ("c1",), frozenset({"T1078"}), "val")


def test_validate_chunks_rejects_any_leaky_chunk():
    ok = LogChunk("a", "cap1", "t", {"host": "h1"})
    bad = LogChunk("b", "cap1", "t", {"technique": "T1078"})
    validate_chunks([ok])
    with pytest.raises(ValueError):
        validate_chunks([ok, bad])


# --- prompt contamination control ----------------------------------------

def test_context_contains_event_text_but_no_identifiers():
    chunk = LogChunk("CAP-SECRET-123:0001", "CAP-SECRET-123", "powershell.exe -enc AAAA",
                     {"capture_id": "CAP-SECRET-123", "host": "WIN10"})
    text = format_context([RetrievedChunk(chunk, 0.9)])
    assert "powershell.exe -enc AAAA" in text
    assert "CAP-SECRET-123" not in text


# --- run manifest lifecycle ----------------------------------------------

def test_manifest_lifecycle_and_failed_runs_are_kept(tmp_path):
    cfg = load_config(CONFIG, [f'paths.runs="{tmp_path.as_posix()}"'])
    run_dir = write_manifest(cfg, "unit", prompt_hash="abc")
    m = json.loads((run_dir / "manifest.json").read_text())
    assert m["status"] == "running" and m["config_hash"] == cfg.hash()

    done = finish_manifest(run_dir, "failed", tokens_in=10, tokens_out=0)
    assert done["status"] == "failed" and done["wall_seconds"] >= 0
    assert (run_dir / "manifest.json").exists()      # failed runs are never deleted

    with pytest.raises(ValueError):
        finish_manifest(run_dir, "running")
    with pytest.raises(ValueError):
        finish_manifest(run_dir, "success")
