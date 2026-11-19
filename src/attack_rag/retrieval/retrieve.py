"""Dense retrieval: find the log chunks most similar to a query (proposal Section 3).

"A query is embedded, used to retrieve the top-k matching log chunks from a Chroma vector store." This file
is that step. It is the retrieval method of the RAG condition (D38).
"""
from __future__ import annotations

from typing import Sequence

from ..schemas import RetrievedChunk
from .embed import Embedder
from .store import VectorStore


def retrieve(query: str, embedder: Embedder, store: VectorStore, top_k: int,
             capture_ids: Sequence[str] | None = None) -> list[RetrievedChunk]:
    """Return the top_k log chunks most similar to the query, best first.

    The query is turned into a vector by the embedding model, and the vector store returns the chunks whose
    vectors are closest. capture_ids limits the search to those captures; the RAG condition always passes
    the query's own capture.
    """
    if not query.strip():
        raise ValueError("Query must be nonempty")
    if top_k <= 0:
        raise ValueError("top_k must be positive")
    return store.query(embedder.embed([query])[0], top_k, capture_ids=capture_ids)
