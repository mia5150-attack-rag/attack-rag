"""Role in the study: a check that log chunks fit the embedding model's length limit before they are embedded
(chunking, D9). Tooling from the trial; it produces no reported number.

Measure actual embedding input lengths without truncation or creating vectors.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from sentence_transformers import SentenceTransformer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", type=Path,
                        default=Path("data/processed/trial/event_chunks.jsonl"))
    parser.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
    parser.add_argument("--report", type=Path,
                        default=Path("data/processed/trial/embedding_token_audit.json"))
    args = parser.parse_args()
    chunks = [json.loads(line) for line in args.chunks.read_text(encoding="utf-8").splitlines()]
    if not chunks:
        raise ValueError("No chunks to audit")
    model = SentenceTransformer(args.model, device="cpu")
    limit = model.max_seq_length
    # Include special tokens; disabling truncation is essential to this audit.
    lengths = [len(model.tokenizer(chunk["text"], add_special_tokens=True,
                                   truncation=False)["input_ids"]) for chunk in chunks]
    ordered = sorted(lengths)
    middle = len(ordered) // 2
    median = (ordered[middle - 1] + ordered[middle]) / 2 if len(ordered) % 2 == 0 else ordered[middle]
    report = {
        "model": args.model, "model_revision": getattr(model.tokenizer, "init_kwargs", {}).get("_commit_hash"),
        "max_seq_length": limit, "special_tokens_included": True,
        "chunk_count": len(chunks), "minimum_tokens": min(lengths),
        "median_tokens": median, "maximum_tokens": max(lengths),
        "oversized_count": sum(length > limit for length in lengths),
        "chunks": [{"chunk_id": chunk["chunk_id"], "tokens": length,
                    "over_limit": length > limit} for chunk, length in zip(chunks, lengths)],
        "status": "needs_overflow_policy" if max(lengths) > limit else "all_fit",
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "chunks"}, indent=2))
    print(f"Full per-chunk report: {args.report}")
    print("Longest chunks:")
    for entry in sorted(report["chunks"], key=lambda row: row["tokens"], reverse=True)[:10]:
        print(json.dumps(entry))
    # An audit finding is recorded, not silently converted into truncated embeddings.
    if report["oversized_count"]:
        print("STOP: choose and document overflow handling before embedding/indexing.")


if __name__ == "__main__":
    main()
