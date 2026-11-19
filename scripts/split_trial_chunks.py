"""Role in the study: the two-day trial. It splits the trial's log chunks to the embedding model's length
limit.

Split trial chunks to the actual MiniLM limit and record source spans.
"""
import json
from pathlib import Path

from sentence_transformers import SentenceTransformer

from attack_rag.ingest.token_split import split_chunk
from attack_rag.schemas import LogChunk


def main():
    root = Path("data/processed/trial")
    originals = [LogChunk(**json.loads(line)) for line in
                 (root / "event_chunks.jsonl").read_text(encoding="utf-8").splitlines()]
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
    def count(text):
        return len(model.tokenizer(text, add_special_tokens=True, truncation=False)["input_ids"])
    output, provenance = [], []
    split_events = 0
    for original in originals:
        parts = split_chunk(original, count, model.max_seq_length)
        split_events += len(parts) > 1
        assert "".join(part.chunk.text[len(part.prefix):] for part in parts) == original.text
        for part in parts:
            assert count(part.chunk.text) <= model.max_seq_length
            output.append({"chunk_id": part.chunk.chunk_id, "capture_id": part.chunk.capture_id,
                           "text": part.chunk.text, "metadata": dict(part.chunk.metadata)})
            provenance.append({"chunk_id": part.chunk.chunk_id, "source_chunk_id": original.chunk_id,
                               "source_text_start": part.start, "source_text_end": part.end,
                               "prefix": part.prefix, "tokens": count(part.chunk.text)})
    (root / "embedding_chunks.jsonl").write_text(
        "".join(json.dumps(chunk) + "\n" for chunk in output), encoding="utf-8")
    (root / "chunk_split_provenance.json").write_text(json.dumps({
        "policy": "trial-event-v2", "model": "sentence-transformers/all-MiniLM-L6-v2",
        "max_seq_length": model.max_seq_length, "source_events": len(originals),
        "split_events": split_events, "output_chunks": len(output),
        "exact_evidence_reconstruction": True, "parts": provenance,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"{len(originals)} events -> {len(output)} chunks; {split_events} events split")
    print("Exact formatted evidence reconstruction verified for every event.")
    print(f"Maximum final tokens: {max(part['tokens'] for part in provenance)}")
    print(f"Outputs: {root / 'embedding_chunks.jsonl'}, {root / 'chunk_split_provenance.json'}")


if __name__ == "__main__":
    main()
