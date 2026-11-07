"""Local pre-migration checks only; never reads held-out events or gold labels.

Outputs contain evidence: keep them ignored/private and away from the blinded
question author. Reference-event coverage is NOT exhaustive retrieval recall.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import time

from attack_rag.ingest.chunk import chunk_cleaned_event, read_cleaned_events
from attack_rag.ingest.index_runtime import development_capture_ids, git_state
from attack_rag.ingest.token_split import split_chunk
from attack_rag.retrieval.embed import build_embedder
from attack_rag.retrieval.store import ChromaStore


def event_id(part_id):
    return part_id.partition(":part:")[0]


def reference_coverage(part_ids, reference_ids):
    """Count distinct reference events with >=1 returned part, not all evidence."""
    return len({event_id(value) for value in part_ids} & set(reference_ids))


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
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
        (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    save()
    try:
        dev = development_capture_ids(Path("data/eval/splits/split_v1.csv"))
        manifest = json.loads((args.index_dir / "manifest.json").read_text())
        checkpoint = json.loads((args.index_dir / "checkpoint.json").read_text())
        summary.update(index_id=args.index_dir.name, model=manifest["model"], revision=manifest["revision"],
                       split_sha256=digest("data/eval/splits/split_v1.csv"),
                       query_sha256=digest("data/eval/queries/v0002_queries.jsonl"))
        assert checkpoint["status"] == "complete", "Index incomplete"
        assert set(dev) <= set(checkpoint["captures"]), "Missing development captures"
        for name, expected in manifest["packages"].items():
            assert version(name) == expected, f"Package mismatch: {name}"
        summary["code_checks"] = {p: digest(p) == expected for p, expected in manifest["code"].items()}
        # The migration runner changed; evidence transformations must not change.
        assert all(ok for p, ok in summary["code_checks"].items() if p.startswith("src/")), "Evidence policy changed"
        store = ChromaStore(str(args.index_dir / "chroma"), "cleaned_events")
        summary["stored_parts"] = store.collection.count()
        assert summary["stored_parts"] == checkpoint["committed_parts"], "Stored count mismatch"
        save()
        print("Stored total matches completed checkpoint", flush=True)
        embedder = build_embedder({"model": manifest["model"], "revision": manifest["revision"],
                                  "device": "cpu", "local_files_only": True})
        count = lambda text: len(embedder.model.tokenizer(text, truncation=False)["input_ids"])
        references = []
        for capture in dev:
            path = Path("data/processed/otrf") / f"{capture}.jsonl"
            assert digest(path) == manifest["sources"][str(path)], "Cleaned source hash mismatch"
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
            indexed_ids, part_count = set(), 0
            while True:
                batch = store.collection.get(where={"capture_id": capture}, limit=5000,
                                             offset=part_count, include=[])["ids"]
                if not batch:
                    break
                indexed_ids.update(event_id(key) for key in batch)
                part_count += len(batch)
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
            print(f"Integrity passed for development capture {len(summary['captures'])}/7", flush=True)
        assert len(references) == 6, "Expected six previously inspected pilot reference events"
        summary["pilot_reference_count"] = len(references)
        summary["coverage_caveat"] = "Six non-exhaustive pilot reference events; >=1 part is an event hit, not complete evidence. No relevance gold for other captures."
        questions = [json.loads(line) for line in Path("data/eval/queries/v0002_queries.jsonl").read_text().splitlines()]
        questions = [q for q in questions if q["capture_id"] in dev]
        assert len(questions) == 48, "Unexpected development question set"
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
                print(f"Development query {len(summary['queries'])}/48: {row['status']}", flush=True)
        summary["status"] = "completed_with_query_errors" if any(q["status"] != "completed" for q in summary["queries"]) else "completed"
    except BaseException as error:
        summary.update(status="failed", error=str(error))
        raise
    finally:
        save()


if __name__ == "__main__":
    main()
