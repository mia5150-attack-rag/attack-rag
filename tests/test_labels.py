"""What these tests check: the loader of the published capture labels (eval/labels.py), the answer key of the study
(D1): technique and sub-technique numbers are joined into one ID, and labels are read from the dataset's metadata
files. One test reads the committed metadata under data/labels/otrf/.

Unit tests for attack_rag.eval.labels."""
from __future__ import annotations

from pathlib import Path

import pytest

from attack_rag.eval.labels import load_capture_labels, normalise_technique


def test_normalise_technique():
    assert normalise_technique("T1078", "004") == "T1078.004"
    assert normalise_technique("t1078", " 004 ") == "T1078.004"
    assert normalise_technique("T1530", None) == "T1530"
    assert normalise_technique("T1530", "") == "T1530"
    assert normalise_technique("T1021.002", None) == "T1021.002"
    with pytest.raises(ValueError):
        normalise_technique("   ", None)


def test_load_capture_labels_from_temp_dir(tmp_path: Path):
    (tmp_path / "CAP-1.yaml").write_text(
        "id: CAP-1\n"
        "attack_mappings:\n"
        "  - technique: T1021\n"
        '    sub-technique: "002"\n'
        "    tactics:\n"
        "      - TA0008\n"
        "  - technique: T1059\n"
        "    tactics:\n"
        "      - TA0002\n",
        encoding="utf-8",
    )
    (tmp_path / "CAP-2.yml").write_text(
        "attack_mappings: null\n",
        encoding="utf-8",
    )

    labels = load_capture_labels(tmp_path)
    assert set(labels) == {"CAP-1", "CAP-2"}
    assert labels["CAP-1"].techniques == frozenset({"T1021.002", "T1059"})
    assert labels["CAP-1"].tactics == frozenset({"TA0008", "TA0002"})
    assert labels["CAP-2"].capture_id == "CAP-2"
    assert labels["CAP-2"].techniques == frozenset()
    assert labels["CAP-2"].tactics == frozenset()


def test_load_capture_labels_missing_dir(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_capture_labels(tmp_path / "does_not_exist")


def test_load_capture_labels_real_otrf_metadata():
    meta_dir = Path(__file__).resolve().parents[1] / "data" / "labels" / "otrf" / "metadata"
    labels = load_capture_labels(meta_dir)
    assert len(labels) == 66
    assert labels["SDWIN-190518210125"].techniques == frozenset({"T1021.002"})
    assert labels["SDWIN-190518210125"].tactics == frozenset({"TA0008"})
    assert all(len(lbl.techniques) >= 1 for lbl in labels.values())
