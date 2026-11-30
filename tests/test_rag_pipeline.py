"""What these tests check: the RAG condition (pipeline/rag.py) and the routine that fills the token budget,
which the RAG and no-retrieval conditions share (D12, D38). They run without the project's capture data, a
model or a GPU.

Tests for pipeline/rag.py and the budget packer shared by the RAG and no-retrieval arms (D12).
"""
import random

import pytest

from attack_rag.pipeline.prompt import format_context, pack_to_budget
from attack_rag.pipeline.rag import (
    TECHNIQUE_CLUES,
    RagPipeline,
    dedup_retrieved_chunks,
    extract_action_summary,
    normalized_chunk_body,
)
from attack_rag.pipeline.unguided import UnguidedPipeline
from attack_rag.schemas import LLMResponse, LogChunk, RetrievedChunk

PROMPT = "Question:\n{query}\n\nLog events:\n{evidence}\n"
ANSWER = "Summary: a dump of LSASS.\nTechniques:\nT1003.001 | OS Credential Dumping: LSASS Memory\n"


def chunk(i, capture="cap-a", words=10):
    return LogChunk(f"event:{capture}-{i}", capture, " ".join(f"w{i}" for _ in range(words)), {"capture_id": capture})


def words(text):
    return len(text.split())


class FakeLLM:
    name = "fake"

    def __init__(self):
        self.prompts = []

    def generate(self, prompt, *, system=None, max_tokens=1024, temperature=0.0, seed=None):
        self.prompts.append(prompt)
        return LLMResponse(text=ANSWER, model="fake", usage={"prompt_tokens": words(prompt), "completion_tokens": 9})


class FakeEmbedder:
    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


class FakeStore:
    def __init__(self, chunks):
        self.chunks, self.calls = chunks, []

    def query(self, embedding, top_k, capture_ids=None):
        self.calls.append((top_k, tuple(capture_ids)))
        hits = [c for c in self.chunks if c.capture_id in capture_ids][:top_k]
        return [RetrievedChunk(c, 1.0 - i / 100) for i, c in enumerate(hits)]


def reference_pack(chunks, count, budget):
    """The rule as first written in UnguidedPipeline: recount the whole context for every chunk."""
    selected = []
    for c in chunks:
        if c.text.strip() and count(format_context([RetrievedChunk(x, 0.0) for x in (*selected, c)])) <= budget:
            selected.append(c)
    return selected


# --- packer -----------------------------------------------------------------

def test_packer_matches_the_reference_rule_on_random_inputs():
    rng = random.Random(3)
    for trial in range(40):
        chunks = [chunk(i, words=rng.choice([1, 3, 8, 20, 60, 200])) for i in range(rng.randrange(1, 80))]
        budget = rng.choice([5, 40, 150, 600])
        for count in (words, lambda t: (len(t) + 3) // 4):
            got = pack_to_budget(chunks, count, budget)
            assert [c.chunk_id for c in got] == [c.chunk_id for c in reference_pack(chunks, count, budget)], trial
            assert not got or count(format_context([RetrievedChunk(c, 0.0) for c in got])) <= budget


def test_packer_skips_a_large_chunk_and_keeps_order_and_whole_text():
    chunks = [chunk(0, words=5), chunk(1, words=500), chunk(2, words=5), LogChunk("event:e", "cap-a", "  ", {})]
    got = pack_to_budget(chunks, words, 30)
    assert [c.chunk_id for c in got] == ["event:cap-a-0", "event:cap-a-2"]
    assert got[0].text == chunks[0].text
    with pytest.raises(ValueError):
        pack_to_budget(chunks, words, 0)


def test_packer_counts_each_chunk_once_and_stops_when_full():
    calls = []

    def counting(text):
        calls.append(text)
        return words(text)

    chunks = [chunk(i, words=9) for i in range(1000)]  # each block renders as 10 words
    got = pack_to_budget(chunks, counting, 50)
    assert len(got) == 5 and len(calls) < 20  # the walk stops at the budget instead of scanning 1,000 chunks


# --- RAG pipeline -----------------------------------------------------------

def make(store_chunks, **kw):
    llm, store = FakeLLM(), FakeStore(store_chunks)
    return RagPipeline(FakeEmbedder(), store, llm, PROMPT, top_k=kw.pop("top_k", 5), seed=42, **kw), llm, store


def test_answer_retrieves_in_scope_and_fills_the_result():
    chunks = [chunk(i) for i in range(8)] + [chunk(i, capture="cap-b") for i in range(8)]
    rag, llm, store = make(chunks)
    result = rag.answer("what happened?", ("cap-a",))
    assert store.calls == [(5, ("cap-a",))]
    assert result.system == "rag" and result.evidence_chunk_ids == tuple(f"event:cap-a-{i}" for i in range(5))
    assert result.answer_items[0].pair() == ("T1003.001", "OS Credential Dumping: LSASS Memory")
    assert result.summary == "a dump of LSASS." and result.usage["completion_tokens"] == 9
    prompt = llm.prompts[0]
    assert "what happened?" in prompt and "[1]\nw0 w0" in prompt
    assert "cap-a" not in prompt and "event:" not in prompt  # no capture or chunk ids in the prompt


def test_budget_packs_candidates_in_rank_order():
    rag, llm, _ = make([chunk(i, words=9) for i in range(8)], top_k=8, token_budget=30, count_tokens=words)
    result = rag.answer("q", ("cap-a",))
    assert result.evidence_chunk_ids == ("event:cap-a-0", "event:cap-a-1", "event:cap-a-2")
    assert words(format_context(rag.retrieve_context("q", ("cap-a",)))) <= 30


def test_both_arms_fill_the_same_budget_with_the_same_packer():
    chunks = [chunk(i, words=9) for i in range(30)]
    rag, _, _ = make(chunks, top_k=30, token_budget=50, count_tokens=words)
    unguided = UnguidedPipeline(FakeLLM(), PROMPT, lambda cid: chunks, token_budget=50, sample_seed=1, seed=42,
                                count_tokens=words)
    a, b = rag.answer("q", ("cap-a",)), unguided.answer("q", ("cap-a",))
    assert len(a.evidence_chunk_ids) == len(b.evidence_chunk_ids) == 5
    assert set(a.evidence_chunk_ids) != set(b.evidence_chunk_ids)  # same amount, chosen differently


def test_custom_retriever_replaces_the_dense_step():
    ranked = [RetrievedChunk(chunk(i), 0.5) for i in (7, 3)]
    rag = RagPipeline(None, None, FakeLLM(), PROMPT, top_k=5, seed=1, retriever=lambda q, caps: ranked,
                      method="hybrid")
    assert rag.answer("q", ("cap-a",)).evidence_chunk_ids == ("event:cap-a-7", "event:cap-a-3")


def test_dense_dedup_promotes_unique_events_ahead_of_duplicate_continuation_parts():
    # Two near-identical Sysmon:10 svchost.exe continuation parts (differing only in TimeCreated/PID/GUID),
    # followed by a second part of the same parent event, followed by a distinct Sysmon:1 attack chunk.
    c1 = LogChunk(
        "event:e1:part:002",
        "cap-a",
        "TimeCreated: 2020-10-18 07:50:01\nEventID: 10\nSourceImage: svchost.exe\nTargetProcessId: 100\nGrantedAccess: 0x1000",
        {"capture_id": "cap-a"},
    )
    c2_dup_body = LogChunk(
        "event:e2:part:002",
        "cap-a",
        "TimeCreated: 2020-10-18 07:50:02\nEventID: 10\nSourceImage: svchost.exe\nTargetProcessId: 200\nGrantedAccess: 0x1000",
        {"capture_id": "cap-a"},
    )
    c1_other_part = LogChunk(
        "event:e1:part:003",
        "cap-a",
        "TimeCreated: 2020-10-18 07:50:01\nEventID: 10\nCallTrace: ntdll.dll+9c584",
        {"capture_id": "cap-a"},
    )
    c3_distinct = LogChunk(
        "event:e3:part:001",
        "cap-a",
        "TimeCreated: 2020-10-18 07:50:03\nEventID: 1\nImage: InstallUtil.exe\nCommandLine: InstallUtil.exe /u GruntHTTP.dll",
        {"capture_id": "cap-a"},
    )
    assert normalized_chunk_body(c1.text) == normalized_chunk_body(c2_dup_body.text)
    assert normalized_chunk_body(c1.text) != normalized_chunk_body(c3_distinct.text)

    # Under a tight budget that fits only 2 chunks, plain dense packs (c1, c2_dup_body) and crowds out c3_distinct,
    # whereas dense_dedup promotes c3_distinct to position 2 and pushes (c2_dup_body, c1_other_part) to the tail.
    store_chunks = [c1, c2_dup_body, c1_other_part, c3_distinct]
    dense_rag, _, _ = make(store_chunks, top_k=4, token_budget=25, count_tokens=words, method="dense")
    dedup_rag, _, _ = make(store_chunks, top_k=4, token_budget=25, count_tokens=words, method="dense_dedup")

    assert dense_rag.answer("q", ("cap-a",)).evidence_chunk_ids == ("event:e1:part:002", "event:e2:part:002")
    assert dedup_rag.answer("q", ("cap-a",)).evidence_chunk_ids == ("event:e1:part:002", "event:e3:part:001")

    # With no budget limit (or a large budget), the tail is preserved so no retrieved candidate is lost.
    reordered = dedup_retrieved_chunks([RetrievedChunk(c, 1.0) for c in store_chunks])
    assert [h.chunk.chunk_id for h in reordered] == [
        "event:e1:part:002",
        "event:e3:part:001",
        "event:e2:part:002",
        "event:e1:part:003",
    ]


def test_hybrid_field_dedup_surfaces_rare_attack_events_and_pid_anchors_ahead_of_dense_noise():
    # 10 repetitive Sysmon:10 svchost.exe background chunks returned by dense search,
    # plus whole capture events containing a rare Sysmon:8 injection and a PID 1988 (0x7c4) process event.
    noise_chunks = [
        LogChunk(
            f"event:noise-{i}:part:002",
            "cap-a",
            f"TimeCreated: 2020-10-18 07:50:{i:02d}\nEventID: 10\nSourceImage: svchost.exe\nTargetImage: svchost.exe\nGrantedAccess: 0x1000",
            {"capture_id": "cap-a", "event_id": 10},
        )
        for i in range(10)
    ]
    whole_noise = [
        LogChunk(
            f"event:noise-{i}",
            "cap-a",
            f"TimeCreated: 2020-10-18 07:50:{i:02d}\nEventID: 10\nSourceImage: svchost.exe\nTargetImage: svchost.exe\nGrantedAccess: 0x1000",
            {"capture_id": "cap-a", "event_id": 10},
        )
        for i in range(10)
    ]
    inject_event = LogChunk(
        "event:atk-inject",
        "cap-a",
        "TimeCreated: 2020-10-18 07:51:00\nEventID: 8\nSourceImage: C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\nTargetImage: C:\\Windows\\System32\\notepad.exe\nStartFunction: LoadLibraryA",
        {"capture_id": "cap-a", "event_id": 8},
    )
    pid_event = LogChunk(
        "event:atk-pid1988",
        "cap-a",
        "TimeCreated: 2020-10-18 07:51:05\nEventID: 4688\nNewProcessId: 0x7c4\nNewProcessName: C:\\Windows\\System32\\whoami.exe\nSubjectUserName: pgustavo",
        {"capture_id": "cap-a", "event_id": 4688},
    )
    all_capture_events = whole_noise + [inject_event, pid_event]
    assert "sourceimage:" in extract_action_summary(inject_event.text)

    loads = []

    def loader(cid):
        loads.append(cid)
        return all_capture_events

    rag, _, _ = make(
        noise_chunks,
        top_k=5,
        token_budget=60,
        count_tokens=words,
        method="hybrid_field_dedup",
        events_for_capture=loader,
        field_top_k=3,
    )
    # 1. Advisory query naming T1055.001 (DLL Injection) surfaces event:atk-inject first via clue + EventID 8 rarity.
    res_adv = rag.answer("Were any of T1055.001 (Dynamic-link Library Injection) observed?", ("cap-a",))
    assert res_adv.evidence_chunk_ids[0] == "event:atk-inject"

    # 2. Incident query naming decimal process ID 1988 surfaces hex 0x7c4 event:atk-pid1988 first, and reuses cached index.
    res_inc = rag.answer("An alert flagged process ID 1988 and account pedro.gustavo; what occurred?", ("cap-a",))
    assert res_inc.evidence_chunk_ids[0] == "event:atk-pid1988"
    assert loads == ["cap-a"]

    with pytest.raises(ValueError):
        make(noise_chunks, method="hybrid_field_dedup")  # missing events_for_capture


def test_technique_clues_cover_all_committed_search_patterns_and_distinguish_subtechniques():
    import csv
    from pathlib import Path

    csv_path = Path(__file__).resolve().parent.parent / "docs" / "technique_search_patterns.csv"
    with csv_path.open(encoding="utf-8", newline="") as f:
        pattern_ids = {row["technique_id"] for row in csv.DictReader(f)}
    assert pattern_ids <= set(TECHNIQUE_CLUES.keys())

    # Asking specifically for T1218.004 (InstallUtil) must prefer InstallUtil over Mshta (T1218.005) or netsh (T1686)
    mshta_ev = LogChunk(
        "event:mshta",
        "cap-a",
        "TimeCreated: 2020-10-18 07:50:00\nEventID: 1\nImage: C:\\Windows\\System32\\mshta.exe\nCommandLine: mshta.exe payload.hta",
        {"capture_id": "cap-a", "event_id": 1},
    )
    installutil_ev = LogChunk(
        "event:installutil",
        "cap-a",
        "TimeCreated: 2020-10-18 07:50:01\nEventID: 1\nImage: C:\\Windows\\Microsoft.NET\\Framework64\\v4.0.30319\\InstallUtil.exe\nCommandLine: InstallUtil.exe /u GruntHTTP.dll",
        {"capture_id": "cap-a", "event_id": 1},
    )
    fw_ev = LogChunk(
        "event:fw",
        "cap-a",
        "TimeCreated: 2020-10-18 07:50:02\nEventID: 1\nImage: C:\\Windows\\System32\\netsh.exe\nCommandLine: netsh advfirewall set allprofiles state off",
        {"capture_id": "cap-a", "event_id": 1},
    )
    rag, _, _ = make(
        [mshta_ev],
        top_k=2,
        token_budget=60,
        count_tokens=words,
        method="hybrid_field_dedup",
        events_for_capture=lambda _cid: [mshta_ev, installutil_ev, fw_ev],
        field_top_k=2,
    )
    assert rag.answer("Check T1218.004 (InstallUtil) on host.", ("cap-a",)).evidence_chunk_ids[0] == "event:installutil"
    assert rag.answer("Check T1686 (Disable or Modify System Firewall) on host.", ("cap-a",)).evidence_chunk_ids[0] == "event:fw"


def test_guards():
    rag, _, _ = make([chunk(0)])
    with pytest.raises(ValueError):
        rag.answer("q", None)  # no scope
    with pytest.raises(ValueError):
        RagPipeline(None, None, FakeLLM(), PROMPT, top_k=5, seed=1)  # dense without embedder and store
    with pytest.raises(ValueError):
        make([chunk(0)], method="unknown_method")
    leaky = RagPipeline(None, None, FakeLLM(), PROMPT, top_k=5, seed=1,
                        retriever=lambda q, caps: [RetrievedChunk(chunk(0, capture="cap-b"), 1.0)])
    with pytest.raises(ValueError):
        leaky.answer("q", ("cap-a",))
    twice = RagPipeline(None, None, FakeLLM(), PROMPT, top_k=5, seed=1,
                        retriever=lambda q, caps: [RetrievedChunk(chunk(0), 1.0)] * 2)
    with pytest.raises(ValueError):
        twice.answer("q", ("cap-a",))


def test_no_hits_still_asks_the_model_with_empty_evidence():
    rag, llm, _ = make([])
    result = rag.answer("q", ("cap-a",))
    assert result.evidence_chunk_ids == () and "Log events:\n\n" in llm.prompts[0]


# --- no-retrieval arm: one sample per capture -------------------------------

def test_unguided_sample_is_computed_once_per_capture():
    loads = []

    def events(cid):
        loads.append(cid)
        return [chunk(i, capture=cid, words=9) for i in range(20)]

    arm = UnguidedPipeline(FakeLLM(), PROMPT, events, token_budget=50, sample_seed=1, seed=42, count_tokens=words)
    first = arm.answer("q1", ("cap-a",)).evidence_chunk_ids
    assert arm.answer("q2", ("cap-a",)).evidence_chunk_ids == first and loads == ["cap-a"]
    arm.answer("q3", ("cap-b",))
    assert loads == ["cap-a", "cap-b"] and arm.answer("q4", ("cap-a",)).evidence_chunk_ids == first
