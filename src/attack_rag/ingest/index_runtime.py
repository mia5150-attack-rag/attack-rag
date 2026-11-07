"""Development selection and explicit-device checks for index builds."""
import csv
import subprocess
from pathlib import Path


def development_capture_ids(path: Path) -> list[str]:
    """Read IDs/split only; never consult gold labels or technique metadata."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if any(row.get("split") not in {"dev", "test"} or not row.get("capture_id") for row in rows):
        raise ValueError("Invalid development/test split rows")
    if len({row["capture_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate capture IDs in split")
    dev = sorted(row["capture_id"] for row in rows if row["split"] == "dev")
    if len(dev) != 7:
        raise ValueError(f"Expected exactly 7 development captures, found {len(dev)}")
    return dev


def git_state() -> dict:
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], text=True).strip())
    return {"git_sha": sha, "git_dirty": dirty}


def validate_development_scope(selected: list[str], dev: list[str], allow_test: bool = False):
    if not selected:
        raise ValueError("Reference builds require capture-scoped input, not the integration fixture")
    if not allow_test and set(selected) - set(dev):
        raise ValueError("Development phase: test captures are blocked until the configuration freeze")


def validate_runtime(device: str, platform: str, torch, git: dict,
                     expected_commit: str | None) -> dict:
    """Never silently fall back to CPU; Kaggle reference builds require one T4."""
    if device not in {"cpu", "cuda:0"}:
        raise ValueError("Choose cpu or cuda:0")
    gpu = None
    if device == "cuda:0":
        if not torch.cuda.is_available():
            raise ValueError("CUDA unavailable; select the Kaggle T4 before requesting cuda:0")
        if torch.cuda.device_count() != 1:
            raise ValueError("Expose one GPU only: set CUDA_VISIBLE_DEVICES=0 before importing torch")
        gpu = torch.cuda.get_device_name(0)
    if platform == "kaggle":
        if git["git_dirty"]:
            raise ValueError("Kaggle reference builds require a clean Git checkout")
        if not expected_commit or not git["git_sha"].startswith(expected_commit):
            raise ValueError("Set EXPECTED_COMMIT to the checked-out reference commit")
        if device != "cuda:0" or "T4" not in (gpu or ""):
            raise ValueError("Kaggle reference index builds require one T4 on cuda:0")
    return {**git, "runtime_platform": platform, "embedding_device": device,
            "gpu": gpu, "visible_gpu_count": torch.cuda.device_count() if device == "cuda:0" else 0}
