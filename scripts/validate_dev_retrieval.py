"""Role in the study: checks of the retrieval step on the development captures
(docs/RAG_VALIDATION_CHECKLIST.md). It reads neither test captures nor labels.

Development checks only; never reads held-out events or gold labels.

Outputs contain evidence: keep them ignored/private and away from the blinded
question author. Reference-event coverage is NOT exhaustive retrieval recall.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import time

from attack_rag.ingest.chunk import chunk_cleaned_event, read_cleaned_events
from attack_rag.ingest.index_runtime import development_capture_ids, git_state, validate_runtime
from attack_rag.ingest.token_split import split_chunk
from attack_rag.retrieval.embed import build_embedder
from attack_rag.retrieval.store import ChromaStore


def event_id(part_id):
    return part_id.partition(":part:")[0]


def reference_coverage(part_ids, reference_ids):
    """Count distinct reference events with >=1 returned part, not all evidence."""
    return len({event_id(value) for value in part_ids} & set(reference_ids))


def select_development(dev, requested):
    selected = sorted(set(requested or dev))
    if set(selected) - set(dev):
        raise ValueError("Only development captures may be selected")
    return selected


def reusable_audits(previous, current, selected):
    if current.get("runtime_platform") == "kaggle" and previous.get("runtime_platform") != "kaggle":
        raise ValueError("Kaggle validation cannot reuse local audit results")
    for key in ("index_id", "model", "revision", "split_sha256", "query_sha256", "stored_parts", "code_checks"):
        if previous[key] != current[key]:
            raise ValueError(f"Cannot reuse audit: {key} changed")
    captures = {c["capture_id"]: c for c in previous["captures"]}
    if set(captures) - set(selected):
        raise ValueError("Resume contains out-of-scope captures")
    return captures


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def main():
    if not __debug__:
        raise RuntimeError("Run validation without -O; invariant checks must remain enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--capture-id", action="append", help="Optional explicit development subset")
    parser.add_argument("--input-dir", type=Path, default=Path("data/processed/otrf"))
    parser.add_argument("--device", choices=("cpu", "cuda:0"), default="cpu")
    parser.add_argument("--platform", choices=("local", "kaggle"), default="local")
    parser.add_argument("--resume-integrity-from", type=Path,
                        help="Reuse completed capture audits after verifying index, inputs and policy again")
    parser.add_argument("--allow-d36-comment-compatibility", action="store_true",
                        help="Verify the original D36 source and the documented cleaner comment-only rewrite")
    args = parser.parse_args()
    # A new directory preserves prior successful/failed run records.
    args.output_dir.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    summary = {"status": "running", "started_at": datetime.now(timezone.utc).isoformat(),
               **git_state(), "platform": "local", "embedding_device": "cpu",
               "gpu_hours": 0, "reported_result": False, "captures": [],
               "queries": [], "scope": "development only; local preliminary validation"}
    def save():
        summary["wall_seconds"] = round(time.monotonic() - started, 3)
        summary["gpu_hours"] = summary["wall_seconds"] / 3600 if summary.get("gpu") else 0
        (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    save()
    try:
        dev = development_capture_ids(Path("data/eval/splits/split_v1.csv"))
        selected = select_development(dev, args.capture_id)
        summary["selected_capture_ids"] = selected
        manifest = json.loads((args.index_dir / "manifest.json").read_text())
        import torch
        summary.update(validate_runtime(args.device, args.platform, torch, git_state(),
                                        os.environ.get("EXPECTED_COMMIT")))
        summary["platform"] = args.platform
        if args.platform == "kaggle":
            if manifest.get("runtime", {}).get("runtime_platform") != "kaggle":
                raise ValueError("Kaggle validation requires the Kaggle-built development index")
            summary.update(reference_platform=True, scope="development only; Kaggle validation; not held-out attribution scores")
        checkpoint = json.loads((args.index_dir / "checkpoint.json").read_text())
        summary.update(index_id=args.index_dir.name, model=manifest["model"], revision=manifest["revision"],
                       split_sha256=digest("data/eval/splits/split_v1.csv"),
                       query_sha256=digest("data/eval/queries/v0002_queries.jsonl"))
        assert checkpoint["status"] == "complete", "Index incomplete"
        assert set(selected) <= set(checkpoint["captures"]), "Missing selected development captures"
        for name, expected in manifest["packages"].items():
            assert version(name) == expected, f"Package mismatch: {name}"
        summary["code_checks"] = {p: digest(p) == expected for p, expected in manifest["code"].items()}
        # The migration runner changed; evidence transformations must not change.
        if args.allow_d36_comment_compatibility:
            import sys
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            from scripts.verify_d36_source_compatibility import verify_sources
            summary["source_compatibility"] = verify_sources(manifest, Path.cwd())
        else:
            assert all(ok for p, ok in summary["code_checks"].items() if p.startswith("src/")), "Evidence policy changed"
        store = ChromaStore(str(args.index_dir / "chroma"), "cleaned_events")
        summary["stored_parts"] = store.collection.count()
        assert summary["stored_parts"] == checkpoint["committed_parts"], "Stored count mismatch"
        previous_captures = {}
        if args.resume_integrity_from:
            previous = json.loads((args.resume_integrity_from / "summary.json").read_text())
            previous_captures = reusable_audits(previous, summary, selected)
            summary["resumed_integrity_from"] = str(args.resume_integrity_from)
        save()
        print("Stored total matches completed checkpoint", flush=True)
        embedder = build_embedder({"model": manifest["model"], "revision": manifest["revision"],
                                  "device": args.device, "local_files_only": True})
        count = lambda text: len(embedder.model.tokenizer(text, truncation=False)["input_ids"])
        references = []
        for capture in selected:
            path = args.input_dir / f"{capture}.jsonl"
            source_hashes = [h for p, h in manifest["sources"].items() if Path(p).name == path.name]
            assert len(source_hashes) == 1 and digest(path) == source_hashes[0], "Cleaned source hash mismatch"
            if capture in previous_captures:
                summary["captures"].append(previous_captures[capture])
                if capture == "SDWIN-201018195009":
                    references.extend(f"event:{r['event_key']}" for r in read_cleaned_events(path)
                                      if r["source"]["member_index"] == 0 and r["source"]["line"] in {17, 107, 83, 76, 75, 74})
                save()
                print(f"Reused verified development audit {len(summary['captures'])}/{len(selected)}", flush=True)
                continue
            source_ids, samples = set(), []
            for row in read_cleaned_events(path):
                key = f"event:{row['event_key']}"
                assert key not in source_ids, "Duplicate cleaned event"
                source_ids.add(key)
                is_reference = (capture == "SDWIN-201018195009" and row["source"]["member_index"] == 0
                                and row["source"]["line"] in {17, 107, 83, 76, 75, 74})
                if not samples or is_reference:
                    samples.append(row)
                if is_reference:
                    references.append(key)
            # IDs only: one scoped read avoids repeatedly sorting/scanning the same
            # large collection at increasing offsets. No held-out text is returned.
            batch = store.collection.get(where={"capture_id": capture}, include=[])["ids"]
            part_count = len(batch)
            indexed_ids = {event_id(key) for key in batch}
            assert indexed_ids == source_ids, "Missing or stale development event IDs"
            audited_parts = 0
            for row in samples:
                original = chunk_cleaned_event(row)
                parts = split_chunk(original, count, embedder.max_tokens, manifest["context_budget"])
                actual = store.collection.get(ids=[part.chunk.chunk_id for part in parts],
                                              include=["documents", "metadatas"])
                lookup = {key: (text, meta) for key, text, meta in
                          zip(actual["ids"], actual["documents"], actual["metadatas"])}
                assert len(lookup) == len(parts), "Missing expected sample part"
                for part in parts:
                    assert lookup[part.chunk.chunk_id] == (part.chunk.text, dict(part.chunk.metadata)), "Stored evidence mismatch"
                    assert count(part.chunk.text) <= embedder.max_tokens, "Oversized stored part"
                audited_parts += len(parts)
            summary["captures"].append({"capture_id": capture, "source_events": len(source_ids),
                 "stored_parts": part_count, "event_ids_match": True,
                 "sampled_events": len(samples), "sampled_parts_verified": audited_parts})
            save()
            print(f"Integrity passed for development capture {len(summary['captures'])}/{len(selected)}", flush=True)
        if "SDWIN-201018195009" in selected:
            assert len(references) == 6, "Expected six previously inspected pilot reference events"
        summary["pilot_reference_count"] = len(references)
        summary["coverage_caveat"] = "Six non-exhaustive pilot reference events; >=1 part is an event hit, not complete evidence. No relevance gold for other captures."
        questions = [json.loads(line) for line in Path("data/eval/queries/v0002_queries.jsonl").read_text().splitlines()]
        questions = [q for q in questions if q["capture_id"] in selected]
        if selected == dev:
            assert len(questions) == 48, "Unexpected development question set"
        if not questions:
            raise ValueError("No development questions for selected captures")
        summary["planned_queries"] = len(questions)
        with (args.output_dir / "retrieved_evidence.jsonl").open("x") as evidence:
            for question in questions:
                row = {"query_id": question["query_id"], "use": question["use"],
                       "capture_id": question["capture_id"], "results": []}
                try:
                    vector = embedder.embed([question["text"]])[0]
                    for k in (5, 10, 20, 50):
                        hits = store.query(vector, k, [question["capture_id"]])
                        assert hits and all(h.chunk.capture_id == question["capture_id"] for h in hits), "Scope leak or empty result"
                        ids = [h.chunk.chunk_id for h in hits]
                        result = {"k": k, "returned": len(hits), "unique_events": len(set(map(event_id, ids)))}
                        if question["capture_id"] == "SDWIN-201018195009":
                            result["pilot_reference_events_hit"] = reference_coverage(ids, references)
                        row["results"].append(result)
                        evidence.write(json.dumps({"query_id": question["query_id"], "k": k,
                             "hits": [{"id": h.chunk.chunk_id, "score": h.score,
                                       "text": h.chunk.text, "metadata": dict(h.chunk.metadata)} for h in hits]}) + "\n")
                        evidence.flush()
                    row["status"] = "completed"
                except ValueError as error:
                    row.update(status="failed", error=str(error))
                summary["queries"].append(row)
                save()
                print(f"Development query {len(summary['queries'])}/{len(questions)}: {row['status']}", flush=True)
        summary["status"] = "completed_with_query_errors" if any(q["status"] != "completed" for q in summary["queries"]) else "completed"
    except BaseException as error:
        summary.update(status="failed", error=str(error))
        raise
    finally:
        save()


if __name__ == "__main__":
    main()
