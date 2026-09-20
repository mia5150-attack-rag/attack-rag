#!/usr/bin/env bash
# Prepare a GPU host (Kaggle is the reference environment) for this project.
# Run from the repository root AFTER cloning at the intended commit (see docs/KAGGLE.md).
# Optional: export EXPECTED_COMMIT=<sha or prefix> to be warned when HEAD differs.
set -euo pipefail

[ -f pyproject.toml ] || { echo "Run this from the repository root."; exit 1; }

if [ -n "${EXPECTED_COMMIT:-}" ]; then
  head_sha=$(git rev-parse HEAD)
  case "$head_sha" in
    "$EXPECTED_COMMIT"*) ;;
    *) echo "WARNING: HEAD is $head_sha but EXPECTED_COMMIT is $EXPECTED_COMMIT" ;;
  esac
fi

if [ -n "$(git status --porcelain)" ]; then
  echo "WARNING: uncommitted changes present. Results from this tree cannot be traced to a commit."
fi

if [ -f requirements-gpu.lock.txt ]; then
  pip install -r requirements-gpu.lock.txt
  pip install -e . --no-deps
else
  echo "WARNING: requirements-gpu.lock.txt not found. Installing unpinned."
  echo "         After a successful trial run: python scripts/pin_env.py > requirements-gpu.lock.txt"
  pip install -e ".[dev,rag,local,tune]"
fi

nvidia-smi || echo "No GPU visible. Check the notebook accelerator setting."
python - <<'PY'
from attack_rag.envinfo import package_versions
for name, version in package_versions().items():
    print(f"{name:24s}{version}")
PY
python -m pytest -q
