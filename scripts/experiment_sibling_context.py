"""Role in the study: retrieval experiment E1. It tests adding the other parts of the top retrieved events to
the evidence, under the same token budget as plain dense retrieval. Experimental: it produces no reported
number, and no method tested here was adopted (docs/RETRIEVAL_IMPROVEMENT_LOG.md).

Replay six dev-pilot rankings with budget-matched dense/sibling context selection.

Not an adopted retrieval policy; no fresh search, re-embedding, Qwen, or test data.
Detailed outputs contain evidence and must remain private under D6.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import time

from attack_rag.ingest.index_runtime import development_capture_ids, git_state
from attack_rag.ingest.chunk import read_cleaned_events
from attack_rag.retrieval.context_expansion import (
    parent_event_id, sibling_candidates, pack_context, render_context)
from attack_rag.retrieval.store import ChromaStore
from attack_rag.schemas import LogChunk
from attack_rag.retrieval.related_events import build_process_links, related_candidates
from attack_rag.eval.retrieval_regression import compare_evidence
from validate_dev_retrieval import digest

CAPTURE = "SDWIN-201018195009"


def metrics(chunks, references, probes):
    ids = {chunk.chunk_id for chunk in chunks}
    events = {parent_event_id(value) for value in ids}
    return {"chunks": len(chunks), "events": len(events),
            "reference_events_hit": len(events & set(references)),
            "reference_events_complete": sum(set(parts) <= ids for parts in references.values()),
            "reference_event_ids_hit": sorted(events & set(references)),
            "reference_event_ids_complete": sorted(key for key, parts in references.items() if set(parts) <= ids),
            "evidence_probes": {name: bool(ids & parts) for name, parts in probes.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index-dir", required=True, type=Path)
    parser.add_argument("--rankings", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--related-events", action="store_true", help="E2: add the fixed GUID-only experimental arm")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    summary = {"status": "running", "started_at": datetime.now(timezone.utc).isoformat(),
               **git_state(), "platform": "local", "gpu_hours": 0, "reported_result": False,
               "capture_id": CAPTURE, "index_id": args.index_dir.name,
               "budgets": [1024, 2048, 4096], "seed_count": 5, "dense_pool": 50,
               "token_budget_unit": "pinned MiniLM tokenizer, not Qwen tokens",
               "ranking_sha256": digest(args.rankings), "outcomes": []}
    summary.update(experiment="E2" if args.related_events else "E1", max_related_events=8,
                   related_link="same capture/host/owner-or-source GUID only; no PID/time fallback")
    def save():
        summary["wall_seconds"] = round(time.monotonic() - started, 3)
        (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    save()
    try:
        if CAPTURE not in development_capture_ids(Path("data/eval/splits/split_v1.csv")):
            raise ValueError("Pilot must be development, not held out")
        manifest = json.loads((args.index_dir / "manifest.json").read_text())
        checkpoint = json.loads((args.index_dir / "checkpoint.json").read_text())
        if checkpoint["status"] != "complete" or checkpoint["captures"] != [CAPTURE]:
            raise ValueError("Only the completed single-development-pilot index is allowed")
        summary.update(model=manifest["model"], revision=manifest["revision"],
                       script_sha256=digest(__file__),
                       selector_sha256=digest("src/attack_rag/retrieval/context_expansion.py"),
                       manifest_sha256=digest(args.index_dir / "manifest.json"))
        baseline_path = args.rankings.parent / "summary.json"
        baseline = json.loads(baseline_path.read_text())
        if baseline["status"] != "completed" or any(
                baseline[key] != summary[key] for key in ("index_id", "model", "revision")):
            raise ValueError("Rankings must come from a completed validation of this index/model")
        summary["baseline_summary_sha256"] = digest(baseline_path)
        for path, expected_hash in manifest["code"].items():
            if path.startswith("src/") and digest(path) != expected_hash:
                raise ValueError("Source policy differs from indexed policy")
        for package, expected in manifest["packages"].items():
            if version(package) != expected:
                raise ValueError(f"Environment mismatch: {package}")
        store = ChromaStore(str(args.index_dir / "chroma"), "cleaned_events")
        if store.collection.count() != checkpoint["committed_parts"]:
            raise ValueError("Stored count mismatch")
        actual = store.collection.get(where={"capture_id": CAPTURE}, include=["documents", "metadatas"])
        if len(actual["ids"]) != checkpoint["committed_parts"]:
            raise ValueError("Unexpected capture membership")
        stored = {key: LogChunk(key, meta["capture_id"], text, meta) for key, text, meta in
                  zip(actual["ids"], actual["documents"], actual["metadatas"])}
        siblings = defaultdict(list)
        for chunk in stored.values():
            chunk.validate()
            siblings[parent_event_id(chunk.chunk_id)].append(chunk)
        path = Path("data/processed/otrf") / f"{CAPTURE}.jsonl"
        expected = [value for name, value in manifest["sources"].items() if Path(name).name == path.name]
        if len(expected) != 1 or digest(path) != expected[0]:
            raise ValueError("Source hash mismatch")
        records = list(read_cleaned_events(path))
        links = build_process_links(records, CAPTURE) if args.related_events else {}
        summary["source_sha256"] = expected[0]
        summary["related_selector_sha256"] = digest("src/attack_rag/retrieval/related_events.py")
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(manifest["model"], revision=manifest["revision"], local_files_only=True)
        # Context is not sent through MiniLM: its tokenizer is only a fixed ruler.
        count = lambda text: len(tokenizer(text, add_special_tokens=True, truncation=False,
                                           verbose=False)["input_ids"])
        rankings = [json.loads(line) for line in args.rankings.read_text().splitlines()]
        rankings = [r for r in rankings if r["k"] == 50]
        if len(rankings) != 6 or len({r["query_id"] for r in rankings}) != 6:
            raise ValueError("Expected six pilot top-50 rankings")
        contexts = []
        # Selection uses rankings and same-event links ONLY. No reference/probe input.
        for row in rankings:
            if not row["query_id"].startswith(CAPTURE + ":"):
                raise ValueError("Out-of-scope query")
            if len(row["hits"]) != 50 or len({h["id"] for h in row["hits"]}) != 50:
                raise ValueError("Expected 50 unique dense candidates")
            ranked = []
            for hit in row["hits"]:
                chunk = stored[hit["id"]]
                if chunk.text != hit["text"] or dict(chunk.metadata) != hit["metadata"]:
                    raise ValueError("Saved ranking differs from stored evidence")
                ranked.append(chunk)
            expanded = sibling_candidates(ranked, siblings, seed_count=5)
            arms = [("dense_only", ranked), ("siblings", expanded)]
            if args.related_events:
                arms.append(("related_plus_siblings", related_candidates(ranked, siblings, links, 5, 8)))
            for budget in summary["budgets"]:
                for arm, candidates in arms:
                    selected, tokens, skipped = pack_context(candidates, count, budget)
                    contexts.append({"query_id": row["query_id"], "budget": budget, "arm": arm,
                                     "tokens": tokens, "selected": selected, "skipped": skipped})
        # Evaluation references are loaded only AFTER all contexts have been selected.
        refs = [r for r in records if r["source"]["member_index"] == 0
                and r["source"]["line"] in {17,74,75,76,83,107}]
        if len(refs) != 6:
            raise ValueError("Expected six non-exhaustive reference events")
        references = {f"event:{r['event_key']}": [c.chunk_id for c in siblings[f"event:{r['event_key']}"]] for r in refs}
        probes = defaultdict(set)
        for row in refs:
            for chunk in siblings[f"event:{row['event_key']}"]:
                text = chunk.text.lower()
                line = row["source"]["line"]
                if line in {17,107} and "minidump" in text and "comsvcs.dll" in text:
                    probes["launch_command"].add(chunk.chunk_id)
                if line == 75 and "targetfilename:" in text and "lsass-comsvcs.dmp" in text:
                    probes["dump_file_creation"].add(chunk.chunk_id)
                if line in {74,76} and "calltrace" in text and "comsvcs.dll" in text:
                    probes["access_call_trace"].add(chunk.chunk_id)
                if line == 83 and "imageloaded:" in text and "comsvcs.dll" in text:
                    probes["module_load"].add(chunk.chunk_id)
        if set(probes) != {"launch_command", "dump_file_creation", "access_call_trace", "module_load"}:
            raise ValueError("Missing evaluator probes")
        with (args.output_dir / "contexts.jsonl").open("x") as output:
            for row in contexts:
                selected = row.pop("selected")
                outcome = {**row, **metrics(selected, references, probes)}
                outcome["chunk_ids"] = [c.chunk_id for c in selected]
                summary["outcomes"].append(outcome)
                output.write(json.dumps({**outcome, "chunk_ids": [c.chunk_id for c in selected],
                                         "context": render_context(selected)}) + "\n")
        paired = []
        groups = defaultdict(dict)
        for outcome in summary["outcomes"]:
            groups[(outcome["query_id"], outcome["budget"])][outcome["arm"]] = outcome
        for (query, budget), group in groups.items():
            pairs = [("dense_only", "siblings")]
            if args.related_events:
                pairs += [("siblings", "related_plus_siblings"), ("dense_only", "related_plus_siblings")]
            for old, new in pairs:
                changes = compare_evidence(group[old], group[new])
                paired.append({"query_id": query, "budget": budget, "before": old, "after": new,
                               **changes,
                               "dropped_context_chunks": sorted(set(group[old]["chunk_ids"])-set(group[new]["chunk_ids"])),
                               "added_context_chunks": sorted(set(group[new]["chunk_ids"])-set(group[old]["chunk_ids"]))})
        summary["paired_changes"] = paired
        summary.update(status="completed", caveat="Single pilot, non-exhaustive references/probes, no incident queries or Qwen; not accuracy or exhaustive recall. Budget is a maximum, not equal actual tokens. No policy adopted.")
    except BaseException as error:
        summary.update(status="failed", error=str(error))
        raise
    finally:
        save()
    print(f"Completed {len(summary['outcomes'])} context comparisons; private output: {args.output_dir}")


if __name__ == "__main__":
    main()
