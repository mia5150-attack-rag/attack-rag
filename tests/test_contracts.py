"""What these tests check: the agreements between modules: the configuration loads, the leakage guard refuses
forbidden metadata (D4), and the model-client factory behaves as specified. They run without the project's
capture data, a model or a GPU.
"""
import pytest

from attack_rag.config import load_config
from attack_rag.llm.registry import get_client
from attack_rag.schemas import ALLOWED_INDEX_METADATA, LogChunk


def test_default_config_loads():
    cfg = load_config("configs/default.yaml")
    assert cfg.seed == 42
    assert cfg.retrieval["top_k"] > 0
    assert len(cfg.hash()) == 12


def test_config_hash_changes_with_config():
    a = load_config("configs/default.yaml")
    b = load_config("configs/default.yaml")
    assert a.hash() == b.hash()
    b.retrieval["top_k"] = 99
    assert a.hash() != b.hash()


def test_allowed_metadata_passes():
    chunk = LogChunk("c1", "cap1", "text", {k: "x" for k in ALLOWED_INDEX_METADATA})
    chunk.validate()


@pytest.mark.parametrize("leaky_key", ["technique", "tactics", "title", "description", "tags", "path"])
def test_label_adjacent_metadata_is_rejected(leaky_key):
    with pytest.raises(ValueError):
        LogChunk("c1", "cap1", "text", {leaky_key: "x"}).validate()


def test_unknown_llm_provider_raises():
    with pytest.raises(ValueError):
        get_client({"provider": "does-not-exist", "model": "x"})
