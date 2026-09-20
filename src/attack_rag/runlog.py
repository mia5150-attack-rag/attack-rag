"""Reproducibility and compute accounting: seeding and a per-run manifest.

The manifest feeds the compute-budget arithmetic in the proposal and report (GPU time per
configuration). Failed and aborted runs are kept and marked, never deleted: reporting only the
runs that worked is an academic-integrity violation under Regulation A-4.
"""
from __future__ import annotations

import json
import platform
import random
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Config
from .envinfo import package_versions

VALID_STATUS = ("running", "completed", "failed", "aborted")


def set_seed(seed: int) -> None:
    random.seed(seed)
    try:
        import numpy as np
        np.random.seed(seed)
    except ImportError:
        pass
    try:
        import torch
        torch.manual_seed(seed)
    except ImportError:
        pass


def _git_sha() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except Exception:
        return None


def _git_dirty() -> bool | None:
    """True when the working tree has uncommitted changes, None when git is unavailable."""
    try:
        out = subprocess.run(["git", "status", "--porcelain"],
                             capture_output=True, text=True, check=True)
        return bool(out.stdout.strip())
    except Exception:
        return None


def _gpu_info() -> dict[str, Any] | None:
    """GPU name and peak allocated memory, or None when torch or a GPU is unavailable."""
    try:
        import torch
        if not torch.cuda.is_available():
            return None
        return {
            "name": torch.cuda.get_device_name(0),
            "peak_memory_bytes": int(torch.cuda.max_memory_allocated()),
        }
    except ImportError:
        return None


def write_manifest(cfg: Config, run_name: str, prompt_hash: str | None = None) -> Path:
    """Create <runs>/<timestamp>_<run_name>/manifest.json with status 'running'; return the run dir."""
    run_id = f"{time.strftime('%Y%m%d-%H%M%S')}_{run_name}"
    run_dir = cfg.path("runs") / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "run_id": run_id,
        "status": "running",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "started_epoch": time.time(),
        "config_hash": cfg.hash(),
        "config": cfg.__dict__,
        "prompt_hash": prompt_hash,
        "seed": cfg.seed,
        "git_sha": _git_sha(),
        "git_dirty": _git_dirty(),          # a dirty tree means the result cannot be tied to a commit
        "runtime_platform": cfg.runtime.get("platform"),
        "python": sys.version.split()[0],
        "os": platform.platform(),
        "packages": package_versions(),
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    return run_dir


def finish_manifest(run_dir: Path, status: str, tokens_in: int | None = None,
                    tokens_out: int | None = None) -> dict[str, Any]:
    """Close a run: record end time, wall-clock seconds, GPU info, token counts, and final status."""
    if status not in VALID_STATUS or status == "running":
        raise ValueError(f"status must be one of completed, failed, aborted, got {status!r}")
    path = Path(run_dir) / "manifest.json"
    manifest = json.loads(path.read_text())
    now = time.time()
    manifest.update({
        "status": status,
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": round(now - manifest["started_epoch"], 3),
        "gpu": _gpu_info(),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
    })
    path.write_text(json.dumps(manifest, indent=2, default=str))
    return manifest
