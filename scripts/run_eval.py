"""Role in the study: stage 1 of the evaluation, generation. It puts the frozen questions of one split to one model
condition and saves the answers (report Section 4.1 and Appendix C; D37).

The three model conditions of the report (Section 3.2) are run as:
  no-retrieval        --system unguided
  vector search       --system rag --override retrieval.method=dense_dedup
  combined retrieval  --system rag --override retrieval.method=hybrid_field_dedup

Writes <runs>/<run id>/outputs.jsonl (one line per answered question) and manifest.json. Reads questions
and the split only, never labels. Score the run afterwards with scripts/score_run.py.

Usage, from the repository root:
  python scripts/run_eval.py --system unguided --split dev --override retrieval.context_token_budget=3000
  python scripts/run_eval.py --system rag --split dev --override retrieval.context_token_budget=3000 \
      --override vector_store.index_dir=<index checkpoint> --override embedding.device=cuda:0
  python scripts/run_eval.py --system rag --split dev --run-dir runs/<run id> ...       # resume: same overrides
  python scripts/run_eval.py --system unguided --split dev --dry-run --limit 5 ...      # plumbing check, no model
  python scripts/run_eval.py --system rag --split test --allow-test ...                 # once per frozen configuration

Every model condition takes one evidence budget, retrieval.context_token_budget (D12). The code calls a
condition a system or an arm, and calls both retrieval conditions the RAG arm; its methods are described in
src/attack_rag/pipeline/rag.py and docs/RAG_ARM.md. The settings of the reported test runs are in the README
and in report Appendix C.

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

# Which query sets each split uses: the check set is scored on test captures only (D5, D33).
SETS_FOR_SPLIT = {"dev": ("v0002",), "test": ("v0002", "check_v1")}
# The fixed answer of a dry run, in the layout the prompt asks for.
DRY_RUN_TEXT = "Summary: dry run, no model was called.\nTechniques:\nNONE\n"


class DryRunClient:
    """Returns a fixed answer without loading a model. For checking the plumbing only."""
    name = "dry-run"

    def generate(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                 temperature: float = 0.0, seed: int | None = None) -> LLMResponse:
        return LLMResponse(text=DRY_RUN_TEXT, model="dry-run")


def sha256(path: Path) -> str:
    """The SHA-256 checksum of a file."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_split(path: Path) -> dict[str, str]:
    """Read the split file: capture ID -> 'dev' or 'test'."""
    import csv
    with open(path, encoding="utf-8", newline="") as f:
        return {r["capture_id"]: r["split"] for r in csv.DictReader(f)}


def cleaned_chunks(cfg: Config):
    """capture_id -> the capture's cleaned events as LogChunks (one per whole event, expanded field policy).

    Two conditions read events this way instead of through the index: the no-retrieval condition samples from
    them, and the keyword search of the combined condition scores them (report Appendix F, "The evidence units
    differ").
    """
    from attack_rag.ingest.chunk import chunk_cleaned_event, read_cleaned_events
    root = cfg.path("processed") / "otrf"

    def events_for_capture(capture_id: str):
        path = root / f"{capture_id}.jsonl"
        if not path.exists():
            sys.exit(f"cleaned events missing under {root}; run: python scripts/clean_otrf_data.py")
        return [chunk_cleaned_event(record) for record in read_cleaned_events(path)]

    return events_for_capture


def evidence_budget(cfg: Config) -> int:
    """The evidence budget, one value for every model condition (D12; 3,000 tokens in the report)."""
    shared, own = cfg.retrieval["context_token_budget"], cfg.unguided["event_sample_token_budget"]
    if shared is None and own is None:
        sys.exit("no evidence budget set; pass --override retrieval.context_token_budget=<model tokens> (D12)")
    if shared is not None and own is not None and shared != own:
        sys.exit("unguided.event_sample_token_budget differs from retrieval.context_token_budget; "
                 "the arms must share one budget (D12)")
    return shared if shared is not None else own


def open_index(cfg: Config, captures: set[str]):
    """Open a completed index checkpoint and build the query embedder its manifest names.

    Returns (embedder, store, facts for the run manifest). Checks follow scripts/query_saved_index.py:
    the checkpoint is complete, holds every capture the questions need, and the stored part count matches.
    """
    index_dir = cfg.vector_store["index_dir"]
    if not index_dir:
        sys.exit("vector_store.index_dir is not set; pass --override vector_store.index_dir=<index checkpoint>")
    index_dir = Path(index_dir)
    manifest = json.loads((index_dir / "manifest.json").read_text(encoding="utf-8"))
    checkpoint = json.loads((index_dir / "checkpoint.json").read_text(encoding="utf-8"))
    if checkpoint.get("status") != "complete":
        sys.exit(f"the index at {index_dir} is not complete")
    missing = captures - set(checkpoint["captures"])
    if missing:
        sys.exit(f"the index at {index_dir} lacks {len(missing)} of the {len(captures)} captures these questions need")
    from attack_rag.retrieval.embed import build_embedder
    from attack_rag.retrieval.store import ChromaStore
    store = ChromaStore(str(index_dir / "chroma"), cfg.vector_store["collection"])
    if store.collection.count() != checkpoint["committed_parts"]:
        sys.exit("the stored part count differs from the index checkpoint")
    embedder = build_embedder({"model": manifest["model"], "revision": manifest["revision"],
                               "device": cfg.embedding["device"],
                               "local_files_only": cfg.embedding["local_files_only"]})
    facts = {"index_checkpoint_id": index_dir.name, "embedding_model": manifest["model"],
             "embedding_revision": manifest["revision"], "embedding_device": cfg.embedding["device"],
             "index_built_off_platform": manifest.get("runtime", {}).get("runtime_platform") != "kaggle",
             "committed_parts": checkpoint["committed_parts"]}
    return embedder, store, facts


def check_query_lengths(embedder, questions) -> None:
    """The embedder refuses a query longer than its token limit. Find that out before any model call."""
    tokenizer = getattr(getattr(embedder, "model", None), "tokenizer", None)
    if tokenizer is None:
        return
    over = sum(len(tokenizer(q["text"], add_special_tokens=True, truncation=False)["input_ids"]) > embedder.max_tokens
               for q in questions)
    if over:
        sys.exit(f"{over} of {len(questions)} questions exceed the embedding model's {embedder.max_tokens}-token "
                 "limit, so dense retrieval cannot embed them as written. See docs/RAG_ARM.md, 'Long questions'.")


def build_system(name: str, cfg: Config, prompt_text: str, dry_run: bool, cache: bool, questions):
    """Build one model condition. Returns (system, facts for the run manifest).

    `name` is `unguided` for the no-retrieval condition or `rag` for a retrieval condition; for `rag`, the
    setting retrieval.method selects vector search or combined retrieval.
    """
    if name == "keyword":
        sys.exit("the keyword baseline runs from scripts/run_keyword_baseline.py (method fixed in D18)")
    # The evidence budget shared by the model conditions (D12).
    budget = evidence_budget(cfg)
    facts = {"evidence_token_budget": budget}
    if name == "rag":  # open the index before loading the model, so a bad path fails fast
        from attack_rag.pipeline.rag import METHODS
        method = cfg.retrieval["method"]
        if method not in METHODS:
            sys.exit(f"retrieval.method {method!r} is not wired; supported methods: {', '.join(METHODS)} (docs/RAG_ARM.md)")
        embedder, store, index_facts = open_index(cfg, {q["capture_id"] for q in questions})
        check_query_lengths(embedder, questions)
        facts.update(index_facts, retrieval_method=method, top_k=cfg.retrieval["top_k"])
    # The model client: a stand-in for a dry run, otherwise the model named in the configuration.
    if dry_run:
        llm = DryRunClient()
    else:
        from attack_rag.llm.registry import get_client
        llm = get_client(cfg.llm, cache_dir=cfg.path("runs") / "llm_cache" if cache else None)
        facts.update(getattr(llm, "execution_facts", {}))
    facts["budget_counted_with"] = "model tokenizer" if hasattr(llm, "count_tokens") else "characters / 4"
    common = {"seed": cfg.seed, "max_tokens": cfg.llm["max_tokens"], "temperature": cfg.llm["temperature"]}
    if name == "unguided":
        from attack_rag.pipeline.unguided import UnguidedPipeline
        return UnguidedPipeline(llm, prompt_text, cleaned_chunks(cfg), token_budget=budget,
                                sample_seed=cfg.unguided["sample_seed"], **common), facts
    from attack_rag.pipeline.rag import RagPipeline
    # The combined condition also needs the capture's whole cleaned events, for its keyword search. The other
    # retrieval methods read the index only.
    events_loader = cleaned_chunks(cfg) if cfg.retrieval["method"] == "hybrid_field_dedup" else None
    return RagPipeline(embedder, store, llm, prompt_text, top_k=cfg.retrieval["top_k"], token_budget=budget,
                       method=cfg.retrieval["method"], events_for_capture=events_loader, **common), facts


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

    # Step 1. Settings, seed, prompt, and the queries of this split.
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

    # Step 2. Resume an existing run only if nothing that defines it has changed; otherwise start a new run
    # with its manifest.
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
    # Step 3. Record this session in the manifest. A run can span several Kaggle sessions.
    session = {"started_at": datetime.now(timezone.utc).isoformat(), "git_dirty": _git_dirty(), "status": "running"}
    manifest["sessions"].append(session)
    manifest["status"] = "running"
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))

    print(f"{args.system} on {args.split}: {len(questions)} questions, run directory {run_dir}")
    # Step 4. Build the system and answer the queries. Whatever happens, the manifest is closed with the
    # outcome.
    system, facts = build_system(args.system, cfg, prompt_text, args.dry_run, args.cache, questions)
    manifest["system_facts"] = facts
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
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
        totals = usage_totals(read_outputs(run_dir / OUTPUTS), cfg.llm["max_tokens"])  # whole run, all sessions
        manifest = finish_manifest(run_dir, status, tokens_in=totals["tokens_in"], tokens_out=totals["tokens_out"])
        manifest["generation"] = totals
        manifest["sessions"][-1].update({"ended_at": datetime.now(timezone.utc).isoformat(), "status": status,
                                         "seconds": round(time.time() - t0, 1), **counts})
        (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    print(f"\n{status}: {counts['answered']} answered this session, {counts['remaining']} remaining. "
          f"Score with: python scripts/score_run.py --run-dir {run_dir}")


if __name__ == "__main__":
    main()
