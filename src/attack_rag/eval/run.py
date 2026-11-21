"""Evaluation runner, stage 1: put the frozen queries to one system and save its answers (D37).

The evaluation runs in two stages (handoff item 23, shape chosen by Michel 2026-11-19):

1. Generation (this module): put each frozen query to one system and append the answer to
   run_dir/outputs.jsonl. Reads queries and the split only. It never reads labels, so it can run on
   Kaggle and be operated by anyone on the team (D6).
2. Scoring (eval/score.py): a separate CPU step that resolves the answers (D8) and aggregates them
   against the gold file (D2, D3, D23, D24). The label-shuffle control rescores the same outputs file.

Standard library only.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Callable, Iterable, Mapping, Protocol, Sequence

from ..schemas import TriageResult

# The answers file of a run, and the two splits a run can use (D5).
OUTPUTS = "outputs.jsonl"
SPLITS = ("dev", "test")


class System(Protocol):
    """What the runner needs from a system: one answer() call. The no-retrieval and RAG pipelines both offer
    it.
    """
    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult: ...


def read_jsonl(path: Path) -> list[dict]:
    """Read a file that holds one JSON record per line."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_questions(path: Path, set_name: str) -> list[dict]:
    """Read one frozen question file (data/eval/queries/<set>_queries.jsonl) and tag each row with its set."""
    rows = read_jsonl(path)
    for r in rows:
        for key in ("query_id", "capture_id", "text"):
            if not r.get(key):
                raise ValueError(f"{path}: a question is missing {key!r}")
        r["set"] = set_name
    return rows


def select_questions(questions: Iterable[Mapping], split_of: Mapping[str, str], split: str,
                     allow_test: bool = False) -> list[dict]:
    """Keep the questions whose capture is in `split`, in file order.

    Guard (D5): split 'test' is refused unless allow_test is True, so the test set is used once per frozen
    configuration. A 'train' split is never served to a system under evaluation.
    """
    if split not in SPLITS:
        raise ValueError(f"split must be one of {SPLITS}, got {split!r}")
    if split == "test" and not allow_test:
        raise PermissionError("test split refused without allow_test (D5: test once per frozen configuration)")
    out = []
    for q in questions:
        cid = q["capture_id"]
        # A query whose capture is missing from the split file points to mismatched input files.
        if cid not in split_of:
            raise KeyError("a question refers to a capture that is not in the split file")
        if split_of[cid] == split:
            out.append(dict(q))
    return out


def output_key(row: Mapping) -> tuple[str, str]:
    """What identifies one answer in a run: the query set and the query ID."""
    return (row.get("set", ""), row["query_id"])


def read_outputs(path: Path, repair: bool = False) -> list[dict]:
    """Read outputs.jsonl. A session that died mid-write leaves a partial last line.

    With repair=True that partial line is cut from the file, so the query is asked again. A bad line
    anywhere else is an error, since it cannot come from an interrupted append.
    """
    if not path.exists():
        return []
    # Walk the file line by line, keeping track of how many bytes are known to be good.
    raw = path.read_bytes()
    lines = raw.split(b"\n")
    rows: list[dict] = []
    good_bytes = 0
    for i, line in enumerate(lines):
        last = i == len(lines) - 1
        if not line.strip():
            good_bytes += len(line) + (0 if last else 1)
            continue
        try:
            row = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            # A bad line in the middle is an error. A bad last line is a write that was cut off: remove it.
            if not last:
                raise ValueError(f"{path}: line {i + 1} is not valid JSON") from error
            if repair:
                with open(path, "r+b") as f:
                    f.truncate(good_bytes)
            break
        if last:  # complete JSON but no newline: finish the line so the next append starts cleanly
            if repair:
                with open(path, "ab") as f:
                    f.write(b"\n")
        rows.append(row)
        good_bytes += len(line) + 1
    return rows


def result_row(question: Mapping, result: TriageResult, system_name: str, seconds: float) -> dict:
    """One line of outputs.jsonl. Holds what the scorer and the hand review need, and no labels."""
    return {
        "set": question.get("set", ""),
        "query_id": question["query_id"],
        "capture_id": question["capture_id"],
        "system": result.system or system_name,
        "answer_items": [[item.technique_id, item.name] for item in result.answer_items],
        "summary": result.summary,
        "raw_model_output": result.raw_model_output,
        "evidence_chunk_ids": list(result.evidence_chunk_ids),
        "seconds": round(seconds, 3),
        "usage": dict(result.usage),
    }


def usage_totals(rows: Iterable[Mapping], output_cap: int | None = None) -> dict:
    """Compute accounting over a run's output rows: answers, seconds in the system, and tokens.

    Token totals are None when no row reports usage. Seconds include retrieval or sampling, not model load.
    A response served from the cache reports the tokens of the original call and takes almost no time.

    output_cap is the answer-length cap of the run (llm.max_tokens, D40). When it is given, the result also
    holds the cap, the length of the longest answer and the number of answers that reached the cap. An answer
    that reached the cap was cut off by it, or ended exactly there. These are pooled counts, with no query IDs.
    """
    rows = list(rows)
    with_usage = [r["usage"] for r in rows if r.get("usage")]
    totals = {"answers": len(rows), "answers_with_usage": len(with_usage),
              "seconds": round(sum(r.get("seconds", 0.0) for r in rows), 1),
              "tokens_in": sum(u.get("prompt_tokens", 0) for u in with_usage) if with_usage else None,
              "tokens_out": sum(u.get("completion_tokens", 0) for u in with_usage) if with_usage else None}
    if output_cap is not None:
        lengths = [u.get("completion_tokens", 0) for u in with_usage]
        totals.update({"output_cap": output_cap, "tokens_out_longest": max(lengths) if lengths else None,
                       "answers_at_output_cap": sum(n >= output_cap for n in lengths) if lengths else None})
    return totals


def run_generation(system: System, questions: Sequence[Mapping], run_dir: Path, *, system_name: str,
                   resume: bool = True, limit: int | None = None,
                   progress: Callable[[int, int], None] | None = None) -> dict:
    """Ask `system` every question not yet answered in run_dir/outputs.jsonl.

    Resumable: one JSON line per finished question, flushed and synced after each, and on restart the
    (set, query_id) pairs already present are skipped. Kaggle sessions end without warning; run_dir should
    sit on storage that is copied out or persisted (config paths.storage_root).

    A question is passed as its text plus its own capture as the retrieval scope. Nothing else from the
    question row reaches the system.

    An exception from the system is not caught: the run stops, the lines written so far stay, and the next
    call resumes. Recording a failed call as an empty answer would score it as a wrong answer.

    limit: answer at most this many new questions in this call (smoke tests, session budgeting).
    Returns counts: total, already_done, answered, remaining.
    """
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / OUTPUTS
    # Guard: query IDs must be unique, and the answers already in the folder must belong to these queries.
    keys = [output_key(q) for q in questions]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate (set, query_id) in the questions")
    if path.exists() and not resume:
        raise FileExistsError(f"{path} exists and resume is False; use a new run directory")
    existing = read_outputs(path, repair=True)
    done = {output_key(r) for r in existing}
    stray = done - set(keys)
    if stray:
        raise ValueError(f"{path} holds {len(stray)} answers to questions outside this run; "
                         "wrong run directory, split or question set")
    # The queries still to answer, in file order.
    todo = [q for q in questions if output_key(q) not in done]
    if limit is not None:
        todo = todo[:limit]
    answered = 0
    with open(path, "a", encoding="utf-8") as f:
        for q in todo:
            # Ask, time the call, and write the answer to disk at once, so it survives the loss of the
            # session.
            t0 = time.perf_counter()
            result = system.answer(q["text"], (q["capture_id"],))
            row = result_row(q, result, system_name, time.perf_counter() - t0)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
            answered += 1
            if progress is not None:
                progress(len(done) + answered, len(keys))
    return {"total": len(keys), "already_done": len(done), "answered": answered,
            "remaining": len(keys) - len(done) - answered}


def outputs_from_keyword_predictions(predictions: Iterable[Mapping], variant: str, k: int) -> list[dict]:
    """Rows in the outputs.jsonl layout from the keyword baseline's predictions.jsonl (D18), for one variant.

    The baseline emits IDs only, so each answer item has no name. Lets eval/score.py and the controls
    rescore a baseline run without running the baseline again.
    """
    rows = [{"set": p["set"], "query_id": p["query_id"], "capture_id": p["capture_id"], "system": "keyword",
             "answer_items": [[tid, None] for tid in p["predicted"]], "summary": "", "raw_model_output": "",
             "evidence_chunk_ids": [], "seconds": 0.0}
            for p in predictions if p["variant"] == variant and p["k"] == k]
    if not rows:
        raise ValueError(f"no predictions for variant {variant!r} with k={k}")
    return rows
