"""The RAG condition: retrieval-augmented generation (proposal Section 3; decisions D12, D38).

"A query is embedded, used to retrieve the top-k matching log chunks from a Chroma vector store, and
combined with those chunks into a prompt that the model uses to generate a technique-mapped triage summary."
This file ties those steps together.

The method in use and the options for running and tuning it are in docs/RAG_ARM.md.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

from collections import Counter
import math
import re
from typing import Callable, Sequence

from ..llm.base import LLMClient
from ..retrieval.context_expansion import parent_event_id
from ..retrieval.embed import Embedder
from ..retrieval.retrieve import retrieve
from ..retrieval.store import VectorStore
from ..schemas import LogChunk, RetrievedChunk, TriageResult
from .attribute import parse_answer_items
from .prompt import format_context, pack_to_budget
from .unguided import _approx_tokens, _extract_summary

# A retrieval method: given the query text and the captures to search, it returns ranked log chunks.
Retriever = Callable[[str, Sequence[str]], Sequence[RetrievedChunk]]

# Supported retrieval methods in RagPipeline.
METHODS = ("dense", "dense_dedup", "hybrid_field_dedup")

# High-signal action fields in cleaned Windows log chunks where process launches, command lines, service
# installs, network share accesses, cross-process accesses, and script payloads appear.
ACTION_FIELD_PREFIXES = (
    "CommandLine:",
    "ParentCommandLine:",
    "ServiceName:",
    "ServiceFileName:",
    "ShareName:",
    "RelativeTargetName:",
    "TargetObject:",
    "Details:",
    "HostApplication:",
    "Payload:",
    "Message:",
    "Image:",
    "SourceImage:",
    "TargetImage:",
    "NewProcessName:",
    "StartModule:",
    "StartFunction:",
)

# Public MITRE ATT&CK Enterprise Windows telemetry indicators aligned directly to the pre-split
# `docs/technique_search_patterns.csv` table (`01f6567`, 2026-10-12). Used only when a query itself names
# candidate T####(.###) IDs (advisory verification queries), matching the exact sub-technique ID when present
# and falling back to the parent ID only when a parent ID is named.
TECHNIQUE_CLUES: dict[str, tuple[str, ...]] = {
    # Sub-techniques from docs/technique_search_patterns.csv (+ T1059.001, T1685.005, and revoked aliases)
    "T1003.001": ("lsass.exe", "comsvcs", "minidump", ".dmp", "sekurlsa", "mimikatz", "nanodump", "dumpert", "sharpdump", "out-minidump", "procdump", "0x1010", "0x1410", "0x1fffff"),
    "T1003.002": ("reg", "save", "sam", "lsadump::sam", "powerdump", "get-passhashes", "esentutl", "harddiskvolumeshadowcopy"),
    "T1003.003": ("ntdsutil", "ntds.dit", "vssadmin", "win32_shadowcopy", "shadowcopy", "ninjacopy", "eventid: 216", "eventid: 325", "eventid: 326", "eventid: 327"),
    "T1003.004": ("policy\\secrets", "lsadump::secrets", "lsadump::lsa", "hklm\\security", "save"),
    "T1003.006": ("1131f6aa", "1131f6ad", "89e95b76", "dcsync", "getncchanges", "drsuapi", "eventid: 4662"),
    "T1012": ("reg", "query", "get-itemproperty", "get-childitem"),
    "T1021.002": ("admin$", "c$", "ipc$", "eventid: 5140", "eventid: 5145", "psexec", "psexesvc", "svcctl", "smbexec", "eventid: 7045", "eventid: 4697"),
    "T1021.003": ("mmc20", "shellwindows", "shellbrowserwindow", "excel.application", "executeexcel4macro", "registerxll", "-embedding", "135"),
    "T1021.006": ("wsmprovhost", "5985", "5986", "enter-pssession", "invoke-command", "new-pssession", "winrs"),
    "T1033": ("whoami", "quser", "query user", "env:username", "getcurrent"),
    "T1041": ("eventid: 3", "uploadfile", "uploaddata", "-method post", "exfil"),
    "T1047": ("wmiprvse", "wmic", "win32_process", "invoke-wmimethod", "invoke-cimmethod", "activescripteventconsumer", "commandlineeventconsumer", "__eventfilter", "wmi-activity"),
    "T1055.001": ("eventid: 8", "loadlibrary", "createremotethread", "mavinject", "dllinjection", "startmodule", "startfunction"),
    "T1055.002": ("eventid: 8", "eventid: 25", "reflectivepeinjection", "peinjection", "virtualallocex", "writeprocessmemory", "0x1fffff", "0x1f3fff"),
    "T1055.003": ("eventid: 8", "setthreadcontext", "suspendthread", "psinject"),
    "T1057": ("tasklist", "get-process", "process list"),
    "T1059.001": ("powershell", "-enc", "hostapplication", "eventid: 4103", "eventid: 4104"),
    "T1082": ("systeminfo", "hostname", "get-computerinfo", "win32_operatingsystem", "dxdiag"),
    "T1105": ("certutil", "urlcache", "bitsadmin", "start-bitstransfer", "invoke-webrequest", "downloadfile", "downloadstring", "wget", "curl", "eventid: 11"),
    "T1134.001": ("token::elevate", "incognito", "impersonat", "duplicatetoken", "getsystem", "steal_token", "logontype: 9"),
    "T1204.002": ("explorer.exe", "winword.exe", "excel.exe", "outlook.exe", "powerpnt.exe", ".docm", ".xlsm", ".hta", ".lnk", ".iso", ".scr"),
    "T1218.001": ("hh.exe", ".chm"),
    "T1218.002": ("control.exe", ".cpl", "control_rundll"),
    "T1218.003": ("cmstp",),
    "T1218.004": ("installutil",),
    "T1218.005": ("mshta", ".hta", "vbscript:", "javascript:"),
    "T1218.010": ("regsvr32", "scrobj.dll", ".sct"),
    "T1218.011": ("rundll32",),
    "T1543.003": ("eventid: 7045", "eventid: 4697", "sc.exe", "new-service", "imagepath", "servicename"),
    "T1685.001": ("auditpol", "wevtutil", "eventid: 1102", "eventid: 1100", "eventid: 4719", "eventid: 104", "eventlog", "minint"),
    "T1562.002": ("auditpol", "wevtutil", "eventid: 1102", "eventid: 1100", "eventid: 4719", "eventid: 104", "eventlog", "minint"),
    "T1685.005": ("wevtutil", "clear-eventlog", "eventid: 1102", "eventid: 104"),
    "T1070.001": ("wevtutil", "clear-eventlog", "eventid: 1102", "eventid: 104"),
    "T1686": ("netsh", "advfirewall", "firewall", "set-netfirewall", "new-netfirewallrule", "disable-netfirewall", "firewallpolicy", "firewallrules"),
    "T1562.004": ("netsh", "advfirewall", "firewall", "set-netfirewall", "new-netfirewallrule", "disable-netfirewall", "firewallpolicy", "firewallrules"),
    # Parent-level fallbacks when a query names a 4-digit parent technique ID without a sub-technique suffix
    "T1003": ("lsass.exe", "comsvcs", "minidump", "sekurlsa", "sam", "ntdsutil", "ntds.dit", "dcsync", "eventid: 4662", "0x1fffff", "0x1410", "0x1010"),
    "T1021": ("admin$", "c$", "ipc$", "eventid: 5140", "eventid: 5145", "eventid: 7045", "eventid: 4697", "wsmprovhost", "-embedding"),
    "T1055": ("eventid: 8", "eventid: 25", "startmodule", "startfunction", "createremotethread", "mavinject", "0x1fffff"),
    "T1059": ("powershell", "cmd.exe", "-enc", "hostapplication", "eventid: 4103", "eventid: 4104", "cscript.exe", "wscript.exe"),
    "T1070": ("eventid: 1102", "eventid: 104", "wevtutil", "clear-eventlog"),
    "T1134": ("token::elevate", "incognito", "impersonat", "duplicatetoken", "getsystem", "logontype: 9"),
    "T1204": ("explorer.exe", "winword.exe", "excel.exe", "outlook.exe", ".lnk", ".hta"),
    "T1218": ("installutil", "rundll32", "regsvr32", "mshta", "msbuild", "cmstp", "hh.exe", "control.exe"),
    "T1543": ("eventid: 7045", "eventid: 4697", "sc.exe", "new-service", "servicename"),
    "T1562": ("eventid: 1102", "wevtutil", "auditpol", "netsh", "advfirewall", "mpcmdrun", "set-mppreference"),
    "T1685": ("auditpol", "wevtutil", "clear-eventlog", "eventid: 1102", "eventid: 1100", "eventid: 4719", "eventid: 104"),
}

# Tool, utility, and share tokens across all 6 technique families from `docs/technique_search_patterns.csv`,
# used as a uniform structural tie-breaker on rare process/share events.
_STRUCTURAL_TOOL_TOKENS: tuple[str, ...] = (
    "powershell", "cmd.exe", "wmiprvse", "wmic", "wsmprovhost", "msbuild", "installutil",
    "wevtutil", "auditpol", "netsh", "advfirewall", "rundll32", "regsvr32", "mshta", "cmstp",
    "hh.exe", "control.exe", "mavinject", "ntdsutil", "vssadmin", "esentutl", "certutil",
    "bitsadmin", "reg.exe", "sc.exe", "psexec", "admin$", "ipc$", "c$", "whoami", "tasklist",
    "systeminfo", "-enc",
)

_QUERY_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "what", "which", "were", "was", "are",
    "on", "in", "to", "of", "by", "or", "an", "as", "at", "be", "is", "it", "host", "hosts",
    "logs", "log", "events", "event", "activity", "occurred", "supported", "techniques", "technique",
    "att", "ck", "mitre", "windows", "during", "between", "utc", "review", "evidence", "following",
    "candidate", "candidates", "list", "listed", "any", "all", "beginning", "alert", "flagged",
    "involving", "starting", "system", "process", "execution", "access",
})
_TOKEN_RE = re.compile(r"[a-z0-9_.$\\/-]{3,}")
_TECHNIQUE_ID_RE = re.compile(r"\b(T\d{4})(?:\.(\d{3}))?\b")
_PID_ANCHOR_RE = re.compile(r"\bprocess id\s+(\d+)\b")
_ACCOUNT_ANCHOR_RE = re.compile(r"\baccount\s+([a-z0-9_.-]+)\b")
_TIME_ANCHOR_RE = re.compile(r"\b(\d{2}):(\d{2}:\d{2})\s+utc\b")

# Volatile per-instance field prefixes stripped when checking whether two retrieved chunks carry the same
# structural event body (e.g. repetitive Sysmon:10 svchost.exe continuation parts or PowerShell:4103 footers
# that differ only in timestamp, PID, GUID, handle ID or sequence number).
_VOLATILE_PREFIXES = (
    "TimeCreated:",
    "UtcTime:",
    "ProcessGuid:",
    "ProcessGUID:",
    "SourceProcessGUID:",
    "SourceProcessGuid:",
    "TargetProcessGUID:",
    "TargetProcessGuid:",
    "ProcessId:",
    "SourceProcessId:",
    "TargetProcessId:",
    "SourceThreadId:",
    "HandleId:",
    "SourceHandleId:",
    "TargetHandleId:",
    "SubjectLogonId:",
    "TargetLogonId:",
    "Sequence Number =",
    "RunspaceId:",
    "ScriptBlockId:",
)


def normalized_chunk_body(text: str) -> str:
    """Return a chunk's text with volatile per-instance lines (timestamps, PIDs, GUIDs, handle IDs) omitted.

    Used by `dedup_retrieved_chunks` (`retrieval.method=dense_dedup`) so near-identical repetitive chunks
    (such as dozens of `Sysmon:10` `svchost.exe` `:part:002` ticks) do not crowd out distinct lower-ranked
    events before `pack_to_budget`. Falls back to the full stripped text if every line was volatile.
    """
    kept = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(_VOLATILE_PREFIXES):
            continue
        kept.append(line)
    return "\n".join(kept) if kept else text.strip()


def dedup_retrieved_chunks(hits: Sequence[RetrievedChunk]) -> list[RetrievedChunk]:
    """Reorder retrieved candidates so distinct parent events and distinct normalized bodies come first.

    Walks `hits` in similarity rank order:
    1. Primary pass: keep the highest-ranked chunk for each unseen parent event (`event:<key>`) AND unseen
       normalized body (`normalized_chunk_body`).
    2. Fallback tail: append any skipped chunks in their original rank order so `pack_to_budget` can still
       fill the token budget if a capture has fewer unique chunks than the budget holds.
    """
    primary: list[RetrievedChunk] = []
    tail: list[RetrievedChunk] = []
    seen_parents: set[str] = set()
    seen_bodies: set[str] = set()
    for hit in hits:
        parent = parent_event_id(hit.chunk.chunk_id)
        body = normalized_chunk_body(hit.chunk.text)
        if parent not in seen_parents and body not in seen_bodies:
            seen_parents.add(parent)
            seen_bodies.add(body)
            primary.append(hit)
        else:
            tail.append(hit)
    return primary + tail


def extract_action_summary(text: str) -> str:
    """Return the normalized high-signal action lines of a chunk (`CommandLine`, `ServiceName`, `ShareName`, etc.)."""
    lines = [line for line in text.splitlines() if line.strip().startswith(ACTION_FIELD_PREFIXES)]
    return normalized_chunk_body("\n".join(lines)).lower()


class _CaptureFieldIndex:
    """Cached per-capture lexical and action-rarity statistics over whole cleaned event chunks."""

    def __init__(self, chunks: Sequence[LogChunk]):
        self.chunks = tuple(chunks)
        self.action_df: Counter[str] = Counter()
        self.token_df: Counter[str] = Counter()
        self.chunk_asum: dict[str, str] = {}
        self.chunk_toks: dict[str, frozenset[str]] = {}
        for chunk in self.chunks:
            asum = extract_action_summary(chunk.text)
            self.chunk_asum[chunk.chunk_id] = asum
            self.action_df[asum] += 1
            toks = frozenset(_TOKEN_RE.findall(chunk.text.lower()))
            self.chunk_toks[chunk.chunk_id] = toks
            for tok in toks:
                self.token_df[tok] += 1

    def rank_candidates(self, query: str, top_k: int = 14) -> list[RetrievedChunk]:
        """Rank up to `top_k` distinct-action whole-event chunks for `query` using field-weighted lexical IDF,
        public ATT&CK technique clues (for advisory T#### candidates), exact PID/user/time anchor matching,
        and within-capture structural rarity.
        """
        n_docs = len(self.chunks)
        if n_docs == 0 or top_k < 1:
            return []
        q_lower = query.lower()
        q_toks = [t for t in _TOKEN_RE.findall(q_lower) if t not in _QUERY_STOPWORDS]

        clue_terms: set[str] = set()
        for match in _TECHNIQUE_ID_RE.finditer(query):
            parent_id, sub_id = match.group(1), match.group(2)
            full_id = f"{parent_id}.{sub_id}" if sub_id else parent_id
            clues = TECHNIQUE_CLUES.get(full_id) or TECHNIQUE_CLUES.get(parent_id, ())
            for clue in clues:
                clue_terms.add(clue.lower())

        extra_exact: set[str] = set()
        for match in _PID_ANCHOR_RE.finditer(q_lower):
            pid_int = int(match.group(1))
            extra_exact.add(str(pid_int))
            extra_exact.add(hex(pid_int))
        for match in _ACCOUNT_ANCHOR_RE.finditer(q_lower):
            acct = match.group(1).rstrip(".,;?")
            extra_exact.add(acct)
            if "." in acct:
                parts = [p for p in acct.split(".") if p]
                extra_exact.update(parts)
                if len(parts) >= 2 and parts[0]:
                    extra_exact.add(parts[0][0] + parts[1])
        time_mmss = {":" + match.group(2) for match in _TIME_ANCHOR_RE.finditer(q_lower)}

        scored: list[tuple[float, int, LogChunk]] = []
        for idx, chunk in enumerate(self.chunks):
            chid = chunk.chunk_id
            tl = chunk.text.lower()
            toks = self.chunk_toks[chid]
            asum = self.chunk_asum[chid]
            raw_eid = chunk.metadata.get("event_id")
            eid = int(raw_eid) if isinstance(raw_eid, (int, float)) or (isinstance(raw_eid, str) and raw_eid.isdigit()) else None
            freq = self.action_df[asum]
            rarity = math.log(1.0 + n_docs / max(freq, 1))

            lex_score = 0.0
            for tok in q_toks:
                if tok in toks:
                    df = self.token_df.get(tok, 1)
                    idf = math.log(1.0 + n_docs / max(df, 1))
                    lex_score += (2.5 if tok in asum else 0.5) * idf

            clue_score = 0.0
            for clue in clue_terms:
                if clue in tl:
                    df = self.token_df.get(clue, 5)
                    idf = math.log(1.0 + n_docs / max(df, 1))
                    if clue in asum or "eventid:" in clue:
                        clue_score += 4.0 * idf

            anchor_score = 0.0
            for ex in extra_exact:
                if ex in toks or ex in tl:
                    df = self.token_df.get(ex, 1)
                    anchor_score += 15.0 * math.log(1.0 + n_docs / max(df, 1))
                    if eid in (1, 8, 10, 4688, 4624, 5145, 7045):
                        anchor_score += 25.0 * rarity
            for mmss in time_mmss:
                if mmss in tl:
                    anchor_score += 20.0 * rarity

            struct_prior = 0.0
            if eid in (8, 25, 7045, 4697, 1102, 1100, 4719, 104, 4662, 19, 20, 21):
                struct_prior = 6.0 * rarity
            elif eid in (1, 4688, 5140, 5145):
                struct_prior = 2.0 * rarity
                if any(p in asum for p in _STRUCTURAL_TOOL_TOKENS):
                    struct_prior += 3.5 * rarity
            elif eid in (10, 7, 11, 12, 13) and freq <= 5:
                if any(k in asum or k in tl for k in ("lsass.exe", "comsvcs", "0x1fffff", "0x1f3fff", "ntds.dit", "policy\\secrets", "firewallpolicy", "services\\eventlog")):
                    struct_prior = 4.5 * rarity
                else:
                    struct_prior = 0.8 * rarity

            total = lex_score + clue_score + anchor_score + struct_prior
            if total > 0.0:
                scored.append((total, -idx, chunk))

        scored.sort(reverse=True)
        seen_asum: set[str] = set()
        out: list[RetrievedChunk] = []
        for score, _neg_idx, chunk in scored:
            asum = self.chunk_asum[chunk.chunk_id] or normalized_chunk_body(chunk.text).lower()
            if asum in seen_asum:
                continue
            seen_asum.add(asum)
            out.append(RetrievedChunk(chunk=chunk, score=round(float(score), 6)))
            if len(out) >= top_k:
                break
        return out


class RagPipeline:
    """query -> retrieve within the capture -> pack to the token budget -> prompt -> generate -> parse.

    Default retrieval is dense: the query is embedded and the `top_k` nearest parts of the capture are
    the candidates, in rank order. `retriever` replaces that step with any other method that returns
    ranked chunks for (query, capture_ids), for example a hybrid or sibling-context method; the rest of the
    pipeline is unchanged, so methods are compared on equal terms.

    `token_budget` caps the rendered evidence, counted by `count_tokens` (the model's tokenizer when the
    client has one). Candidates are packed in rank order by prompt.pack_to_budget, the routine the
    no-retrieval condition uses with the same budget (D12). With token_budget None, all candidates are used.

    A capture scope is required. Searching the whole index would let evidence from other captures,
    test captures included, into the answer.
    """

    def __init__(self, embedder: Embedder | None, store: VectorStore | None, llm: LLMClient,
                 prompt_text: str, top_k: int, seed: int,
                 *,
                 token_budget: int | None = None,
                 count_tokens: Callable[[str], int] | None = None,
                 retriever: Retriever | None = None,
                 method: str = "dense",
                 events_for_capture: Callable[[str], Sequence[LogChunk]] | None = None,
                 field_top_k: int = 14,
                 max_tokens: int = 1024,
                 temperature: float = 0.0):
        if top_k < 1:
            raise ValueError("top_k must be positive")
        if token_budget is not None and token_budget < 1:
            raise ValueError("token_budget must be positive")
        # Dense retrieval needs the embedding model and the vector store. A custom retriever brings its own.
        if retriever is None and (embedder is None or store is None):
            raise ValueError("dense retrieval needs an embedder and a store")
        if retriever is None and method not in METHODS:
            raise ValueError(f"unsupported retrieval method {method!r}; choose from {METHODS}")
        if retriever is None and method == "hybrid_field_dedup" and events_for_capture is None:
            raise ValueError("hybrid_field_dedup retrieval requires events_for_capture")
        self.embedder, self.store, self.llm = embedder, store, llm
        self.prompt_text, self.top_k, self.seed = prompt_text, top_k, seed
        self.token_budget = token_budget
        self._count_tokens = count_tokens or getattr(llm, "count_tokens", None) or _approx_tokens
        self._events_for_capture = events_for_capture
        self._field_top_k = field_top_k
        self._field_indices: dict[str, _CaptureFieldIndex] = {}
        if retriever is not None:
            self._retriever = retriever
        elif method == "hybrid_field_dedup":
            self._retriever = self._hybrid_field_dedup
        elif method == "dense_dedup":
            self._retriever = self._dense_dedup
        else:
            self._retriever = self._dense
        self.method = method
        self.max_tokens, self.temperature = max_tokens, temperature

    def _dense(self, query: str, capture_ids: Sequence[str]) -> Sequence[RetrievedChunk]:
        """Dense retrieval: the top_k chunks whose vectors are closest to the query's vector, within the given
        captures.
        """
        return retrieve(query, self.embedder, self.store, self.top_k, capture_ids)

    def _dense_dedup(self, query: str, capture_ids: Sequence[str]) -> Sequence[RetrievedChunk]:
        """Dense retrieval followed by parent-event and structural-body deduplication before budget packing."""
        return dedup_retrieved_chunks(retrieve(query, self.embedder, self.store, self.top_k, capture_ids))

    def _hybrid_field_dedup(self, query: str, capture_ids: Sequence[str]) -> Sequence[RetrievedChunk]:
        """Field-aware lexical + ATT&CK clue + anchor + rarity whole-event retrieval fused with deduplicated
        dense vector candidates.
        """
        field_hits: list[RetrievedChunk] = []
        for cid in capture_ids:
            if cid not in self._field_indices:
                self._field_indices[cid] = _CaptureFieldIndex(self._events_for_capture(cid))
            field_hits.extend(self._field_indices[cid].rank_candidates(query, top_k=self._field_top_k))
        dense_hits = dedup_retrieved_chunks(retrieve(query, self.embedder, self.store, self.top_k, capture_ids))
        seen_parents = {parent_event_id(hit.chunk.chunk_id) for hit in field_hits}
        seen_bodies = {normalized_chunk_body(hit.chunk.text) for hit in field_hits}
        fused = list(field_hits)
        for hit in dense_hits:
            parent = parent_event_id(hit.chunk.chunk_id)
            body = normalized_chunk_body(hit.chunk.text)
            if parent not in seen_parents and body not in seen_bodies:
                seen_parents.add(parent)
                seen_bodies.add(body)
                fused.append(RetrievedChunk(chunk=hit.chunk, score=hit.score))
        return fused

    def retrieve_context(self, query: str, capture_ids: Sequence[str]) -> list[RetrievedChunk]:
        """The evidence the model will see, in order. No model call."""
        # Step 1. Retrieve the candidates.
        hits = list(self._retriever(query, capture_ids))
        # Step 2. Safety checks: every chunk must come from the query's own capture, and none may appear
        # twice.
        scope = set(capture_ids)
        if any(hit.chunk.capture_id not in scope for hit in hits):
            raise ValueError("retrieval returned a chunk from outside the query's capture scope")
        if len({hit.chunk.chunk_id for hit in hits}) != len(hits):
            raise ValueError("retrieval returned a chunk twice")
        # Step 3. Keep the candidates, in rank order, that fit the token budget.
        if self.token_budget is None:
            return hits
        by_id = {hit.chunk.chunk_id: hit for hit in hits}
        packed = pack_to_budget([hit.chunk for hit in hits], self._count_tokens, self.token_budget)
        return [by_id[chunk.chunk_id] for chunk in packed]

    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult:
        """Answer one query: retrieve, build the prompt, call the model, read the answer.

        Capture IDs never appear in the prompt text."""
        if not capture_ids:
            raise ValueError("the RAG arm needs a capture scope")
        # The evidence, then the prompt, then the model call, then reading the answer: the same last three
        # steps as the no-retrieval condition.
        context = self.retrieve_context(query, capture_ids)
        rendered_prompt = self.prompt_text.format(query=query, evidence=format_context(context))
        resp = self.llm.generate(rendered_prompt, max_tokens=self.max_tokens, temperature=self.temperature,
                                 seed=self.seed)
        answer_items = parse_answer_items(resp.text)
        return TriageResult(
            query=query,
            summary=_extract_summary(resp.text),
            predicted_techniques=tuple(item.technique_id for item in answer_items if item.technique_id),
            evidence_chunk_ids=tuple(hit.chunk.chunk_id for hit in context),
            raw_model_output=resp.text,
            system="rag",
            answer_items=answer_items,
            usage=dict(resp.usage),
        )
