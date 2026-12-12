"""Role in the study: a reproducibility guard for the development index (report Appendix C; D36, D39). For a saved
index, it confirms that the source files that determine the index's content are the
byte-identical in the evaluation checkout and the pinned build, with one narrow exception: clean.py may differ
only in comments/docstrings, checked by both AST and code tokens. Recorded operational-script hashes are
verified against the original Git blobs, not required to match current scripts. It does not compare embeddings
or test retrieval quality. See docs/GLOSSARY.md section 4 and docs/INDEX_CODE_GUIDE.md.

Check a saved D36 index against its original build and the evaluation checkout.

This does not edit the index or read event evidence. Original manifest hashes must
match Git blobs at the pinned build. Current src files must match those bytes,
except clean.py may differ only in comments/docstrings (AST and code-token checks).
This narrow exception documents the November comment rewrite, not a general waiver.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.check_comments_only import code_tokens, structure

BUILD_COMMIT = "2a33faeca84587b7a42d860dd79000a8473d7333"
COMMENT_ONLY = "src/attack_rag/ingest/clean.py"
REQUIRED = frozenset({
    COMMENT_ONLY,
    "src/attack_rag/ingest/chunk.py",
    "src/attack_rag/ingest/field_policy.py",
    "src/attack_rag/ingest/token_split.py",
    "src/attack_rag/ingest/index_runtime.py",
    "src/attack_rag/retrieval/embed.py",
})


def _build_blob(repo: Path, commit: str, path: str) -> bytes:
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=repo)


def verify_sources(manifest: dict, repo: Path) -> dict:
    """Fail closed on missing history, missing source entries or executable changes."""
    if manifest.get("runtime", {}).get("git_sha") != BUILD_COMMIT:
        raise ValueError("Not the accepted D36 build commit")
    code = manifest.get("code", {})
    if not REQUIRED.issubset(code):
        raise ValueError("Required D36 source hashes missing")
    repo = repo.resolve()
    exact, comments = [], []
    for name, expected in sorted(code.items()):
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or "\\" in name:
            raise ValueError("Unsafe manifest source path")
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("Invalid source hash")
        original = _build_blob(repo, BUILD_COMMIT, name)
        if hashlib.sha256(original).hexdigest() != expected:
            raise ValueError(f"Original build hash mismatch: {name}")
        # Operational runner scripts evolved separately. Their original hashes
        # are verified above; compatibility here concerns index-producing src.
        if not name.startswith("src/"):
            continue
        current_path = (repo / name).resolve()
        if not current_path.is_relative_to(repo):
            raise ValueError("Source path escapes checkout")
        current = current_path.read_bytes()
        if current == original:
            exact.append(name)
        elif name == COMMENT_ONLY:
            old, new = original.decode("utf-8"), current.decode("utf-8")
            if structure(old) != structure(new) or code_tokens(old) != code_tokens(new):
                raise ValueError(f"Executable source changed: {name}")
            comments.append(name)
        else:
            raise ValueError(f"Exact source hash mismatch: {name}")
    return {"status": "passed", "index_build_commit": BUILD_COMMIT,
            "original_build_files_verified": len(code),
            "exact_source_files": exact, "comment_only_source_files": comments,
            "scope": "Source compatibility only; not regenerated-data or retrieval-quality validation"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    print(json.dumps(verify_sources(json.loads(args.manifest.read_text()), args.repo), indent=2))


if __name__ == "__main__":
    main()
