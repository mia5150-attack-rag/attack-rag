"""Role in the study: the two-day trial. It builds a small vector index for the trial capture and retrieves log
chunks, without calling the model.

Build a local trial vector index and retrieve evidence, without calling Qwen.
"""
import argparse
import hashlib
import json
from pathlib import Path

from attack_rag.retrieval.embed import build_embedder
from attack_rag.retrieval.retrieve import retrieve
from attack_rag.retrieval.store import ChromaStore
from attack_rag.schemas import LogChunk


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query-id", default="P1")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    root = Path("data/processed/trial")
    payload = (root / "embedding_chunks.jsonl").read_bytes()
    chunks = [LogChunk(**json.loads(line)) for line in payload.decode().splitlines()]
    queries = json.loads(Path("notebooks/trial/queries.json").read_text())["queries"]
    query = next((item["query"] for item in queries if item["id"] == args.query_id), None)
    if query is None:
        raise ValueError(f"Unknown trial query ID: {args.query_id}")
    embedder = build_embedder({"provider": "sentence-transformers",
        "model": "sentence-transformers/all-MiniLM-L6-v2", "local_files_only": True})
    # Isolate indexes by source text and model identity, not by labels.
    identity = payload + json.dumps({"model": embedder.model_name, "revision": embedder.revision,
        "max_tokens": embedder.max_tokens, "normalized": True, "metric": "cosine"},
        sort_keys=True).encode()
    collection = "trial_" + hashlib.sha256(identity).hexdigest()[:16]
    vectors = embedder.embed([chunk.text for chunk in chunks])
    store = ChromaStore(str(root / "chroma"), collection)
    store.add(chunks, vectors)
    count = store.collection.count()
    # Reopen the persistent store before searching.
    reopened = ChromaStore(str(root / "chroma"), collection)
    results = retrieve(query, embedder, reopened, args.top_k, ["SDWIN-201018195009"])
    report = {"query_id": args.query_id, "query": query, "top_k": args.top_k,
        "model": embedder.model_name, "model_revision": embedder.revision,
        "dimensions": len(vectors[0]), "indexed_chunks": count, "collection": collection,
        "score": "cosine similarity (1 - Chroma distance); not a threat probability",
        "results": [{"chunk_id": item.chunk.chunk_id, "score": item.score,
                     "text": item.chunk.text, "metadata": dict(item.chunk.metadata)}
                    for item in results]}
    output = root / f"retrieval_{args.query_id}.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Indexed {count} chunks; {len(vectors[0])}-dimensional vectors; reopened persistent store.")
    print(f"Query {args.query_id}: {query}")
    for item in results:
        print(f"\n{item.chunk.chunk_id} | similarity {item.score:.4f}\n{item.chunk.text}")
    print(f"\nSaved: {output}")


if __name__ == "__main__":
    main()
