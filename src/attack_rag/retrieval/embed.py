"""Workstream B: Retrieval and generation."""
from __future__ import annotations

from typing import Protocol, Sequence


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


def build_embedder(embedding_cfg: dict) -> Embedder:
    """Config-driven factory. Candidates in the proposal: all-MiniLM-L6-v2, Qwen3-Embedding-0.6B."""
    if embedding_cfg.get("provider", "sentence-transformers") != "sentence-transformers":
        raise ValueError("Unsupported embedding provider")
    model = embedding_cfg.get("model")
    if not model:
        raise ValueError("An explicit embedding model is required")
    return SentenceTransformerEmbedder(model, device=embedding_cfg.get("device", "cpu"),
                                      revision=embedding_cfg.get("revision"),
                                      local_files_only=embedding_cfg.get("local_files_only", False))


class SentenceTransformerEmbedder:
    """Pretrained inference with a guard against silent chunk/query truncation."""

    def __init__(self, model: str, device: str = "cpu", revision: str | None = None,
                 local_files_only: bool = False):
        from sentence_transformers import SentenceTransformer
        self.model_name = model
        self.model = SentenceTransformer(model, device=device, revision=revision,
                                         local_files_only=local_files_only)
        self.max_tokens = self.model.max_seq_length
        self.revision = getattr(self.model[0].auto_model.config, "_commit_hash", None)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        for index, text in enumerate(texts):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"Embedding input {index} must be nonempty text")
            length = len(self.model.tokenizer(text, add_special_tokens=True,
                                             truncation=False)["input_ids"])
            if length > self.max_tokens:
                raise ValueError(f"Embedding input {index}: {length} tokens exceeds "
                                 f"{self.max_tokens}; split/review before embedding")
        return self.model.encode(list(texts), batch_size=32, normalize_embeddings=True,
                                 show_progress_bar=False, convert_to_numpy=True).tolist()
