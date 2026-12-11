"""What these tests check: the safeguards of the attention memory diagnostic (scripts/probe_qwen_attention.py): the
tested length is bounded, the diagnostic takes no model or data, and an existing record is not overwritten. They
run on a CPU and do not test GPU memory.

CPU-only guard tests; these do not validate CUDA kernels or full model memory."""
import argparse
import importlib.util
from pathlib import Path

import pytest

_path = Path(__file__).resolve().parents[1] / "scripts/probe_qwen_attention.py"
_spec = importlib.util.spec_from_file_location("probe_qwen_attention", _path)
probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(probe)


@pytest.mark.parametrize("length", [1, 64, 6500, 8192])
def test_bounded_sequence_length(length):
    assert probe.sequence_length(str(length)) == length


@pytest.mark.parametrize("length", [0, -1, 8193])
def test_reject_unbounded_sequence_length(length):
    with pytest.raises(argparse.ArgumentTypeError):
        probe.sequence_length(str(length))


def test_child_command_has_no_model_or_data_arguments():
    command = probe.child_command("repeat_efficient", 6500)
    assert command[1:] == [str(_path), "--child", "repeat_efficient", "--sequence-length", "6500"]
    with pytest.raises(ValueError):
        probe.child_command("unknown", 6500)


def test_refuse_overwriting_receipt(tmp_path, monkeypatch):
    output = tmp_path / "existing.json"
    output.write_text("preserve")
    monkeypatch.setattr(probe.sys, "argv", [str(_path), "--output", str(output)])
    with pytest.raises(SystemExit) as error:
        probe.main()
    assert error.value.code == 2
    assert output.read_text() == "preserve"


def test_nonzero_child_exit_is_retained(tmp_path, monkeypatch):
    from types import SimpleNamespace
    output = tmp_path / "receipt.json"
    monkeypatch.setattr(probe.sys, "argv", [str(_path), "--output", str(output)])
    monkeypatch.setattr(probe.subprocess, "run", lambda *args, **kwargs:
                        SimpleNamespace(returncode=1, stdout="", stderr="synthetic failure"))
    assert probe.main() == 1
    assert '"exit_code": 1' in output.read_text()
