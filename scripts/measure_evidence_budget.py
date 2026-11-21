"""Role in the study: gives the team the numbers needed to set the token budget, the amount of log text both model
conditions are shown per query (proposal Section 4, Table 1 "Conditions"; D12; handoff item 25).

Measure what a token budget holds, on the development captures.

The budget (retrieval.context_token_budget) is counted in tokens of the generation model, Qwen2.5-7B-Instruct.
This script counts the cleaned events and the index parts in those tokens and reports, for several budgets:

- how many whole events the no-retrieval condition would be shown, using its own seeded shuffle and the shared
  packer (pipeline/unguided.py, prompt.pack_to_budget), and what share of a capture that is;
- how many index parts fit, when parts of typical size are packed. The RAG condition packs the parts its search
  ranks first, which this script cannot know without the index, so this is an estimate of the count only;
- how many events and parts are larger than the budget and so can never be shown, since the packer keeps whole
  pieces and never cuts text;
- whether the candidate depth (retrieval.top_k) is deep enough that the budget, and not the depth, limits what
  the RAG condition is shown (docs/RAG_ARM.md section 2);
- the size of the whole prompt: the budget plus the prompt text and the query.

Development captures only (D5). The script reads cleaned events, so it prints pooled numbers only: no capture
IDs and no event text (D6). It reads no labels. Only tokenizer files are downloaded, not the models.

Usage, from the repository root (needs the tokenizers package: pip install tokenizers, or the rag extra):
  python scripts/measure_evidence_budget.py
  python scripts/measure_evidence_budget.py --budgets 2000 3000 4000 --sample-events 2000
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from attack_rag.ingest.chunk import chunk_cleaned_event, read_cleaned_events
from attack_rag.ingest.token_split import split_chunk
from attack_rag.pipeline.prompt import format_context, pack_to_budget
from attack_rag.schemas import LogChunk, RetrievedChunk

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed" / "otrf"
SPLIT = ROOT / "data" / "eval" / "splits" / "split_v1.csv"
QUERIES = ROOT / "data" / "eval" / "queries" / "v0002_queries.jsonl"
PROMPT = ROOT / "prompts" / "v0001.md"
# The generation model, and the embedding model with the snapshot the index was built with (D0b).
GENERATION_MODEL = "Qwen/Qwen2.5-7B-Instruct"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
# How the index splits an event that is too long for the embedding model (scripts/index_cleaned_otrf.py): parts
# of at most 256 embedding-model tokens, with the repeated event context capped at 128.
PART_MAX_TOKENS, PART_CONTEXT_TOKENS = 256, 128
# The seed of the no-retrieval sample and the candidate depth, as in configs/default.yaml.
SAMPLE_SEED, TOP_K = 42, 50


def quantiles(values: Sequence[int]) -> str:
    """Median, 90th percentile and maximum of a list of counts, as text."""
    if not values:
        return "-"
    ordered = sorted(values)
    p90 = ordered[min(len(ordered) - 1, int(0.9 * len(ordered)))]
    return f"median {int(statistics.median(ordered))}, 90th percentile {p90}, max {ordered[-1]}"


def spread(values: Sequence[float], digits: int = 0) -> str:
    """Lowest, median and highest value across captures, as text."""
    if not values:
        return "-"
    return f"{min(values):.{digits}f} / {statistics.median(values):.{digits}f} / {max(values):.{digits}f}"


def over_share(sizes: Sequence[int], budget: int, by_tokens: bool = False) -> str:
    """The share of pieces larger than the budget, in percent: by number of pieces, or by the tokens they hold."""
    if not sizes:
        return "-"
    over = [n for n in sizes if n > budget]
    share = sum(over) / sum(sizes) if by_tokens else len(over) / len(sizes)
    return f"{100 * share:.2f}"


def rendered_tokens(chunks: Sequence[LogChunk], count: Callable[[str], int]) -> int:
    """The token count of the evidence as it enters the prompt (numbered blocks, pipeline/prompt.py)."""
    return count(format_context([RetrievedChunk(c, 0.0) for c in chunks])) if chunks else 0


def measure_capture(chunks: Sequence[LogChunk], budgets: Sequence[int], count_generation: Callable[[str], int],
                    count_embedding: Callable[[str], int], sample_events: int, seed: int = SAMPLE_SEED) -> dict:
    """The measurements for one capture, given its cleaned events as log chunks (one chunk per event).

    Returns the token counts of a seeded sample of events and of the index parts made from that sample, and,
    per budget, what the packer keeps: whole events in the no-retrieval condition's own order, and parts in a
    seeded random order.
    """
    # A seeded sample of events for the size statistics. Splitting long events into parts is the slow step.
    sample = list(chunks)
    random.Random(seed).shuffle(sample)
    sample = sample[:sample_events]
    parts = [p.chunk for c in sample
             for p in split_chunk(c, count_embedding, PART_MAX_TOKENS, context_token_budget=PART_CONTEXT_TOKENS)]
    result = {"events": len(chunks), "event_tokens": [count_generation(c.text) for c in sample],
              "part_tokens": [count_generation(p.text) for p in parts],
              "parts_per_event": len(parts) / len(sample) if sample else 0.0, "budgets": {}}
    # The no-retrieval condition shuffles all of the capture's events with its seed, then packs (D12).
    shuffled = list(chunks)
    random.Random(seed).shuffle(shuffled)
    # Parts in a seeded random order stand in for "parts of typical size".
    shuffled_parts = list(parts)
    random.Random(seed).shuffle(shuffled_parts)
    for budget in budgets:
        events_kept = pack_to_budget(shuffled, count_generation, budget)
        parts_kept = pack_to_budget(shuffled_parts, count_generation, budget)
        result["budgets"][budget] = {
            "events_kept": len(events_kept), "events_tokens": rendered_tokens(events_kept, count_generation),
            "parts_kept": len(parts_kept), "parts_tokens": rendered_tokens(parts_kept, count_generation),
            # The packer ran out of parts before the budget was full: the sample was too small to tell.
            "parts_exhausted": len(parts_kept) == len(shuffled_parts)}
    return result


def report(captures: Sequence[dict], budgets: Sequence[int], prompt_tokens: int, question_tokens: Sequence[int],
           top_k: int = TOP_K) -> str:
    """The pooled report as text. Per-capture values appear only as lowest / median / highest."""
    events = [n for c in captures for n in c["event_tokens"]]
    parts = [n for c in captures for n in c["part_tokens"]]
    lines = [
        (f"Captures: {len(captures)}. Events per capture, lowest / median / highest: "
         f"{spread([c['events'] for c in captures])}."),
        f"Tokens per event (generation model), {len(events)} events sampled: {quantiles(events)}.",
        f"Tokens per index part (generation model), {len(parts)} parts: {quantiles(parts)}.",
        f"Index parts per event, lowest / median / highest: {spread([c['parts_per_event'] for c in captures], 2)}.",
        f"Prompt text without evidence: {prompt_tokens} tokens. Query: {quantiles(question_tokens)}.",
        "",
        "Per budget. Values across captures are lowest / median / highest.",
        (f"{'budget':>7}  {'events shown (no-retrieval)':<29}{'share of capture, %':<27}"
         f"{'parts that fit (typical size)':<34}{'whole prompt, longest query'}"),
    ]
    longest_query = max(question_tokens) if question_tokens else 0
    for budget in budgets:
        cells = [c["budgets"][budget] for c in captures]
        share = [100 * b["events_kept"] / c["events"] for b, c in zip(cells, captures) if c["events"]]
        fit = spread([b["parts_kept"] for b in cells])
        if any(b["parts_exhausted"] for b in cells):
            fit += " (sample too small)"
        lines.append(f"{budget:>7}  {spread([b['events_kept'] for b in cells]):<29}{spread(share, 3):<27}{fit:<34}"
                     f"{budget + prompt_tokens + longest_query}")
    # Pieces larger than the budget. The packer never cuts text, so an event larger than the budget can never be
    # shown to the no-retrieval condition, and a part larger than the budget can never be shown to the RAG
    # condition. Counted on the sampled events and their parts, pooled over captures.
    lines += ["", ("Larger than the budget, so never shown (packing keeps whole pieces): share of the sampled events "
                   "and of their parts, and the share of all tokens that those pieces hold."),
              f"{'budget':>7}  {'events, %':<12}{'their tokens, %':<18}{'parts, %':<12}{'their tokens, %'}"]
    for budget in budgets:
        lines.append(f"{budget:>7}  {over_share(events, budget):<12}{over_share(events, budget, by_tokens=True):<18}"
                     f"{over_share(parts, budget):<12}{over_share(parts, budget, by_tokens=True)}")
    # Candidate depth: the search returns top_k parts. If fewer than top_k parts fill the budget, the budget is
    # what limits the evidence, as intended. If top_k typical parts do not fill it, the depth limits it.
    lines.append("")
    for budget in budgets:
        most = max(c["budgets"][budget]["parts_kept"] for c in captures)
        verdict = "the budget limits the evidence" if most < top_k else \
            f"the candidate depth of {top_k} may limit the evidence before the budget does"
        lines.append(f"Budget {budget}: at most {most} parts of typical size fit, against a depth of {top_k}: "
                     f"{verdict}.")
    return "\n".join(lines)


def load_tokenizers() -> tuple[Callable[[str], int], Callable[[str], int]]:
    """The two token counters: generation model (no special tokens, as LocalClient.count_tokens) and embedding
    model (special tokens included, no truncation, as the index build counts).
    """
    try:
        from tokenizers import Tokenizer
    except ImportError:
        sys.exit("the tokenizers package is not installed; run: pip install tokenizers")
    generation = Tokenizer.from_pretrained(GENERATION_MODEL)
    embedding = Tokenizer.from_pretrained(EMBEDDING_MODEL, revision=EMBEDDING_REVISION)
    for tokenizer in (generation, embedding):
        tokenizer.no_truncation()
        tokenizer.no_padding()
    return (lambda text: len(generation.encode(text, add_special_tokens=False).ids),
            lambda text: len(embedding.encode(text).ids))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--budgets", type=int, nargs="+", default=[1000, 2000, 3000, 4000, 6000])
    ap.add_argument("--sample-events", type=int, default=2000,
                    help="events per capture used for the size statistics and the parts")
    a = ap.parse_args()

    # Step 1. The tokenizers and the development captures (D5).
    count_generation, count_embedding = load_tokenizers()
    with open(SPLIT, encoding="utf-8", newline="") as f:
        dev = sorted(r["capture_id"] for r in csv.DictReader(f) if r["split"] == "dev")
    if not dev:
        sys.exit("no development captures in the split file")

    # Step 2. Measure each development capture.
    captures = []
    for number, capture_id in enumerate(dev, start=1):
        path = PROCESSED / f"{capture_id}.jsonl"
        if not path.exists():
            sys.exit(f"cleaned events missing under {PROCESSED}; run: python scripts/clean_otrf_data.py")
        chunks = [chunk_cleaned_event(record) for record in read_cleaned_events(path)]
        captures.append(measure_capture(chunks, a.budgets, count_generation, count_embedding, a.sample_events))
        print(f"capture {number} of {len(dev)} measured", file=sys.stderr)

    # Step 3. The fixed part of the prompt and the development queries, in generation-model tokens.
    prompt_tokens = count_generation(PROMPT.read_text(encoding="utf-8").format(query="", evidence=""))
    dev_set = set(dev)
    with open(QUERIES, encoding="utf-8") as f:
        questions = [q for q in map(json.loads, f) if q["capture_id"] in dev_set]
    question_tokens = [count_generation(q["text"]) for q in questions]

    # Step 4. Print the pooled report.
    print(f"Generation model {GENERATION_MODEL}; embedding model {EMBEDDING_MODEL} @ {EMBEDDING_REVISION[:7]}; "
          f"sample seed {SAMPLE_SEED}; up to {a.sample_events} events sampled per capture.")
    print(report(captures, a.budgets, prompt_tokens, question_tokens))


if __name__ == "__main__":
    main()
