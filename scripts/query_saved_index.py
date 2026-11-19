"""Role in the study: runs one dense-retrieval search against a restored index of the development captures, to
confirm that a saved index works. It refuses test captures (D5).

Query a completed, restored index without rebuilding or reading cleaned source files.
"""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import time

from attack_rag.ingest.index_runtime import development_capture_ids, git_state, validate_runtime
from attack_rag.retrieval.embed import build_embedder
from attack_rag.retrieval.retrieve import retrieve
from attack_rag.retrieval.store import ChromaStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index-dir", required=True, type=Path)
    parser.add_argument("--capture-id", required=True, action="append")
    parser.add_argument("--query", required=True)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--device", choices=("cpu", "cuda:0"), default="cpu")
    parser.add_argument("--platform", choices=("local", "kaggle"), default="local")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--allow-off-platform-index", action="store_true",
                        help="Only the D19/D20 fallback; recorded explicitly in output")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.top_k < 1:
        parser.error("top-k must be positive")
    dev = development_capture_ids(Path("data/eval/splits/split_v1.csv"))
    if set(args.capture_id) - set(dev):
        raise ValueError("This development query runner blocks held-out test captures")
    manifest = json.loads((args.index_dir / "manifest.json").read_text())
    checkpoint = json.loads((args.index_dir / "checkpoint.json").read_text())
    if checkpoint.get("status") != "complete":
        raise ValueError("Index is not complete")
    if set(args.capture_id) - set(checkpoint["captures"]):
        raise ValueError("Requested capture is not present in this index")
    for name, recorded in manifest["packages"].items():
        if version(name) != recorded:
            raise ValueError(f"Package mismatch for {name}: use the recorded index environment")
    off_platform = manifest.get("runtime", {}).get("runtime_platform") != "kaggle"
    if args.platform == "kaggle" and off_platform and not args.allow_off_platform_index:
        raise ValueError("Off-platform index requires the explicit, recorded fallback flag")
    import torch
    runtime = validate_runtime(args.device, args.platform, torch, git_state(),
                               os.environ.get("EXPECTED_COMMIT"))
    started = time.monotonic()
    output = {**runtime, "started_at": datetime.now(timezone.utc).isoformat(),
        "status": "running", "index_checkpoint_id": args.index_dir.name,
        "index_built_off_platform": off_platform, "index_runtime": manifest.get("runtime"),
        "model": manifest["model"], "revision": manifest["revision"],
        "capture_ids": args.capture_id, "query": args.query, "top_k": args.top_k}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # One file per query/run; preserve previous failures and successes.
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(output, stream, indent=2)
    try:
        store = ChromaStore(str(args.index_dir / "chroma"), "cleaned_events")
        if store.collection.count() != checkpoint["committed_parts"]:
            raise ValueError("Restored collection count differs from checkpoint")
        embedder = build_embedder({"model": manifest["model"], "revision": manifest["revision"],
                                  "device": args.device, "local_files_only": args.offline})
        hits = retrieve(args.query, embedder, store, args.top_k, args.capture_id)
        output.update(status="completed", indexed_parts=store.collection.count(),
            results=[{"chunk_id": hit.chunk.chunk_id, "score": hit.score,
                      "text": hit.chunk.text, "metadata": dict(hit.chunk.metadata)} for hit in hits])
    except BaseException as error:
        output.update(status="aborted" if isinstance(error, KeyboardInterrupt) else "failed", error=str(error))
        raise
    finally:
        output.update(ended_at=datetime.now(timezone.utc).isoformat(),
                      wall_seconds=round(time.monotonic()-started, 3))
        output["gpu_allocation_hours"] = output["wall_seconds"] / 3600 if args.device == "cuda:0" else 0
        args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"Verified stored count and retrieved {len(hits)} scoped chunks; saved {args.output}")
    print("Evidence text is in the private output file, not printed in the notebook.")


if __name__ == "__main__":
    main()
