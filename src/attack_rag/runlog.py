"""Reproducibility helpers: seeding and a per-run manifest."""
from __future__ import annotations

import json
import random
import subprocess
import time
from pathlib import Path

from .config import Config


def set_seed(seed: int) -> None:
    random.seed(seed)
    try:
        import numpy as np
        np.random.seed(seed)
    except ImportError:
        pass
    # TODO(team): torch.manual_seed(seed) once torch is a dependency.


def _git_sha() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except Exception:
        return None


def write_manifest(cfg: Config, run_name: str, prompt_hash: str | None = None) -> Path:
    """Create runs/<timestamp>_<run_name>/manifest.json and return the run directory."""
    run_id = f"{time.strftime('%Y%m%d-%H%M%S')}_{run_name}"
    run_dir = Path(cfg.paths["runs"]) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "run_id": run_id,
        "config_hash": cfg.hash(),
        "config": cfg.__dict__,
        "prompt_hash": prompt_hash,
        "seed": cfg.seed,
        "git_sha": _git_sha(),
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    return run_dir
