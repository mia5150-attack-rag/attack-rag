"""Role in the study: the two-day trial. It writes the trial capture's log chunks to a file for inspection.

Export trial chunks for inspection; does not create embeddings or a vector index.
"""
import json
from pathlib import Path

from attack_rag.ingest.chunk import chunk_events
from attack_rag.ingest.parse import parse_capture


def main():
    source = Path("data/raw/trial/psh_lsass_memory_dump_comsvcs_2020-10-18T19500924.json")
    events = list(parse_capture(source, "SDWIN-201018195009"))
    chunks = list(chunk_events(events))
    destination = Path("data/processed/trial")
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / "event_chunks.jsonl"
    with output.open("w", encoding="utf-8") as stream:
        for chunk in chunks:
            stream.write(json.dumps({"chunk_id": chunk.chunk_id, "capture_id": chunk.capture_id,
                                     "text": chunk.text, "metadata": dict(chunk.metadata)}) + "\n")
    raw_size = sum(len(json.dumps(dict(event.raw), ensure_ascii=False)) for event in events)
    formatted_size = sum(len(chunk.text) for chunk in chunks)
    print(f"Events: {len(events)}; chunks: {len(chunks)}; output: {output}")
    print(f"Text characters: raw JSON {raw_size}, formatted {formatted_size} "
          f"({1 - formatted_size / raw_size:.1%} smaller; not a token measurement)")
    for row in (1, 17, 74, 75, 83, 107):
        print(f"\n--- Source line {row}: {chunks[row - 1].chunk_id} ---")
        print(chunks[row - 1].text)


if __name__ == "__main__":
    main()
