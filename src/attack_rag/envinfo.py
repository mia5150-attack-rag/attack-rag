"""Software-environment facts, used by the run manifest and by scripts/pin_env.py.

Purpose: every reported number must be traceable to a code commit, a GPU model, and package versions.
KEY_PACKAGES must cover every dependency named in pyproject.toml (a test enforces this), plus torch,
which GPU hosts provide themselves.
"""
from __future__ import annotations

from importlib import metadata

KEY_PACKAGES = (
    "pyyaml", "chromadb", "sentence-transformers", "transformers", "accelerate", "bitsandbytes",
    "peft", "datasets", "trl", "anthropic", "pytest", "ruff", "torch",
)

# Installed by the GPU host image. Recorded in the manifest, never written as an install pin.
HOST_PROVIDED = frozenset({"torch"})


def package_versions(names=KEY_PACKAGES) -> dict[str, str | None]:
    """Installed version per package, or None when the package is not installed."""
    out: dict[str, str | None] = {}
    for name in names:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


def pin_lines(names=KEY_PACKAGES) -> list[str]:
    """Lines for a lock file from the CURRENT environment. Host-provided packages appear as comments."""
    lines: list[str] = []
    for name, version in package_versions(names).items():
        if version is None:
            continue
        if name in HOST_PROVIDED:
            lines.append(f"# {name}=={version}  (provided by the host image, recorded only)")
        else:
            lines.append(f"{name}=={version}")
    return lines
