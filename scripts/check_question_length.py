"""Role in the study: confirms that every frozen query fits the embedding model before a RAG run, since dense
retrieval embeds the whole query and the model refuses text over its limit (report Section 3.2; docs/RAG_ARM.md
section 4, "Long questions").

Count the length of the frozen questions in tokens of the embedding model.

Uses the tokenizer of the pinned embedding model snapshot, the one the index was built with
(docs/KAGGLE_D36_RESTORE.md). Only the tokenizer file is downloaded (under 1 MB), not the model, so the check
runs on any machine. It reads the question files and the split. It reads no labels and prints pooled counts
only: per query set and split, the number of questions, how many exceed the limit, and the longest.

scripts/run_eval.py makes the same count with the loaded embedder before the first model call of a RAG run.
This script gives the answer earlier and without the model.

Usage, from the repository root (needs the tokenizers package: pip install tokenizers, or the rag extra):
  python scripts/check_question_length.py
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUERIES = ROOT / "data" / "eval" / "queries"
SPLIT = ROOT / "data" / "eval" / "splits" / "split_v1.csv"
SETS = ("v0002", "check_v1")
# The embedding model in use and the snapshot the index was built with (D0b; docs/KAGGLE_D36_RESTORE.md).
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
# The model's limit in tokens, special tokens included (its max_seq_length).
LIMIT = 256


def lengths_by_split(tokenizer, question_file: Path, split_of: dict[str, str]) -> dict[str, list[int]]:
    """The token length of every question of one query set, grouped by the split of its capture."""
    lengths: dict[str, list[int]] = defaultdict(list)
    with open(question_file, encoding="utf-8") as f:
        for line in f:
            q = json.loads(line)
            lengths[split_of[q["capture_id"]]].append(len(tokenizer.encode(q["text"]).ids))
    return lengths


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--revision", default=REVISION)
    ap.add_argument("--limit", type=int, default=LIMIT, help="the embedding model's limit in tokens")
    a = ap.parse_args()

    # Step 1. Load the tokenizer of the pinned snapshot. The file as shipped cuts text at 128 tokens and pads it;
    # both are switched off so that the full length of each question is counted.
    try:
        from tokenizers import Tokenizer
    except ImportError:
        sys.exit("the tokenizers package is not installed; run: pip install tokenizers")
    tokenizer = Tokenizer.from_pretrained(a.model, revision=a.revision)
    tokenizer.no_truncation()
    tokenizer.no_padding()

    # Step 2. Count every question of both query sets and print the pooled result per set and split.
    with open(SPLIT, encoding="utf-8", newline="") as f:
        split_of = {r["capture_id"]: r["split"] for r in csv.DictReader(f)}
    print(f"{a.model} @ {a.revision[:7]}, vocabulary {tokenizer.get_vocab_size()} entries, limit {a.limit}")
    print(f"{'set':<10}{'split':<6}{'questions':>10}{'over limit':>12}{'longest':>9}")
    over_total = 0
    for name in SETS:
        lengths = lengths_by_split(tokenizer, QUERIES / f"{name}_queries.jsonl", split_of)
        for split in ("test", "dev"):
            values = lengths.get(split, [])
            if not values:
                continue
            over = sum(n > a.limit for n in values)
            over_total += over
            print(f"{name:<10}{split:<6}{len(values):>10}{over:>12}{max(values):>9}")

    # Step 3. A question over the limit stops a RAG run, so the script ends with an error in that case.
    if over_total:
        sys.exit(f"{over_total} questions exceed the limit; see docs/RAG_ARM.md, 'Long questions'")


if __name__ == "__main__":
    main()
