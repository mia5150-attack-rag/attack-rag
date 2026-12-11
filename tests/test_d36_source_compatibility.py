"""What these tests check: the reproducibility guard scripts/verify_d36_source_compatibility.py (D36, D39). An index
is accepted when the source files that determine its content match the build, a comment-only difference is
allowed for ingest/clean.py alone, and a change of cleaning logic is refused. They run without the project's
capture data, a model or a GPU.

Source guards permit the documented comment rewrite, never policy changes."""
import hashlib

import pytest

from scripts import verify_d36_source_compatibility as guard


@pytest.fixture
def source_tree(tmp_path, monkeypatch):
    original = b'"""Old description."""\nVALUE = 1\n'
    blobs = {name: original for name in guard.REQUIRED}
    blobs["scripts/migrate_timestamp_index.py"] = original
    for name, data in blobs.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    manifest = {"runtime": {"git_sha": guard.BUILD_COMMIT},
                "code": {name: hashlib.sha256(data).hexdigest() for name, data in blobs.items()}}
    monkeypatch.setattr(guard, "_build_blob", lambda repo, commit, name: blobs[name])
    return tmp_path, manifest


def test_exact_and_comment_only_cleaner(source_tree):
    repo, manifest = source_tree
    assert guard.verify_sources(manifest, repo)["comment_only_source_files"] == []
    (repo / guard.COMMENT_ONLY).write_text('"""New description."""\n# Explanation\nVALUE = 1\n')
    result = guard.verify_sources(manifest, repo)
    assert result["comment_only_source_files"] == [guard.COMMENT_ONLY]
    assert result["original_build_files_verified"] == len(manifest["code"])


def test_changed_cleaning_logic_is_rejected(source_tree):
    repo, manifest = source_tree
    (repo / guard.COMMENT_ONLY).write_text('VALUE = 2\n')
    with pytest.raises(ValueError, match="Executable source changed"):
        guard.verify_sources(manifest, repo)


def test_other_source_comments_are_not_automatically_waived(source_tree):
    repo, manifest = source_tree
    (repo / "src/attack_rag/ingest/chunk.py").write_text('# Change\nVALUE = 1\n')
    with pytest.raises(ValueError, match="Exact source hash mismatch"):
        guard.verify_sources(manifest, repo)


def test_original_hash_and_required_source_guards(source_tree):
    repo, manifest = source_tree
    manifest["code"][guard.COMMENT_ONLY] = "0" * 64
    with pytest.raises(ValueError, match="Original build hash mismatch"):
        guard.verify_sources(manifest, repo)
    del manifest["code"][guard.COMMENT_ONLY]
    with pytest.raises(ValueError, match="Required D36 source hashes missing"):
        guard.verify_sources(manifest, repo)


def test_wrong_build_and_unsafe_paths(source_tree):
    repo, manifest = source_tree
    manifest["runtime"]["git_sha"] = "f" * 40
    with pytest.raises(ValueError, match="build commit"):
        guard.verify_sources(manifest, repo)
    manifest["runtime"]["git_sha"] = guard.BUILD_COMMIT
    manifest["code"]["../outside"] = "0" * 64
    with pytest.raises(ValueError, match="Unsafe"):
        guard.verify_sources(manifest, repo)
