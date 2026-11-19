"""What these tests check: dense retrieval and the vector store (retrieval/retrieve.py, retrieval/store.py,
retrieval/embed.py): the length check before embedding, search within a capture only, and cosine scores.
They run without the project's capture data, a model or a GPU.
"""
import pytest

from attack_rag.retrieval.embed import SentenceTransformerEmbedder, build_embedder
from attack_rag.retrieval.retrieve import retrieve
from attack_rag.retrieval.store import ChromaStore
from attack_rag.schemas import LogChunk


def test_length_guard_runs_before_encode():
    class Model:
        def tokenizer(self, text, **kwargs):
            assert kwargs == {"add_special_tokens": True, "truncation": False}
            return {"input_ids": list(range(len(text) + 2))}
        def encode(self, *args, **kwargs):
            raise AssertionError("Oversized batch must not reach encode")
    embedder = SentenceTransformerEmbedder.__new__(SentenceTransformerEmbedder)
    embedder.model = Model()
    embedder.max_tokens = 8
    with pytest.raises(ValueError, match="exceeds"):
        embedder.embed(["fits", "too long for model"])
    with pytest.raises(ValueError, match="nonempty"):
        embedder.embed([" "])
    assert embedder.embed([]) == []
    with pytest.raises(ValueError, match="explicit"):
        build_embedder({"model": None})


def test_persistence_replay_capture_filter_and_cosine_scores(tmp_path):
    pytest.importorskip("chromadb")
    store = ChromaStore(str(tmp_path), "test_chunks")
    chunks = [LogChunk("a:1", "a", "first evidence", {"capture_id": "a"}),
              LogChunk("b:1", "b", "second evidence", {"capture_id": "b"})]
    store.add(chunks, [[1., 0.], [0., 1.]])
    store.add(chunks, [[1., 0.], [0., 1.]])
    reopened = ChromaStore(str(tmp_path), "test_chunks")
    assert reopened.collection.count() == 2
    results = reopened.query([1., 0.], 5, ["b"])
    assert len(results) == 1 and results[0].chunk == chunks[1]
    assert results[0].score == pytest.approx(0.)
    assert reopened.query([1., 0.], 1, ["a"])[0].score == pytest.approx(1.)
    assert reopened.query([1., 0.], 5, []) == []
    assert reopened.query([1., 0.], 5, ["missing"]) == []
    with pytest.raises(ValueError, match="metadata keys"):
        store.add([LogChunk("bad", "a", "x", {"capture_id": "a", "technique": "T1003"})], [[1., 0.]])
    with pytest.raises(ValueError, match="one embedding"):
        store.add(chunks, [[1., 0.]])
    with pytest.raises(ValueError, match="finite"):
        store.add(chunks, [[float("nan"), 0.], [0., 1.]])
    assert store.collection.count() == 2


def test_retrieve_embeds_question_and_passes_capture_scope():
    class Embedder:
        def embed(self, texts):
            assert texts == ["question"]
            return [[1., 2.]]
    class Store:
        def query(self, vector, top_k, capture_ids):
            assert vector == [1., 2.] and top_k == 3 and capture_ids == ["a"]
            return []
    assert retrieve("question", Embedder(), Store(), 3, ["a"]) == []
