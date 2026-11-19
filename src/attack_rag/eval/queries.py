"""Building the evaluation queries from the frozen pool of wordings (proposal Section 4, Table 1 "Queries";
decisions D30 to D33).

What it does. Each wording in the pool is a query with placeholders (host, time window, log sources,
candidate list, anchor). This module fills the placeholders for each capture and produces two lists that are
kept apart on purpose:

  data/eval/queries/<version>_queries.jsonl    what the systems are asked (no answers)
  data/labels/otrf/<version>_query_gold.jsonl  what each query is scored against (evaluation only)

Design (decided 2026-10-11 and 2026-10-12):
- Single-technique captures get 3 advisory and 3 proactive queries, one per question type.
- LSASS campaigns get the same, plus 6 incident queries: two per question type, with each anchor type (user,
process, time) used twice.
- Wordings are dealt from a seeded shuffle, in turn across captures, so every wording is used about equally.
- Advisory candidate lists hold the capture's true labels plus 2 to 5 decoys from the capture's eligible
decoys, with at least one same-family near-miss when one is eligible, in seeded random order (D32).
- Answer keys: the published labels (main key), and the labels plus the techniques the decoy check found
present (second key, D24). Match levels (D2) and averaging (D3) are applied later, at scoring time.

The functions take and return plain data, so they can be tested without capture files.
scripts/build_queries.py loads the inputs and writes the files.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

# The three question types and the three kinds of incident anchor (D31).
QTYPES = ("identification", "timeline", "remediation")
ANCHOR_TYPES = ("user", "process", "time")

# Function words that the event-word overlap filter ignores. They say nothing about any event.
STOP = frozenset("""a an the of to in on for and or by with from as at is are be been was were this that these those
it its into via any all each other their there than then also such not no one two more most some only if so what
which when where who how whether we our us you your me my i do did does can could should would will may might
just about after before around up down out over under again further once here both few own same too very has have
had having being""".split())
# Used to split joined names such as 'TargetImage' into words, and to find words.
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_WORD = re.compile(r"[a-z0-9]+")


def parent(technique_id: str) -> str:
    """The parent technique of an ID: 'T1003.001' gives 'T1003'."""
    return technique_id.split(".")[0]


@dataclass(frozen=True)
class Wording:
    """One query wording from the pool, with its use case, question type, anchor type (incident only) and
    length class.
    """
    wording_id: str
    use: str            # advisory, proactive, incident
    qtype: str
    anchor_type: str    # "" except for incident
    text: str
    length: str


@dataclass(frozen=True)
class CaptureInputs:
    """Everything the builder needs to know about one capture.

    labels: the published labels at the pinned ATT&CK version. scope: the values for the host, time-window
    and log-source placeholders. eligible_decoys: techniques that may be offered as decoys for this capture.
    present_extra: techniques the decoy check found present but unlabelled. anchors: the incident anchors,
    by type.
    """
    capture_id: str
    family: str
    is_campaign: bool
    labels: frozenset[str]          # published labels, mapped to the pinned ATT&CK version
    scope: Mapping[str, str]        # host, time_window, log_sources
    eligible_decoys: tuple[str, ...]
    present_extra: frozenset[str] = frozenset()   # decoy check: present but unlabelled
    anchors: Mapping[str, str] = field(default_factory=dict)  # anchor_type -> rendered text


def deal_wordings(wordings: Sequence[Wording], capture_ids: Sequence[str], per_capture: int,
                  seed: int) -> dict[str, list[Wording]]:
    """Hand out wordings to captures in turn, from a seeded shuffle, so each wording is used about equally.

    Returns capture ID -> its wordings. A capture never gets the same wording twice in a row while there are
    enough wordings.
    """
    if not wordings:
        raise ValueError("no wordings in this cell")
    order = list(wordings)
    random.Random(seed).shuffle(order)
    out: dict[str, list[Wording]] = {}
    # k runs through the shuffled wordings and wraps around at the end.
    k = 0
    for cid in capture_ids:
        picks = []
        for _ in range(per_capture):
            picks.append(order[k % len(order)])
            k += 1
        out[cid] = picks
    return out


def choose_decoys(true_ids: Iterable[str], eligible: Sequence[str], family_of: Mapping[str, str],
                  rng: random.Random, k_min: int = 2, k_max: int = 5) -> list[str]:
    """Pick the decoys for one advisory query: at least one near-miss from the same family when one is
    available, the rest at random.

    A sub-technique of a parent-only true label is never offered as a decoy, because naming it could be a
    correct, more specific answer (D2).
    """
    true_ids = set(true_ids)
    # Decoys must not be true, and must not fall under a parent-only true label.
    parent_only = {t for t in true_ids if "." not in t}
    pool = [t for t in eligible if t not in true_ids and parent(t) not in parent_only]
    if len(pool) < k_min:
        raise ValueError("too few eligible decoys")
    # How many decoys: a seeded random number from 2 to 5, limited by what is available.
    k = min(rng.randint(k_min, k_max), len(pool))
    # Near-misses: eligible decoys from the same technique family as a true label.
    true_fams = {family_of.get(t) for t in true_ids} - {None}
    near = [t for t in pool if family_of.get(t) in true_fams]
    picks: list[str] = []
    if near:
        picks.append(rng.choice(near))
    rest = [t for t in pool if t not in picks]
    picks += rng.sample(rest, k - len(picks))
    return picks


def advisory_true(labels: Iterable[str], pool_ids: set[str]) -> list[str]:
    """The true techniques shown in an advisory candidate list: labels that are in the decoy pool, and parent-
    only labels whose family is in the pool.
    """
    return sorted(t for t in labels if t in pool_ids or ("." not in t and any(parent(p) == t for p in pool_ids)))


def render(text: str, values: Mapping[str, str]) -> str:
    """Fill the placeholders of a wording. An unfilled placeholder raises an error."""
    out = text
    for key, val in values.items():
        out = out.replace("{" + key + "}", val)
    if "{" in out:
        raise ValueError(f"unfilled placeholder in: {out}")
    return out


def words(text: str) -> set[str]:
    """The lower-case words of a text. Joined names are split first, so 'TargetImage' gives 'target' and
    'image'.
    """
    return set(_WORD.findall(_CAMEL.sub(" ", text).lower()))


def event_words(event: Any) -> set[str]:
    """The words of every field name and value of one event, including nested values."""
    out: set[str] = set()
    if isinstance(event, Mapping):
        for k, v in event.items():
            out |= words(str(k)) | event_words(v)
    elif isinstance(event, list):
        for v in event:
            out |= event_words(v)
    elif event is not None:
        out |= words(str(event))
    return out


def content_words(text: str, min_len: int = 3) -> set[str]:
    """The words of a wording that the overlap filter checks: no function words and no very short words."""
    return {w for w in words(text) if len(w) >= min_len and w not in STOP}


def event_overlap(text: str, slot_text: str, word_events: Mapping[str, int], n_events: int,
                  min_len: int = 3) -> list[tuple[str, int, float]]:
    """The words of a query that also occur in the capture's events (docs/QUERY_METHOD.md section 8).

    A query that reuses the words of the events would favour word matching. Words that come from the filled
    placeholders (host, time window, log sources, anchor, candidate list) are exempt, because they overlap
    by design. Returns (word, number of events containing it, share of the capture's events), sorted by
    word.
    """
    if n_events <= 0:
        raise ValueError("capture has no events")
    # The query's own content words, without those that came from the placeholders.
    own = content_words(text, min_len) - words(slot_text)
    return sorted((w, word_events[w], word_events[w] / n_events) for w in own if word_events.get(w, 0) > 0)


def build_check_set(captures: Sequence[CaptureInputs], sample_ids: Sequence[str], wordings: Sequence[Wording],
                    main_queries: Sequence[Mapping], names: Mapping[str, str], seed: int):
    """Fill the hand-written check set (D33) on its capture sample. Returns (queries, gold).

    Each sampled capture gets one advisory and one proactive query; each campaign also gets three
    incident queries, one per question type with each anchor type once. Question and anchor types
    rotate over a seeded order so each is used about equally. An advisory query reuses the
    candidate list of the main-set advisory query of the same capture and question type, so the
    two sets differ in wording only.
    """
    # Check that every sampled capture is in the selection.
    by_id = {c.capture_id: c for c in captures}
    missing = [cid for cid in sample_ids if cid not in by_id]
    if missing:
        raise ValueError(f"sample captures not in the selection: {missing}")
    # The check set has exactly one wording per use case, question type and anchor type.
    cell: dict[tuple[str, str, str], Wording] = {}
    for w in wordings:
        key = (w.use, w.qtype, w.anchor_type)
        if key in cell:
            raise ValueError(f"two check-set wordings for {key}")
        cell[key] = w
    # The advisory queries of the main set, to reuse their candidate lists.
    main_adv = {(q["capture_id"], q["qtype"]): q for q in main_queries if q["use"] == "advisory"}

    # A seeded order of the sample, used to rotate question types and anchor types evenly.
    order = sorted(sample_ids)
    random.Random(seed).shuffle(order)
    camp = [cid for cid in order if by_id[cid].is_campaign]
    queries, gold = [], []
    for i, cid in enumerate(order):
        c = by_id[cid]
        # One advisory and one proactive wording for this capture, with rotating question types.
        jobs = [(cell[("advisory", QTYPES[i % 3], "")], ""),
                (cell[("proactive", QTYPES[(i + 1) % 3], "")], "")]
        # A campaign also gets three incident wordings: one per question type, each anchor type once.
        if c.is_campaign:
            r = camp.index(cid) % 3
            jobs += [(cell[("incident", qt, ANCHOR_TYPES[(k + r) % 3])], ANCHOR_TYPES[(k + r) % 3])
                     for k, qt in enumerate(QTYPES)]
        for n, (w, at) in enumerate(jobs, 1):
            # Fill the placeholders: scope, then the candidate list or the anchor where the wording has one.
            values = dict(c.scope)
            cand = None
            if w.use == "advisory":
                cand = list(main_adv[(cid, w.qtype)]["candidates"])
                values["candidates"] = ", ".join(f"{t} ({names[t]})" for t in cand)
            if at:
                values["anchor"] = c.anchors[at]
            qid = f"{cid}:h{n:02d}"
            q = {"query_id": qid, "capture_id": cid, "use": w.use, "qtype": w.qtype, "anchor_type": at,
                 "wording_id": w.wording_id, "length": w.length, "text": render(w.text, values)}
            # The answer-key row for this query. It goes to the separate gold file.
            g = {"query_id": qid, "capture_id": cid, "use": w.use, "family": c.family, "is_campaign": c.is_campaign,
                 "labels": sorted(c.labels), "labels_expanded": sorted(c.labels | c.present_extra)}
            if cand is not None:
                q["candidates"] = cand
                g["candidates_true"] = sorted(set(cand) & set(c.labels))
            queries.append(q)
            gold.append(g)
    return queries, gold


def build(captures: Sequence[CaptureInputs], wordings: Sequence[Wording], pool_ids: set[str],
          family_of: Mapping[str, str], names: Mapping[str, str], seed: int):
    """Build the main query set. Returns (queries, gold): two lists with one entry per query-capture pair.

    `queries` holds what the systems are asked. `gold` holds the answer keys and is written to a separate
    file that only the scoring code reads.
    """
    queries, gold = [], []
    # Group the wordings by use case, question type and anchor type.
    cells: dict[tuple[str, str, str], list[Wording]] = {}
    for w in wordings:
        cells.setdefault((w.use, w.qtype, w.anchor_type), []).append(w)
    ids = [c.capture_id for c in captures]
    camp = [c.capture_id for c in captures if c.is_campaign]
    # Deal the wordings of each group to the captures. Each group has its own seed, derived from the main
    # seed.
    dealt: dict[tuple, dict[str, list[Wording]]] = {}
    for qi, qt in enumerate(QTYPES):
        for ui, use in enumerate(("advisory", "proactive")):
            dealt[(use, qt, "")] = deal_wordings(cells[(use, qt, "")], ids, 1, seed + 100 * ui + qi)
        for ai, at in enumerate(ANCHOR_TYPES):
            dealt[("incident", qt, at)] = deal_wordings(cells[("incident", qt, at)], camp, 1,
                                                        seed + 1000 + 10 * qi + ai)

    for c in captures:
        # A separate seeded random source per capture, so one capture's draws do not depend on the others.
        rng = random.Random(f"{seed}:{c.capture_id}")
        base = dict(c.scope)
        n = 0

        def emit(w: Wording, extra: Mapping[str, str], cand: list[str] | None, anchor_type: str = ""):
            """Add one query and its answer-key row. Query IDs are the capture ID plus a letter for the use
            case and a running number.
            """
            nonlocal n
            n += 1
            qid = f"{c.capture_id}:{w.use[0]}{n:02d}"
            q = {"query_id": qid, "capture_id": c.capture_id, "use": w.use, "qtype": w.qtype,
                 "anchor_type": anchor_type, "wording_id": w.wording_id, "length": w.length,
                 "text": render(w.text, {**base, **extra})}
            if cand is not None:
                q["candidates"] = cand
            queries.append(q)
            g = {"query_id": qid, "capture_id": c.capture_id, "use": w.use, "family": c.family,
                 "is_campaign": c.is_campaign, "labels": sorted(c.labels),
                 "labels_expanded": sorted(c.labels | c.present_extra)}
            if cand is not None:
                g["candidates_true"] = sorted(set(cand) & set(c.labels))
            gold.append(g)

        for qt in QTYPES:
            # Advisory: the true techniques plus decoys, shuffled, shown with their names.
            w = dealt[("advisory", qt, "")][c.capture_id][0]
            true_ids = advisory_true(c.labels, pool_ids)
            cand = true_ids + choose_decoys(true_ids, c.eligible_decoys, family_of, rng)
            rng.shuffle(cand)
            listing = ", ".join(f"{t} ({names[t]})" for t in cand)
            emit(w, {"candidates": listing}, cand)
        for qt in QTYPES:
            # Proactive: scope only, no candidate list.
            emit(dealt[("proactive", qt, "")][c.capture_id][0], {}, None)
        if c.is_campaign:
            # Incident: question type i uses anchor types i+r and i+r+1 (counting in threes), with r seeded
            # per capture. Each anchor type then appears exactly twice in the 6 incident queries.
            r = rng.randrange(3)
            for i, qt in enumerate(QTYPES):
                for at in (ANCHOR_TYPES[(i + r) % 3], ANCHOR_TYPES[(i + r + 1) % 3]):
                    w = dealt[("incident", qt, at)][c.capture_id][0]
                    emit(w, {"anchor": c.anchors[at]}, None, at)
    return queries, gold
