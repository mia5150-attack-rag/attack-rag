"""The vector store: where the embedded log chunks are kept and searched (proposal Section 3, Chroma).

Each log chunk is stored with its text, its embedding vector and a small set of allowed metadata. A search
returns the chunks whose vectors are closest to the query's vector, by cosine similarity.

Leakage guard. Only the metadata keys allowed in schemas.py can be stored, and searches can be filtered by
capture only, never by technique (D4).
"""
from __future__ import annotations

from typing import Protocol, Sequence
import math

from ..schemas import LogChunk, RetrievedChunk, validate_chunks


class VectorStore(Protocol):
    """What any vector store must offer: add chunks with their vectors, and query by vector."""
    def add(self, chunks: Sequence[LogChunk], embeddings: Sequence[Sequence[float]]) -> None: ...

    def query(
        self,
        embedding: Sequence[float],
        top_k: int,
        capture_ids: Sequence[str] | None = None,
    ) -> list[RetrievedChunk]:
        """Return the top_k chunks closest to the vector. Filtering is allowed on the permitted metadata keys
        only, never on technique.
        """
        ...


class ChromaStore:
    """The vector store used in the study, built on the Chroma library and saved on disk.

    add() checks every chunk against the leakage rule before writing anything. Chunking already checks; this
    second check guards the index itself.
    """

    def __init__(self, path: str, collection: str):
        """Open (or create) the collection at `path`. Similarity is cosine; an existing collection with another
        measure is refused.
        """
        import chromadb
        from chromadb.config import Settings
        self.client = chromadb.PersistentClient(path=path, settings=Settings(anonymized_telemetry=False))
        self.collection = self.client.get_or_create_collection(
            collection, embedding_function=None, metadata={"hnsw:space": "cosine"})
        if (self.collection.metadata or {}).get("hnsw:space") != "cosine":
            raise ValueError("Existing collection must use cosine distance")

    def add(self, chunks: Sequence[LogChunk], embeddings: Sequence[Sequence[float]]) -> None:
        """Store chunks with their embedding vectors, after checking them."""
        # Leakage guard first: refuse any chunk whose metadata holds a key outside the allowed list.
        validate_chunks(chunks)
        # Basic consistency: one vector per chunk, no repeated IDs, all vectors of the same length.
        if len(chunks) != len(embeddings):
            raise ValueError("Each chunk requires exactly one embedding")
        if not chunks:
            return
        if len({chunk.chunk_id for chunk in chunks}) != len(chunks):
            raise ValueError("Duplicate chunk IDs in input")
        dimensions = {len(vector) for vector in embeddings}
        if len(dimensions) != 1 or 0 in dimensions:
            raise ValueError("Embeddings must have a consistent nonzero dimension")
        # Per chunk: the stored capture must match, the text must not be empty, and the vector must be
        # usable.
        for chunk, vector in zip(chunks, embeddings):
            if chunk.metadata.get("capture_id") != chunk.capture_id:
                raise ValueError("Index metadata must match the chunk capture_id")
            if not chunk.text.strip():
                raise ValueError("Cannot index empty chunk text")
            if not all(math.isfinite(value) for value in vector) or not any(vector):
                raise ValueError("Embedding must be finite and nonzero")
        # Chunk IDs are stable, so writing the same chunk again replaces it instead of duplicating it. Use a
        # new collection when the model, the policy or the source data changes, so that no outdated chunks
        # remain.
        self.collection.upsert(ids=[chunk.chunk_id for chunk in chunks],
                               embeddings=[list(vector) for vector in embeddings],
                               documents=[chunk.text for chunk in chunks],
                               metadatas=[dict(chunk.metadata) for chunk in chunks])

    def query(self, embedding: Sequence[float], top_k: int,
              capture_ids: Sequence[str] | None = None) -> list[RetrievedChunk]:
        """Return up to top_k chunks closest to the vector, best first, each with its similarity (1 minus the
        cosine distance).
        """
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        if not embedding or not all(math.isfinite(value) for value in embedding) or not any(embedding):
            raise ValueError("Query embedding must be finite and nonzero")
        # An empty capture list means nothing may be searched.
        if capture_ids is not None and not capture_ids:
            return []
        count = self.collection.count()
        if not count:
            return []
        # Restrict the search to the given captures.
        where = {"capture_id": {"$in": list(capture_ids)}} if capture_ids is not None else None
        result = self.collection.query(query_embeddings=[list(embedding)],
                                       n_results=min(top_k, count), where=where,
                                       include=["documents", "metadatas", "distances"])
        return [RetrievedChunk(LogChunk(chunk_id, metadata["capture_id"], text, metadata),
                               1.0 - distance)
                for chunk_id, text, metadata, distance in zip(
                    result["ids"][0], result["documents"][0],
                    result["metadatas"][0], result["distances"][0])]
