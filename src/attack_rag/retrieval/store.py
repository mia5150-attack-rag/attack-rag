"""Workstream B: Retrieval and generation."""
from __future__ import annotations

from typing import Protocol, Sequence
import math

from ..schemas import LogChunk, RetrievedChunk, validate_chunks


class VectorStore(Protocol):
    def add(self, chunks: Sequence[LogChunk], embeddings: Sequence[Sequence[float]]) -> None: ...

    def query(
        self,
        embedding: Sequence[float],
        top_k: int,
        capture_ids: Sequence[str] | None = None,
    ) -> list[RetrievedChunk]:
        """Filtering is allowed on ALLOWED_INDEX_METADATA keys only, never on technique."""
        ...


class ChromaStore:
    """add() must call attack_rag.schemas.validate_chunks(chunks) before writing anything.
    Chunking already validates, and this second check guards the index itself (leakage rule)."""

    def __init__(self, path: str, collection: str):
        import chromadb
        from chromadb.config import Settings
        self.client = chromadb.PersistentClient(path=path, settings=Settings(anonymized_telemetry=False))
        self.collection = self.client.get_or_create_collection(
            collection, embedding_function=None, metadata={"hnsw:space": "cosine"})
        if (self.collection.metadata or {}).get("hnsw:space") != "cosine":
            raise ValueError("Existing collection must use cosine distance")

    def add(self, chunks: Sequence[LogChunk], embeddings: Sequence[Sequence[float]]) -> None:
        validate_chunks(chunks)
        if len(chunks) != len(embeddings):
            raise ValueError("Each chunk requires exactly one embedding")
        if not chunks:
            return
        if len({chunk.chunk_id for chunk in chunks}) != len(chunks):
            raise ValueError("Duplicate chunk IDs in input")
        dimensions = {len(vector) for vector in embeddings}
        if len(dimensions) != 1 or 0 in dimensions:
            raise ValueError("Embeddings must have a consistent nonzero dimension")
        for chunk, vector in zip(chunks, embeddings):
            if chunk.metadata.get("capture_id") != chunk.capture_id:
                raise ValueError("Index metadata must match the chunk capture_id")
            if not chunk.text.strip():
                raise ValueError("Cannot index empty chunk text")
            if not all(math.isfinite(value) for value in vector) or not any(vector):
                raise ValueError("Embedding must be finite and nonzero")
        # Stable IDs permit replay without duplicate records. Use a new collection
        # when model/policy/source content changes, to avoid stale old chunk IDs.
        self.collection.upsert(ids=[chunk.chunk_id for chunk in chunks],
                               embeddings=[list(vector) for vector in embeddings],
                               documents=[chunk.text for chunk in chunks],
                               metadatas=[dict(chunk.metadata) for chunk in chunks])

    def query(self, embedding: Sequence[float], top_k: int,
              capture_ids: Sequence[str] | None = None) -> list[RetrievedChunk]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        if not embedding or not all(math.isfinite(value) for value in embedding) or not any(embedding):
            raise ValueError("Query embedding must be finite and nonzero")
        if capture_ids is not None and not capture_ids:
            return []
        count = self.collection.count()
        if not count:
            return []
        where = {"capture_id": {"$in": list(capture_ids)}} if capture_ids is not None else None
        result = self.collection.query(query_embeddings=[list(embedding)],
                                       n_results=min(top_k, count), where=where,
                                       include=["documents", "metadatas", "distances"])
        return [RetrievedChunk(LogChunk(chunk_id, metadata["capture_id"], text, metadata),
                               1.0 - distance)
                for chunk_id, text, metadata, distance in zip(
                    result["ids"][0], result["documents"][0],
                    result["metadatas"][0], result["distances"][0])]
