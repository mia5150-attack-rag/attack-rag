"""The two retrieval conditions: vector search and combined retrieval (report Section 3.2 and Appendix F;
proposal Section 3; decisions D12, D16, D38).

The proposal describes RAG in one sentence: "A query is embedded, used to retrieve the top-k matching log
chunks from a Chroma vector store, and combined with those chunks into a prompt that the model uses to
generate a technique-mapped triage summary." This file ties those steps together: select evidence for the
question, pack it to the evidence budget, build the prompt, call the model and read the answer.

The code calls every retrieval condition the RAG arm (system `rag`). The setting `retrieval.method` chooses
how the evidence is selected:

- `dense`: vector search as first written (D38). The question is embedded and the `top_k` nearest indexed
  parts of the capture form the evidence list, in rank order. It was used on the development captures only;
  the test run did not use it.
- `dense_dedup`: the vector-search condition of the report. The same search, after which repeated material
  is moved to the back of the evidence list. It is the retrieval ablation (report Section 4.3 and
  Appendix G.2; D16).
- `hybrid_field_dedup`: the combined condition of the report ("combined retrieval"). A keyword search over
  the capture's whole events is placed ahead of the vector-search results. It is the retrieval condition of
  the main comparison (report Section 4.2).

The no-retrieval condition is in pipeline/unguided.py. The three model conditions share the packing routine,
the evidence budget, the prompt and the generation settings (report Section 3.2; D7, D12).

The report says "question" where the code says `query`, and "part" where the code says chunk. How the methods
were arrived at on the development captures is in docs/RAG_ARM.md and docs/V0003_DEDUP_GROUNDING_REVIEW.md.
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

# A retrieval method: given the question text and the captures to search, it returns the evidence list, best
# candidate first.
Retriever = Callable[[str, Sequence[str]], Sequence[RetrievedChunk]]

# The values `retrieval.method` accepts. In the report's words: `dense` is vector search without the
# reordering step, `dense_dedup` is the vector-search condition, and `hybrid_field_dedup` is the combined
# condition (report Section 3.2).
METHODS = ("dense", "dense_dedup", "hybrid_field_dedup")

# The fields of a cleaned Windows event that record an action: the process launched and its command line, a
# service installed, a network share opened, one process reaching into another, a script payload. The report
# calls these "fields that record actions" (Appendix F). The keyword search of the combined condition weights
# a question term more heavily when it is found in one of these fields, and uses their content to decide
# whether two events record the same action.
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

# The cue terms of the keyword search: for each technique ID, strings that Windows logs typically contain when
# the technique is used (tool names, command fragments, access masks, event IDs). The report describes them as
# "cue terms for each candidate technique named in the question, taken from a table of search patterns we
# wrote from ATT&CK before the split" (Section 3.2). That table is docs/technique_search_patterns.csv; a unit
# test checks that every row of it has an entry here (tests/test_rag_pipeline.py).
#
# The cue terms are looked up from the technique IDs written in the question itself, which only advisory
# questions carry, in their candidate list (D32). Every listed candidate gets its cue terms, true techniques
# and decoys alike. The capture's labels are never read (D4). An exact sub-technique ID is looked up first;
# the parent ID is used when the sub-technique has no entry or the question names the parent alone.
TECHNIQUE_CLUES: dict[str, tuple[str, ...]] = {
    # Sub-techniques and techniques of docs/technique_search_patterns.csv, with T1059.001 and T1685.005 added.
    # Where ATT&CK renumbered a technique (D32, D38), the old and the new ID carry the same cue terms: T1562.002
    # and T1685.001, T1562.004 and T1686, T1070.001 and T1685.005.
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
    # Parent techniques: used when a question names a parent ID alone, or a sub-technique that has no entry
    # above.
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

# Names of Windows tools, utilities and administrative shares associated with the six technique families of the
# study (report Appendix F: "a fixed list of Windows event types and tool names"), drawn from
# docs/technique_search_patterns.csv. A process-creation or share-access event whose action fields contain one
# of them receives added weight. The same list applies to every question, whatever technique it asks about.
_STRUCTURAL_TOOL_TOKENS: tuple[str, ...] = (
    "powershell", "cmd.exe", "wmiprvse", "wmic", "wsmprovhost", "msbuild", "installutil",
    "wevtutil", "auditpol", "netsh", "advfirewall", "rundll32", "regsvr32", "mshta", "cmstp",
    "hh.exe", "control.exe", "mavinject", "ntdsutil", "vssadmin", "esentutl", "certutil",
    "bitsadmin", "reg.exe", "sc.exe", "psexec", "admin$", "ipc$", "c$", "whoami", "tasklist",
    "systeminfo", "-enc",
)

# Words of a question that are ignored by the keyword search, because they occur in most questions or in most
# events and so do not point to a particular event.
_QUERY_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "what", "which", "were", "was", "are",
    "on", "in", "to", "of", "by", "or", "an", "as", "at", "be", "is", "it", "host", "hosts",
    "logs", "log", "events", "event", "activity", "occurred", "supported", "techniques", "technique",
    "att", "ck", "mitre", "windows", "during", "between", "utc", "review", "evidence", "following",
    "candidate", "candidates", "list", "listed", "any", "all", "beginning", "alert", "flagged",
    "involving", "starting", "system", "process", "execution", "access",
})
# A term, for the keyword search: at least three characters, made of lower-case letters, digits and the
# punctuation found in file paths, share names and command-line switches.
_TOKEN_RE = re.compile(r"[a-z0-9_.$\\/-]{3,}")
# A technique ID written in a question, with or without a sub-technique suffix (T1003 or T1003.001).
_TECHNIQUE_ID_RE = re.compile(r"\b(T\d{4})(?:\.(\d{3}))?\b")
# The three incident anchors (D25, D31), recognised by their wording in the question: "process ID <number>",
# "account <name>" and "<HH:MM:SS> UTC". For the time, the minutes and seconds are captured apart from the hour.
_PID_ANCHOR_RE = re.compile(r"\bprocess id\s+(\d+)\b")
_ACCOUNT_ANCHOR_RE = re.compile(r"\baccount\s+([a-z0-9_.-]+)\b")
_TIME_ANCHOR_RE = re.compile(r"\b(\d{2}):(\d{2}:\d{2})\s+utc\b")

# Fields whose values differ on every occurrence of an otherwise identical event: timestamps, process IDs,
# GUIDs, handle IDs, logon IDs and sequence numbers. Lines that start with one of these are left out when two
# pieces of evidence are compared. The report's rule: "two bodies count as the same if they differ only in
# timestamps, process IDs, or similar per-instance values" (Appendix F). Background activity produces many
# such repeats, for example a service process opening another process every few seconds.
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
    """The body of a piece of evidence: its text without the per-instance lines listed in _VOLATILE_PREFIXES.

    Two pieces with the same body record the same thing at different moments. Both retrieval conditions use
    the body to recognise repeated material, so that repeats do not fill the evidence budget ahead of distinct
    events that rank lower. If every line is a per-instance line, the whole text is returned instead.
    """
    kept = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(_VOLATILE_PREFIXES):
            continue
        kept.append(line)
    return "\n".join(kept) if kept else text.strip()


def dedup_retrieved_chunks(hits: Sequence[RetrievedChunk]) -> list[RetrievedChunk]:
    """Move repeated material to the back of the evidence list (report Section 3.2 and Appendix F).

    This is the step that turns `dense` into `dense_dedup`, the vector-search condition of the report: "it
    keeps first the highest-ranked part of each event and of each distinct event body". Nothing is removed.

    The search results (`hits`) are read in rank order and sorted into two lists:
    1. Kept first: a part whose event has not been seen yet and whose body has not been seen yet. An event
       that was split for the index has several parts; `parent_event_id` names the event a part belongs to.
    2. Moved back: every other part, in its original rank order. These follow the first list, so the packing
       routine can still fill the evidence budget when a capture has few distinct parts.
    """
    primary: list[RetrievedChunk] = []
    tail: list[RetrievedChunk] = []
    seen_parents: set[str] = set()
    seen_bodies: set[str] = set()
    # A part is kept first only if both its event and its body are new. A second part of an event already kept,
    # or a new event that repeats a body already kept, is moved back.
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
    """The action an event records: its action-field lines (ACTION_FIELD_PREFIXES) without per-instance values,
    in lower case. The code calls this the action summary.

    Two events with the same action summary did the same thing, for example ran the same command line. The
    keyword search counts how often each action summary occurs in a capture (the rarity of the action) and
    returns at most one event for each. An event with none of the action fields has an empty summary.
    """
    lines = [line for line in text.splitlines() if line.strip().startswith(ACTION_FIELD_PREFIXES)]
    return normalized_chunk_body("\n".join(lines)).lower()


class _CaptureFieldIndex:
    """The keyword search of the combined condition, for one capture (report Section 3.2 and Appendix F).

    "It scores every whole event in the capture on four signals: question terms found in the event; cue terms
    for each candidate technique named in the question [...]; exact matches on a process ID, account, or time
    given in the question; and the rarity of the event's action within the capture."

    It reads the capture's cleaned events, one whole event each, and not the vector index. An event too long
    for the embedding model is split into parts in the index, but stays whole here (report Appendix F, "The
    evidence units differ"). This search is separate from the keyword baseline (baseline/keyword.py, D18),
    which matches a whole capture against ATT&CK technique descriptions and uses no model.

    The counts below are computed once per capture and reused for every question on it.
    """

    def __init__(self, chunks: Sequence[LogChunk]):
        # `chunks` holds the capture's cleaned events, one LogChunk per whole event. The constructor counts:
        # - action_df: for each action summary, the number of events in the capture that have it;
        # - token_df: for each term, the number of events in the capture that contain it;
        # and keeps each event's action summary (chunk_asum) and set of terms (chunk_toks).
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
        """The highest-scoring events of the capture for one question, at most `top_k`, one per distinct action.

        Each event receives the sum of four scores, one per signal of the report (Appendix F): question terms,
        cue terms, exact anchor matches, and the rarity of the event's action. Events that score zero are left
        out. The combined condition calls this with top_k = 14 ("Up to 14 of the highest-scoring events, one
        per distinct action, go to the front of the evidence list"). The weights are fixed numbers written into
        the code and evaluated on the development captures before the Stage 2 freeze (D5, D38).
        """
        # Step 1. Read the question. Everything the search uses comes from the question text and the capture's
        # events; no label is read (D4).
        n_docs = len(self.chunks)
        if n_docs == 0 or top_k < 1:
            return []
        q_lower = query.lower()
        # Signal 1 input, question terms: the terms of the question that are not on the ignore list.
        q_toks = [t for t in _TOKEN_RE.findall(q_lower) if t not in _QUERY_STOPWORDS]

        # Signal 2 input, cue terms: for each technique ID written in the question (the candidate list of an
        # advisory question), the cue terms of that technique, or of its parent when the sub-technique has no entry.
        # Proactive and incident questions name no technique, so they have no cue terms.
        clue_terms: set[str] = set()
        for match in _TECHNIQUE_ID_RE.finditer(query):
            parent_id, sub_id = match.group(1), match.group(2)
            full_id = f"{parent_id}.{sub_id}" if sub_id else parent_id
            clues = TECHNIQUE_CLUES.get(full_id) or TECHNIQUE_CLUES.get(parent_id, ())
            for clue in clues:
                clue_terms.add(clue.lower())

        # Signal 3 input, anchors: the values an incident question gives as its starting point (D25).
        # - Process ID: searched for in decimal and in hexadecimal, because some Windows events write process IDs in
        #   hexadecimal (1988 is also 0x7c4).
        # - Account: searched for as written. A name of the form first.last is also searched for by each of its two
        #   parts and by first initial plus last name (pedro.gustavo is also pgustavo), the short logon form.
        # - Time: searched for by minutes and seconds only (":MM:SS"), so that an event is still found when its log
        #   source records the hour in another time zone (D36).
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

        # Step 2. Score every event of the capture.
        # Weight design note: these numeric constants (2.5/0.5, 4.0, 15/25/20, and 6.0/5.5/4.5/2.0/0.8) were
        # chosen in one pass before the dev and test runs as ordinal priority tiers, not tuned hyperparameters
        # (no per-weight grid search or ablation was run). Their relative magnitudes enforce a strict ordering:
        # exact incident anchors (15-25) > structural/state-change priors (0.8-6.0) & ATT&CK cues (4.0) >
        # action-field question terms (2.5) > header/metadata question terms (0.5).
        scored: list[tuple[float, int, LogChunk]] = []
        for idx, chunk in enumerate(self.chunks):
            chid = chunk.chunk_id
            tl = chunk.text.lower()
            toks = self.chunk_toks[chid]
            asum = self.chunk_asum[chid]
            # The Windows event ID as a number, or None if the event has none. The scores below test this number alone,
            # without the log source it came from.
            raw_eid = chunk.metadata.get("event_id")
            eid = int(raw_eid) if isinstance(raw_eid, (int, float)) or (isinstance(raw_eid, str) and raw_eid.isdigit()) else None
            # Rarity of the event's action: high when few events in the capture share its action summary, low for an
            # action repeated many times. The formula is log(1 + events in the capture / events with this action).
            freq = self.action_df[asum]
            rarity = math.log(1.0 + n_docs / max(freq, 1))

            # Signal 1, question terms found in the event. Each term counts by its inverse document frequency (IDF), so
            # a term found in few events of the capture counts more than a common one. The 5:1 weight ratio (2.5 in
            # an action field vs. 0.5 elsewhere) ensures command/process/share matches outweigh incidental hits in
            # headers or metadata (Hostname, Channel, User).
            lex_score = 0.0
            for tok in q_toks:
                if tok in toks:
                    df = self.token_df.get(tok, 1)
                    idf = math.log(1.0 + n_docs / max(df, 1))
                    lex_score += (2.5 if tok in asum else 0.5) * idf

            # Signal 2, cue terms found in the event. Set at 4.0 (above a single lexical term at 2.5) so ATT&CK cue
            # matches in action fields outrank ordinary question-word overlaps on advisory queries; a cue term found
            # elsewhere in the event adds nothing. A cue term that is not itself one of the capture's terms, for
            # example because it contains a space or is part of a longer term, is given a fixed document frequency of 5.
            clue_score = 0.0
            for clue in clue_terms:
                if clue in tl:
                    df = self.token_df.get(clue, 5)
                    idf = math.log(1.0 + n_docs / max(df, 1))
                    if clue in asum or "eventid:" in clue:
                        clue_score += 4.0 * idf

            # Signal 3, exact anchor matches. Weighted roughly an order of magnitude above Signals 1 and 4 (15-25 vs.
            # 0.5-6.0) so an incident question's explicit PID, account, or :MM:SS timestamp dominates and jumps to
            # the front of the 14-event budget ahead of background activity. A process ID or account value adds 15
            # times its IDF, plus a further 25 times the rarity when the event is process creation (1, 4688), remote
            # thread creation (8), process access (10), logon (4624), share access (5145) or service installation
            # (7045). The minutes and seconds of a time anchor add 20 times the rarity.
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

            # Signal 4, rarity of the action, with added weight for a fixed list of event types (report Appendix F).
            # This score does not depend on the question. Three ordered tiers by event ID, so high-signal state
            # changes (6.0) and tool-bearing starts/share accesses (5.5 total) outrank plain starts (2.0) and rare
            # handle/DLL/registry events (0.8, or 4.5 when naming credential/firewall/log targets):
            # - 6.0 times rarity: events that record a change of state, namely remote thread creation (8), process
            #   tampering (25), service installation (7045, 4697), clearing or stopping of logs and audit-policy changes
            #   (1102, 1100, 4719, 104), an operation on a directory object (4662) and WMI subscriptions (19, 20, 21).
            # - 2.0 times rarity: process creation (1, 4688) and share access (5140, 5145), plus 3.5 times rarity when
            #   the action names one of the tools in _STRUCTURAL_TOOL_TOKENS.
            # - Process access (10), image load (7), file creation (11) and registry events (12, 13), only when at most
            #   five events in the capture share the action: 4.5 times rarity when the event contains one of a short
            #   list of strings tied to credential dumping, firewall settings or the event-log service, otherwise
            #   0.8 times rarity.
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

            # The event's score is the sum of the four signals. The position in the capture is kept so that, between
            # equal scores, the earlier event ranks first.
            total = lex_score + clue_score + anchor_score + struct_prior
            if total > 0.0:
                scored.append((total, -idx, chunk))

        # Step 3. Take the highest-scoring events, one per distinct action. An event with no action fields is
        # compared by its body instead. Stop at `top_k` events.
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
    """One retrieval condition, from question to answer (report Section 3.2):
    question -> evidence list from the question's capture -> pack to the evidence budget -> prompt -> generate
    -> read the answer.

    `method` chooses how the evidence list is built: `dense`, `dense_dedup` (the vector-search condition) or
    `hybrid_field_dedup` (the combined condition); the file opening describes each. The combined condition
    also needs `events_for_capture`, which returns a capture's cleaned whole events, and `field_top_k`, the
    number of events the keyword search may place first (14 in the report). `retriever` replaces the
    built-in methods with any other function that returns an evidence list for (question, capture_ids). Only
    the selection of evidence differs between methods; packing, prompt, model call and answer reading are
    the same, so the conditions are compared on equal terms (D7).

    `token_budget` is the evidence budget (3,000 tokens in the report), counted by `count_tokens`, the
    model's tokenizer when the client has one. The evidence list is packed in order by prompt.pack_to_budget,
    the routine the no-retrieval condition uses with the same budget (D12). With token_budget None, the whole
    list is used. `top_k` is the number of vector-search results taken (50 in the report).

    A capture scope is required. Searching the whole index would let evidence from other captures, test
    captures included, into the answer.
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
        # The method must be one of METHODS, and the combined condition must be given a way to read the capture's
        # whole events, because its keyword search does not use the index.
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
        # The keyword search's per-capture counts, built the first time a question on that capture is answered.
        self._field_indices: dict[str, _CaptureFieldIndex] = {}
        # Choose the function that builds the evidence list.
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
        """Vector search alone: the `top_k` indexed parts whose vectors are closest to the question's vector,
        within the given captures, in rank order (D38).
        """
        return retrieve(query, self.embedder, self.store, self.top_k, capture_ids)

    def _dense_dedup(self, query: str, capture_ids: Sequence[str]) -> Sequence[RetrievedChunk]:
        """The vector-search condition of the report: vector search, then repeated material moved to the back
        of the list (report Section 3.2; the ablation of Section 4.3, D16).
        """
        return dedup_retrieved_chunks(retrieve(query, self.embedder, self.store, self.top_k, capture_ids))

    def _hybrid_field_dedup(self, query: str, capture_ids: Sequence[str]) -> Sequence[RetrievedChunk]:
        """The combined condition of the report: "places a keyword search ahead of the vector search"
        (report Section 3.2; the retrieval condition of the main comparison, Section 4.2).
        """
        # Step 1. Keyword search: the highest-scoring whole events of each capture in scope (one capture per
        # question in the study), at most `field_top_k`.
        field_hits: list[RetrievedChunk] = []
        for cid in capture_ids:
            if cid not in self._field_indices:
                self._field_indices[cid] = _CaptureFieldIndex(self._events_for_capture(cid))
            field_hits.extend(self._field_indices[cid].rank_candidates(query, top_k=self._field_top_k))
        # Step 2. Vector search, with repeated material moved back, exactly as in the vector-search condition.
        dense_hits = dedup_retrieved_chunks(retrieve(query, self.embedder, self.store, self.top_k, capture_ids))
        # Step 3. Join the two lists: the keyword-search events first, then the vector-search results in their
        # order. A vector-search result is left out when its event or its body is already in the list, so the same
        # evidence is not shown twice.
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
        """The evidence the model will see for one question, in order. No model call."""
        # Step 1. Build the evidence list with the chosen method.
        hits = list(self._retriever(query, capture_ids))
        # Step 2. Safety checks: every piece must come from the question's own capture (report Section 3.2:
        # "restricted to the question's own capture"), and none may appear twice.
        scope = set(capture_ids)
        if any(hit.chunk.capture_id not in scope for hit in hits):
            raise ValueError("retrieval returned a chunk from outside the query's capture scope")
        if len({hit.chunk.chunk_id for hit in hits}) != len(hits):
            raise ValueError("retrieval returned a chunk twice")
        # Step 3. Keep the pieces, in order, that fit the evidence budget. The packing routine adds whole pieces
        # and skips any piece that does not fit (report Appendix F, "Shared processing"; D12).
        if self.token_budget is None:
            return hits
        by_id = {hit.chunk.chunk_id: hit for hit in hits}
        packed = pack_to_budget([hit.chunk for hit in hits], self._count_tokens, self.token_budget)
        return [by_id[chunk.chunk_id] for chunk in packed]

    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult:
        """Answer one question: select the evidence, build the prompt, call the model, read the answer.

        Capture IDs never appear in the prompt text (D15). The result records the IDs of the evidence shown, the
        model's raw answer and the (ID, name) items read from it; scoring happens later, in a separate stage
        (D37)."""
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
