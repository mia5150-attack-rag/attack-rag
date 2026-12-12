"""Role in the study: the eight-answer pilot of 2026-11-22 on the development captures (docs/handoff.md, entries of
that date). It checked that generation completes on one T4 with the `efficient_sdpa` attention setting at both
evidence budgets then under consideration (D12) and with the 512-token answer cap (D40), and that the outputs can
be backed up and restored. It runs the first two development questions in each of the unguided and RAG arms
at 3,000 and 6,000 evidence tokens (eight answers total). It is a feasibility check, not the full 48-question
development evaluation or evidence of an accuracy improvement.

Run the opt-in eight-answer development pilot and verify a private backup.

Kaggle only, clean named commit, seven development captures. Notebook supplies
MIGRATION_KAGGLE_TOKEN privately to this process; ordinary model children do not
inherit it. Outputs and evidence never print to the notebook. No full/test sweep.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
DATASET_TITLE = "Attack RAG private efficient Qwen dev pilot"


def evaluation_command(root: Path, system: str, budget: int) -> list[str]:
    if system not in ("unguided", "rag") or budget not in (3000, 6000):
        raise ValueError("pilot allows only the two development arms and proposed budgets")
    command = [sys.executable, "scripts/run_eval.py", "--system", system, "--split", "dev", "--limit", "2",
               "--override", f"retrieval.context_token_budget={budget}",
               "--override", "llm.max_tokens=512", "--override", "llm.attention_backend=efficient_sdpa",
               "--override", f"paths.processed={root / 'processed'}",
               "--override", f"paths.runs={root / 'evaluation'}"]
    if system == "rag":
        command += ["--override", f"vector_store.index_dir={root / 'download/34e71f6f168516b1'}",
                    "--override", "embedding.device=cuda:0"]
    return command


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    args = parser.parse_args()
    root = args.run_dir.resolve()
    if not Path('/kaggle/working').is_dir() or not root.is_relative_to('/kaggle/working'):
        parser.error("run directory must be below /kaggle/working on Kaggle")
    if root.exists():
        parser.error("run directory exists; preserve the prior attempt")
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "0":
        parser.error("set CUDA_VISIBLE_DEVICES=0 before execution")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    if sha != args.expected_commit or subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=REPO, text=True).strip():
        parser.error("clean checkout at the exact expected commit required")
    token = os.environ.pop("MIGRATION_KAGGLE_TOKEN", "").strip()
    if not token:
        parser.error("private storage token must be supplied by notebook Secrets")
    from scripts.run_kaggle_timestamp_migration import package_opaque, unpack_opaque
    from scripts.verify_d36_source_compatibility import verify_sources

    root.mkdir()
    runs = root / "evaluation"
    runs.mkdir()
    state = {"status": "running", "stage": "starting", "commit": sha,
             "started_utc": datetime.now(timezone.utc).isoformat(), "run_dirs": {},
             "attention_backend": "efficient_sdpa", "answer_cap": 512, "budgets": [3000, 6000]}
    start = time.monotonic()

    def record(stage, **fields):
        state.update(stage=stage, elapsed_seconds=round(time.monotonic()-start, 2), **fields)
        (root / "status.json").write_text(json.dumps(state, indent=2))

    def command(argv, stage, env=None, timeout=900):
        record(stage)
        with (root / (stage + ".log")).open("w") as log:
            result = subprocess.run(argv, cwd=REPO, env=env, stdout=log,
                                    stderr=subprocess.STDOUT, timeout=timeout)
        if result.returncode:
            raise RuntimeError(stage + " failed; private log retained")

    storage = root / "storage-client-packages"
    helper = "scripts/run_kaggle_timestamp_migration.py"

    def storage_env():
        return dict(os.environ, KAGGLE_API_TOKEN=token, PYTHONPATH=str(storage))

    def backup():
        receipts = root / "receipts"
        receipts.mkdir()
        for p in list(root.glob("*.json")) + list(root.glob("*.log")):
            shutil.copy2(p, receipts / p.name)
        inputs = [(receipts, "receipts"), (runs, "evaluation")]
        if (root / "validation").is_dir():
            inputs.append((root / "validation", "validation"))
        upload = root / "private-upload"
        hashes = package_opaque(upload, inputs)
        ref = "xindmia/attack-rag-dev-efficient-pilot-" + uuid4().hex[:8]
        (upload / "dataset-metadata.json").write_text(json.dumps({
            "id": ref, "title": DATASET_TITLE,
            "licenses": [{"name": "other"}],
            "description": "Private development pilot evidence and diagnostics. No collaborators. Not for the blinded query author. Retain upstream terms; no additional license grant.",
        }))
        record("backup", private_dataset=ref + "/1", backup_files=len(hashes))
        command([sys.executable, helper, "--storage-op", "create", "--reference", ref,
                 "--folder", str(upload)], "backup-create", env=storage_env())
        restored = root / "private-restored"
        command([sys.executable, helper, "--storage-op", "download-opaque", "--reference", ref + "/1",
                 "--folder", str(restored)], "backup-download", env=storage_env())
        assert unpack_opaque(restored) == len(hashes)
        record("backup-verified", backup_verified=True)

    try:
        command([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--target",
                 str(storage), "kaggle==2.2.5"], "storage-install")
        download = root / "download"
        command([sys.executable, helper, "--storage-op", "download-opaque", "--reference",
                 "xindmia/attack-rag-dev-d36-index-opaque-6185aa61/1", "--folder", str(download)],
                "restore-index", env=storage_env())
        assert unpack_opaque(download) == 2174
        index = download / "34e71f6f168516b1"
        manifest = json.loads((index / "manifest.json").read_text())
        checkpoint = json.loads((index / "checkpoint.json").read_text())
        assert manifest["timestamp_policy"] == "D36-option-A-v1"
        assert manifest["runtime"]["git_sha"] == "2a33faeca84587b7a42d860dd79000a8473d7333"
        assert checkpoint["status"] == "complete" and checkpoint["events"] == 100090
        assert checkpoint["committed_parts"] == 276228 and len(checkpoint["captures"]) == 7
        (root / "source-compatibility.json").write_text(json.dumps(verify_sources(manifest, REPO), indent=2))
        command([sys.executable, "scripts/prepare_dev_captures.py", "--output-dir", str(root / "processed/otrf")],
                "prepare-dev")
        cleaning = json.loads((root / "processed/otrf/cleaning_report_dev.json").read_text())
        assert cleaning["captures_processed"] == 7 and cleaning["retained_events"] == 100090
        command([sys.executable, "scripts/query_saved_index.py", "--index-dir", str(index),
                 "--capture-id", "SDWIN-201018195009", "--query", "What techniques occurred on WORKSTATION5?",
                 "--top-k", "5", "--device", "cuda:0", "--platform", "kaggle",
                 "--output", str(root / "smoke-query.json")], "warm-embedder")
        command([sys.executable, "scripts/validate_dev_retrieval.py", "--index-dir", str(index),
                 "--input-dir", str(root / "processed/otrf"), "--allow-d36-comment-compatibility",
                 "--device", "cuda:0", "--platform", "kaggle", "--output-dir", str(root / "validation")],
                "validate-dev")
        validation = json.loads((root / "validation/summary.json").read_text())
        assert validation["status"] == "completed" and len(validation["captures"]) == 7
        assert len(validation["queries"]) == 48
        assert sum(len(q["results"]) for q in validation["queries"]) == 192
        for budget in (3000, 6000):
            for system in ("unguided", "rag"):
                before = set(runs.glob("*/manifest.json"))
                command(evaluation_command(root, system, budget), f"pilot-{system}-{budget}", timeout=3600)
                added = set(runs.glob("*/manifest.json")) - before
                assert len(added) == 1
                path = added.pop().parent
                m = json.loads((path / "manifest.json").read_text())
                assert m["system_facts"]["attention_implementation"] == "attack_rag_efficient_sdpa_v1"
                assert len((path / "outputs.jsonl").read_text().splitlines()) == 2
                state["run_dirs"][f"{system}-{budget}"] = str(path)
                (root / "evaluation-run-map.json").write_text(json.dumps(state["run_dirs"], indent=2))
                record("pilot-condition-completed", completed_pilot_runs=len(state["run_dirs"]))
        record("generation-completed", generation_status="completed", pilot_answers=8)
    except BaseException as error:
        record(state["stage"], generation_status="failed", error_type=type(error).__name__)
    try:
        backup()
    except BaseException as error:
        record(state["stage"], status="failed", backup_error_type=type(error).__name__)
        return 1
    success = state.get("generation_status") == "completed"
    record("completed", status="completed" if success else "failed", ended_utc=datetime.now(timezone.utc).isoformat())
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
