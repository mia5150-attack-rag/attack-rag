"""Generation stage of the evaluation: put the frozen questions of one split to one system.

Writes <runs>/<run id>/outputs.jsonl (one line per answered question) and manifest.json. Reads questions
and the split only, never labels. Score the run afterwards with scripts/score_run.py.

Usage, from the repository root:
  python scripts/run_eval.py --system unguided --split dev --override unguided.event_sample_token_budget=3000
  python scripts/run_eval.py --system unguided --split dev --run-dir runs/<run id>      # resume after a lost session
  python scripts/run_eval.py --system unguided --split dev --dry-run --limit 5          # plumbing check, no model
  python scripts/run_eval.py --system rag --split test --allow-test                     # once per frozen configuration

Question sets: dev runs the main set (v0002); test runs the main set and the check set (D5, D33).
A resumed run must match the first session's config hash, prompt hash, split, system and commit.
The keyword baseline has its own fixed script (scripts/run_keyword_baseline.py, D18).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from attack_rag.config import Config, load_config
from attack_rag.eval.run import (
    OUTPUTS,
    load_questions,
    read_outputs,
    run_generation,
    select_questions,
    usage_totals,
)
from attack_rag.pipeline.prompt import load_prompt
from attack_rag.runlog import (
    _git_dirty,
    _git_sha,
    finish_manifest,
    set_seed,
    write_manifest,
)
from attack_rag.schemas import LLMResponse

SETS_FOR_SPLIT = {"dev": ("v0002",), "test": ("v0002", "check_v1")}
DRY_RUN_TEXT = "Summary: dry run, no model was called.\nTechniques:\nNONE\n"


class DryRunClient:
    """Returns a fixed answer without loading a model. For checking the plumbing only."""
    name = "dry-run"

    def generate(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                 temperature: float = 0.0, seed: int | None = None) -> LLMResponse:
        return LLMResponse(text=DRY_RUN_TEXT, model="dry-run")


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_split(path: Path) -> dict[str, str]:
    import csv
    with open(path, encoding="utf-8", newline="") as f:
        return {r["capture_id"]: r["split"] for r in csv.DictReader(f)}


def cleaned_chunks(cfg: Config):
    """capture_id -> the capture's cleaned events as LogChunks (one per event, expanded field policy)."""
    from attack_rag.ingest.chunk import chunk_cleaned_event, read_cleaned_events
    root = cfg.path("processed") / "otrf"

    def events_for_capture(capture_id: str):
        path = root / f"{capture_id}.jsonl"
        if not path.exists():
            sys.exit(f"cleaned events missing under {root}; run: python scripts/clean_otrf_data.py")
        return [chunk_cleaned_event(record) for record in read_cleaned_events(path)]

    return events_for_capture


def build_system(name: str, cfg: Config, prompt_text: str, dry_run: bool, cache: bool):
    if name == "keyword":
        sys.exit("the keyword baseline runs from scripts/run_keyword_baseline.py (method fixed in D18)")
    if dry_run:
        llm = DryRunClient()
    else:
        from attack_rag.llm.registry import get_client
        llm = get_client(cfg.llm, cache_dir=cfg.path("runs") / "llm_cache" if cache else None)
    if name == "unguided":
        from attack_rag.pipeline.unguided import UnguidedPipeline
        budget = cfg.unguided["event_sample_token_budget"]
        if budget is None:
            sys.exit("unguided.event_sample_token_budget is not set; it must equal the RAG arm's "
                     "retrieved-context budget (D12). Pass --override unguided.event_sample_token_budget=<n>")
        return UnguidedPipeline(llm, prompt_text, cleaned_chunks(cfg), token_budget=budget,
                                sample_seed=cfg.unguided["sample_seed"], seed=cfg.seed,
                                max_tokens=cfg.llm["max_tokens"], temperature=cfg.llm["temperature"])
    if name == "rag":
        sys.exit("the RAG arm is not wired: pipeline/rag.py is not written and the embedder and store "
                 "construction for the Kaggle index are not settled (handoff, 2026-11-17)")
    raise ValueError(name)


def identity(args, cfg: Config, prompt_hash: str, sets, split_file: Path, query_dir: Path) -> dict:
    """What must be identical between the sessions of one run."""
    return {"system": args.system, "split": args.split, "sets": list(sets), "dry_run": args.dry_run,
            "config_hash": cfg.hash(), "prompt_hash": prompt_hash, "git_sha": _git_sha(),
            "split_sha256": sha256(split_file),
            "query_files_sha256": {s: sha256(query_dir / f"{s}_queries.jsonl") for s in sets}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--system", choices=["keyword", "unguided", "rag"], required=True)
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--allow-test", action="store_true", help="required for --split test (D5)")
    parser.add_argument("--override", action="append", default=[], help="dotted key=value, repeatable")
    parser.add_argument("--run-dir", type=Path, help="resume the run in this directory")
    parser.add_argument("--limit", type=int, help="answer at most this many new questions in this session")
    parser.add_argument("--dry-run", action="store_true", help="fixed answer instead of a model; not a result")
    parser.add_argument("--cache", action="store_true", help="wrap the model client in the response cache")
    args = parser.parse_args()
    if args.split == "test" and not args.allow_test:
        sys.exit("test split refused without --allow-test (D5: test once per frozen configuration)")

    cfg = load_config(args.config, args.override)
    set_seed(cfg.seed)
    prompt_text, prompt_hash = load_prompt(cfg.path("prompts"), cfg.prompt["version"])
    sets = SETS_FOR_SPLIT[args.split]
    query_dir = cfg.path("eval") / "queries"
    split_file = cfg.path("eval") / "splits" / "split_v1.csv"
    questions = []
    for s in sets:
        questions += load_questions(query_dir / f"{s}_queries.jsonl", s)
    questions = select_questions(questions, load_split(split_file), args.split, allow_test=args.allow_test)
    ident = identity(args, cfg, prompt_hash, sets, split_file, query_dir)

    if args.run_dir:
        run_dir = args.run_dir
        manifest = json.loads((run_dir / "manifest.json").read_text())
        changed = [k for k, v in ident.items() if manifest.get("evaluation", {}).get(k) != v]
        if changed:
            sys.exit(f"cannot resume {run_dir}: differs from the first session in {', '.join(changed)}")
    else:
        tag = "dryrun-" if args.dry_run else ""
        run_dir = write_manifest(cfg, f"{tag}{args.system}-{args.split}", prompt_hash=prompt_hash)
        manifest = json.loads((run_dir / "manifest.json").read_text())
        manifest["evaluation"] = ident
        manifest["sessions"] = []
    session = {"started_at": datetime.now(timezone.utc).isoformat(), "git_dirty": _git_dirty(), "status": "running"}
    manifest["sessions"].append(session)
    manifest["status"] = "running"
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))

    print(f"{args.system} on {args.split}: {len(questions)} questions, run directory {run_dir}")
    system = build_system(args.system, cfg, prompt_text, args.dry_run, args.cache)
    t0 = time.time()
    status, counts = "failed", {}
    try:
        counts = run_generation(system, questions, run_dir, system_name=args.system, limit=args.limit,
                                progress=lambda done, total: print(f"  answered {done}/{total}", end="\r", flush=True))
        status = "completed" if counts["remaining"] == 0 else "aborted"
    except KeyboardInterrupt:
        status = "aborted"
        raise
    finally:
        totals = usage_totals(read_outputs(run_dir / OUTPUTS))  # whole run, all sessions
        manifest = finish_manifest(run_dir, status, tokens_in=totals["tokens_in"], tokens_out=totals["tokens_out"])
        manifest["generation"] = totals
        manifest["sessions"][-1].update({"ended_at": datetime.now(timezone.utc).isoformat(), "status": status,
                                         "seconds": round(time.time() - t0, 1), **counts})
        (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    print(f"\n{status}: {counts['answered']} answered this session, {counts['remaining']} remaining. "
          f"Score with: python scripts/score_run.py --run-dir {run_dir}")


if __name__ == "__main__":
    main()
