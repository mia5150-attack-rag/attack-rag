"""Versions of the software packages in use, for the run manifest and the lock file (D20).

Purpose: every reported number must be traceable to a code commit, a GPU model and package versions. This
module reads the installed version of each package the project depends on.

KEY_PACKAGES must cover every dependency named in pyproject.toml (a test enforces this), plus torch, which
the GPU host provides itself.
Used by runlog.py (run manifests) and scripts/pin_env.py (lock files).
"""
from __future__ import annotations

from importlib import metadata

# The packages whose versions are recorded.
KEY_PACKAGES = (
    "pyyaml", "chromadb", "sentence-transformers", "transformers", "accelerate", "bitsandbytes",
    "peft", "datasets", "trl", "anthropic", "matplotlib", "pytest", "ruff", "torch",
)

# torch comes with the GPU host image (Kaggle). Its version is recorded in the manifest and is never written
# as an install requirement.
HOST_PROVIDED = frozenset({"torch"})


def package_versions(names=KEY_PACKAGES) -> dict[str, str | None]:
    """Installed version per package, or None when the package is not installed."""
    out: dict[str, str | None] = {}
    # A package that is not installed is recorded as None instead of raising an error.
    for name in names:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


def pin_lines(names=KEY_PACKAGES) -> list[str]:
    """Lines for a lock file, taken from the environment that is running now.

    A lock file fixes the exact versions that a successful run used. Packages provided by the host appear as
    comment lines: recorded, not installed.
    """
    lines: list[str] = []
    for name, version in package_versions(names).items():
        if version is None:
            continue
        if name in HOST_PROVIDED:
            lines.append(f"# {name}=={version}  (provided by the host image, recorded only)")
        else:
            lines.append(f"{name}=={version}")
    return lines
