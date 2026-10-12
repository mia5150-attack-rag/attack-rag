"""Workstream C: build the evaluation query set from the frozen wording pool (D30 to D32).

Pure functions over plain data, so they can be tested without capture files. The script
scripts/build_queries.py loads the inputs, extracts per-capture scope from the raw logs, and
writes two files that are kept apart on purpose:

  data/eval/queries/<version>_queries.jsonl   what the systems are asked (no answers)
  data/labels/otrf/<version>_query_gold.jsonl  what each query is scored against (eval only)

Design (decided 2026-10-11 and 2026-10-12):
- Single-technique captures: 3 advisory and 3 proactive queries, one per question type.
- LSASS campaigns: the same, plus 6 incident queries, two per question type, with each anchor
  type (user, process, time) used twice.
- Wordings are dealt from a seeded shuffle of each cell, round-robin across captures, so every
  wording is used about equally.
- Advisory candidates: the capture's true labels that are in the decoy pool or are parent-only
  labels, plus 2 to 5 decoys from the capture's eligible decoys, at least one same-family
  near-miss when one is eligible, in seeded random order.
- Gold: published labels only (main key, D24) and labels plus the decoy check's "present"
  techniques (second key). Match levels (D2) and aggregation (D3) are applied at scoring time.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

QTYPES = ("identification", "timeline", "remediation")
ANCHOR_TYPES = ("user", "process", "time")

# Function words ignored by the event-word overlap filter: they say nothing about any event.
STOP = frozenset("""a an the of to in on for and or by with from as at is are be been was were this that these those
it its into via any all each other their there than then also such not no one two more most some only if so what
which when where who how whether we our us you your me my i do did does can could should would will may might
just about after before around up down out over under again further once here both few own same too very has have
had having being""".split())
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_WORD = re.compile(r"[a-z0-9]+")


def parent(technique_id: str) -> str:
    return technique_id.split(".")[0]


@dataclass(frozen=True)
class Wording:
    wording_id: str
    use: str            # advisory, proactive, incident
    qtype: str
    anchor_type: str    # "" except for incident
    text: str
    length: str


@dataclass(frozen=True)
class CaptureInputs:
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
    """Deal wordings round-robin from a seeded shuffle so usage is even across captures.

    Consecutive picks for one capture never repeat a wording while the cell has enough wordings.
    """
    if not wordings:
        raise ValueError("no wordings in this cell")
    order = list(wordings)
    random.Random(seed).shuffle(order)
    out: dict[str, list[Wording]] = {}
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
    """Pick decoys: at least one same-family near-miss when available, the rest at random.

    A decoy that is a sub-technique of a parent-only true label is never offered, since naming it
    could be a correct, more specific answer.
    """
    true_ids = set(true_ids)
    parent_only = {t for t in true_ids if "." not in t}
    pool = [t for t in eligible if t not in true_ids and parent(t) not in parent_only]
    if len(pool) < k_min:
        raise ValueError("too few eligible decoys")
    k = min(rng.randint(k_min, k_max), len(pool))
    true_fams = {family_of.get(t) for t in true_ids} - {None}
    near = [t for t in pool if family_of.get(t) in true_fams]
    picks: list[str] = []
    if near:
        picks.append(rng.choice(near))
    rest = [t for t in pool if t not in picks]
    picks += rng.sample(rest, k - len(picks))
    return picks


def advisory_true(labels: Iterable[str], pool_ids: set[str]) -> list[str]:
    """True candidates: labels in the decoy pool, or parent-only labels (observable families)."""
    return sorted(t for t in labels if t in pool_ids or ("." not in t and any(parent(p) == t for p in pool_ids)))


def render(text: str, values: Mapping[str, str]) -> str:
    out = text
    for key, val in values.items():
        out = out.replace("{" + key + "}", val)
    if "{" in out:
        raise ValueError(f"unfilled placeholder in: {out}")
    return out


def words(text: str) -> set[str]:
    """Lower-case alphanumeric tokens; camelCase is split first, so 'TargetImage' gives target, image."""
    return set(_WORD.findall(_CAMEL.sub(" ", text).lower()))


def event_words(event: Any) -> set[str]:
    """Tokens of every field name and value of one event, recursively."""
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
    """Words of a wording that the overlap filter checks: no function words, no short tokens."""
    return {w for w in words(text) if len(w) >= min_len and w not in STOP}


def event_overlap(text: str, slot_text: str, word_events: Mapping[str, int], n_events: int,
                  min_len: int = 3) -> list[tuple[str, int, float]]:
    """Query words that occur in the capture's events (QUERY_METHOD.md section 8).

    Words that come from the filled slots (host, time window, log sources, anchor, candidate
    list) are exempt: they overlap by design. Returns (word, events containing it, fraction of
    the capture's events), sorted by word.
    """
    if n_events <= 0:
        raise ValueError("capture has no events")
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
    by_id = {c.capture_id: c for c in captures}
    missing = [cid for cid in sample_ids if cid not in by_id]
    if missing:
        raise ValueError(f"sample captures not in the selection: {missing}")
    cell: dict[tuple[str, str, str], Wording] = {}
    for w in wordings:
        key = (w.use, w.qtype, w.anchor_type)
        if key in cell:
            raise ValueError(f"two check-set wordings for {key}")
        cell[key] = w
    main_adv = {(q["capture_id"], q["qtype"]): q for q in main_queries if q["use"] == "advisory"}

    order = sorted(sample_ids)
    random.Random(seed).shuffle(order)
    camp = [cid for cid in order if by_id[cid].is_campaign]
    queries, gold = [], []
    for i, cid in enumerate(order):
        c = by_id[cid]
        jobs = [(cell[("advisory", QTYPES[i % 3], "")], ""),
                (cell[("proactive", QTYPES[(i + 1) % 3], "")], "")]
        if c.is_campaign:
            r = camp.index(cid) % 3
            jobs += [(cell[("incident", qt, ANCHOR_TYPES[(k + r) % 3])], ANCHOR_TYPES[(k + r) % 3])
                     for k, qt in enumerate(QTYPES)]
        for n, (w, at) in enumerate(jobs, 1):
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
    """Return (queries, gold): lists of dicts, one entry per (query, capture)."""
    queries, gold = [], []
    cells: dict[tuple[str, str, str], list[Wording]] = {}
    for w in wordings:
        cells.setdefault((w.use, w.qtype, w.anchor_type), []).append(w)
    ids = [c.capture_id for c in captures]
    camp = [c.capture_id for c in captures if c.is_campaign]
    dealt: dict[tuple, dict[str, list[Wording]]] = {}
    for qi, qt in enumerate(QTYPES):
        for ui, use in enumerate(("advisory", "proactive")):
            dealt[(use, qt, "")] = deal_wordings(cells[(use, qt, "")], ids, 1, seed + 100 * ui + qi)
        for ai, at in enumerate(ANCHOR_TYPES):
            dealt[("incident", qt, at)] = deal_wordings(cells[("incident", qt, at)], camp, 1,
                                                        seed + 1000 + 10 * qi + ai)

    for c in captures:
        rng = random.Random(f"{seed}:{c.capture_id}")
        base = dict(c.scope)
        n = 0

        def emit(w: Wording, extra: Mapping[str, str], cand: list[str] | None, anchor_type: str = ""):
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
            w = dealt[("advisory", qt, "")][c.capture_id][0]
            true_ids = advisory_true(c.labels, pool_ids)
            cand = true_ids + choose_decoys(true_ids, c.eligible_decoys, family_of, rng)
            rng.shuffle(cand)
            listing = ", ".join(f"{t} ({names[t]})" for t in cand)
            emit(w, {"candidates": listing}, cand)
        for qt in QTYPES:
            emit(dealt[("proactive", qt, "")][c.capture_id][0], {}, None)
        if c.is_campaign:
            # Question type i uses anchor types i+r and i+r+1 (mod 3), r seeded per capture:
            # each anchor type appears exactly twice across the 6 incident queries.
            r = rng.randrange(3)
            for i, qt in enumerate(QTYPES):
                for at in (ANCHOR_TYPES[(i + r) % 3], ANCHOR_TYPES[(i + r + 1) % 3]):
                    w = dealt[("incident", qt, at)][c.capture_id][0]
                    emit(w, {"anchor": c.anchors[at]}, None, at)
    return queries, gold
