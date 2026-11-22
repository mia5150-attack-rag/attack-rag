"""Stream cleaned-event-v1 records into a resumable local MiniLM/Chroma index.

Explicitly select --capture-id (repeatable), --fixture, or --all. Generated outputs
and provenance stay under ignored data/processed/cleaned_index by default.
"""
import argparse
import hashlib
import json
import shutil
import time
import os
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path

from attack_rag.ingest.chunk import chunk_cleaned_event, read_cleaned_events
from attack_rag.ingest.token_split import split_chunk
from attack_rag.ingest.index_runtime import (development_capture_ids, git_state, validate_runtime,
                                           validate_development_scope)
from attack_rag.retrieval.embed import build_embedder
from attack_rag.retrieval.retrieve import retrieve
from attack_rag.retrieval.store import ChromaStore


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def save_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--capture-id", action="append")
    group.add_argument("--fixture", action="store_true")
    group.add_argument("--all", action="store_true")
    group.add_argument("--dev", action="store_true", help="Only the seven frozen development captures")
    parser.add_argument("--split-file", type=Path, default=Path("data/eval/splits/split_v1.csv"))
    parser.add_argument("--device", choices=("cpu", "cuda:0"), default="cpu")
    parser.add_argument("--platform", choices=("local", "kaggle"), default="local")
    parser.add_argument("--revision", help="Pin an explicit MiniLM commit; otherwise resolve once from Hub/cache")
    parser.add_argument("--offline", action="store_true", help="Require cached model files")
    parser.add_argument("--plan", action="store_true", help="Print selection/settings without touching data/models/index")
    parser.add_argument("--allow-test-after-freeze", action="store_true",
                        help="Explicit override only after the team freezes the configuration")
    parser.add_argument("--input-dir", type=Path, default=Path("data/processed/otrf"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed/cleaned_index"))
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--query", default="What activity occurred on the host?")
    parser.add_argument("--skip-smoke-query", action="store_true",
                        help="Engineering-only build: do not retrieve evidence after indexing")
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("batch-size must be positive")
    if args.dev:
        args.capture_id = development_capture_ids(args.split_file)
    if args.plan:
        print(json.dumps({"capture_ids": args.capture_id, "selection": "dev" if args.dev else
            "fixture" if args.fixture else "all" if args.all else "explicit",
            "device": args.device, "platform": args.platform, "batch_size": args.batch_size}, indent=2))
        return
    if args.fixture:
        files = [Path("tests/fixtures/cleaned_events_v1/cleaned_sample.jsonl")]
    elif args.capture_id:
        files = [args.input_dir / f"{capture}.jsonl" for capture in sorted(set(args.capture_id))]
    else:
        files = sorted(args.input_dir.glob("*.jsonl"))
        # Require the complete manifest-defined selection, never silently index a partial directory.
        import csv
        with Path("data/raw/otrf/MANIFEST.csv").open() as stream:
            required = {row["capture_id"] for row in csv.DictReader(stream)}
        if {path.stem for path in files} != required:
            raise ValueError("--all requires all 66 cleaned capture files; run clean_otrf_data.py first")
    if not files or any(not path.is_file() for path in files):
        raise ValueError("Requested cleaned input files are missing")
    if args.platform == "kaggle":
        validate_development_scope([] if args.fixture else [path.stem for path in files],
                                   development_capture_ids(args.split_file), args.allow_test_after_freeze)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    # Resolve a snapshot before loading; a new Kaggle session need not have a cache.
    import torch
    runtime = validate_runtime(args.device, args.platform, torch, git_state(),
                               os.environ.get("EXPECTED_COMMIT"))
    from huggingface_hub import hf_hub_download
    model_name = "sentence-transformers/all-MiniLM-L6-v2"
    cached = hf_hub_download(model_name, "config.json", revision=args.revision,
                             local_files_only=args.offline)
    revision = Path(cached).parent.name
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("Could not resolve cached model revision")
    sources = {str(path): file_hash(path) for path in files}
    code = {name: file_hash(Path(name)) for name in (
        "src/attack_rag/ingest/chunk.py", "src/attack_rag/ingest/field_policy.py",
        "src/attack_rag/ingest/token_split.py", "src/attack_rag/retrieval/embed.py",
        "src/attack_rag/ingest/index_runtime.py", "scripts/index_cleaned_otrf.py")}
    # Index batches/checkpoint identity includes dependency versions and policy source.
    from importlib.metadata import version
    identity = {"sources": sources, "code": code, "model": model_name, "revision": revision,
        "normalized": True, "metric": "cosine", "batch_size": args.batch_size,
        "policy": "cleaned-expanded-v1", "context_budget": 128,
        "runtime": runtime, "split_sha256": file_hash(args.split_file) if args.dev else None,
        "selection": "dev" if args.dev else "fixture" if args.fixture else "all" if args.all else "explicit",
        "packages": {name: version(name) for name in ("torch", "transformers", "sentence-transformers", "chromadb")}}
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    directory = args.output_dir / digest[:16]
    directory.mkdir(exist_ok=True)
    save_json(directory / "manifest.json", identity)
    session_started = time.monotonic()
    session_file = directory / f"session_{uuid4().hex}.json"
    session = {**runtime, "index_checkpoint_id": digest[:16],
               "started_at": datetime.now(timezone.utc).isoformat(), "status": "running"}
    save_json(session_file, session)
    def finish_session(status, error=None):
        try:
            if args.device == "cuda:0":
                torch.cuda.synchronize()
        except Exception as sync_error:
            session["cuda_sync_error"] = str(sync_error)
        seconds = round(time.monotonic() - session_started, 3)
        session.update(status=status, ended_at=datetime.now(timezone.utc).isoformat(),
                       wall_seconds=seconds, error=error,
                       gpu_allocation_hours=seconds / 3600 if args.device == "cuda:0" else 0)
        save_json(session_file, session)
    try:
        run_index(args, files, directory, model_name, revision)
    except BaseException as error:
        finish_session("aborted" if isinstance(error, KeyboardInterrupt) else "failed", str(error))
        raise
    finish_session("completed")


def run_index(args, files, directory, model_name, revision):
    checkpoint = directory / "checkpoint.json"
    state = json.loads(checkpoint.read_text()) if checkpoint.exists() else {
        "committed_parts": 0, "batches": 0, "status": "building", "elapsed_seconds": 0}
    if state.get("status") == "complete":
        print(f"Already complete: {directory}", flush=True)
    embedder = build_embedder({"model": model_name, "revision": revision,
                              "device": args.device, "local_files_only": args.offline})
    def count(text):
        return len(embedder.model.tokenizer(text, truncation=False, add_special_tokens=True)["input_ids"])
    store = ChromaStore(str(directory / "chroma"), "cleaned_events")
    if store.collection.count() < state["committed_parts"]:
        raise ValueError("Index is shorter than checkpoint; restore/rebuild this generated index")
    started = time.monotonic()
    batch, references = [], []
    seen_parts, event_count, split_events = 0, 0, 0
    captures = set()

    def flush():
        nonlocal batch, references
        if not batch:
            return
        if shutil.disk_usage(directory).free < 3 * 1024 ** 3:
            raise RuntimeError("Less than 3 GiB free; checkpoint retained, stop before further indexing")
        vectors = embedder.embed([chunk.text for chunk in batch])
        store.add(batch, vectors)
        save_json(directory / f"provenance_{state['batches']:06d}.json", references)
        state["committed_parts"] += len(batch)
        state["batches"] += 1
        state["status"] = "building"
        save_json(checkpoint, state)
        if state["batches"] % 10 == 0:
            print(f"Indexed {state['committed_parts']} parts; {time.monotonic()-started:.1f}s this session", flush=True)
        batch, references = [], []

    if state.get("status") != "complete":
        try:
            skip = state["committed_parts"]
            for path in files:
                print(f"Reading {path.name}", flush=True)
                for record in read_cleaned_events(path):
                    if not args.fixture and record["capture_id"] != path.stem:
                        raise ValueError("Cleaned record capture does not match its selected file")
                    event_count += 1
                    captures.add(record["capture_id"])
                    original = chunk_cleaned_event(record)
                    parts = split_chunk(original, count, embedder.max_tokens, context_token_budget=128)
                    split_events += len(parts) > 1
                    for part in parts:
                        seen_parts += 1
                        if seen_parts <= skip:
                            continue
                        batch.append(part.chunk)
                        references.append({"chunk_id": part.chunk.chunk_id, "event_key": record["event_key"],
                            "capture_id": record["capture_id"], "source": record["source"],
                            "start": part.start, "end": part.end, "prefix": part.prefix,
                            "tokens": count(part.chunk.text)})
                        if len(batch) >= args.batch_size:
                            flush()
            flush()
            if store.collection.count() != seen_parts:
                raise ValueError("Stored chunk count does not match generated parts")
            state.update(status="complete", events=event_count, split_events=split_events,
                         captures=sorted(captures), max_tokens=embedder.max_tokens, dimensions=384)
        except Exception as error:
            state.update(status="failed", error=str(error))
            save_json(checkpoint, state)
            raise
        state["elapsed_seconds"] += round(time.monotonic() - started, 2)
        state.pop("error", None)
        save_json(checkpoint, state)
    if getattr(args, "skip_smoke_query", False):
        print(json.dumps(state, indent=2), flush=True)
        print("Engineering-only build complete; no smoke query executed", flush=True)
        return
    reopened = ChromaStore(str(directory / "chroma"), "cleaned_events")
    scoped = state["captures"][:1]
    hits = retrieve(args.query, embedder, reopened, 5, scoped)
    save_json(directory / "retrieval_smoke.json", {"query": args.query, "capture_ids": scoped,
        "results": [{"chunk_id": hit.chunk.chunk_id, "score": hit.score,
                     "text": hit.chunk.text, "metadata": dict(hit.chunk.metadata)} for hit in hits]})
    print(json.dumps(state, indent=2), flush=True)
    print(f"Index reopened; {len(hits)} capture-filtered results. Outputs: {directory}", flush=True)


if __name__ == "__main__":
    main()
