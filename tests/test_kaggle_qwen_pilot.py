"""What these tests check: the safeguards of the development pilot script (scripts/run_kaggle_qwen_pilot.py): every
pilot condition uses the same attention setting and answer cap (D7, D40), and a condition outside the pilot's
scope is refused. They run without the project's capture data, a model or a GPU.

CPU-only pilot command guards. No models, data, GPU or storage calls."""
import importlib.util
from pathlib import Path

import pytest

_path = Path(__file__).resolve().parents[1] / "scripts/run_kaggle_qwen_pilot.py"
_spec = importlib.util.spec_from_file_location("run_kaggle_qwen_pilot", _path)
pilot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pilot)


def test_dataset_title_meets_kaggle_metadata_limit():
    assert 6 <= len(pilot.DATASET_TITLE) <= 50


@pytest.mark.parametrize("system", ["unguided", "rag"])
@pytest.mark.parametrize("budget", [3000, 6000])
def test_same_candidate_and_cap_for_all_pilot_conditions(system, budget):
    command = pilot.evaluation_command(Path("/kaggle/working/pilot"), system, budget)
    assert command[command.index("--split") + 1] == "dev"
    assert command[command.index("--limit") + 1] == "2"
    assert "llm.attention_backend=efficient_sdpa" in command
    assert "llm.max_tokens=512" in command
    assert f"retrieval.context_token_budget={budget}" in command
    assert any(c.startswith("vector_store.index_dir=") for c in command) == (system == "rag")
    assert "--run-dir" not in command  # new attempts, no old manifests resumed


@pytest.mark.parametrize("system,budget", [("keyword", 3000), ("rag", 9000), ("test", 6000)])
def test_refuse_out_of_scope_condition(system, budget):
    with pytest.raises(ValueError):
        pilot.evaluation_command(Path("/kaggle/working/pilot"), system, budget)
