"""Keyword baseline: the comparison system that uses no language model (proposal Section 4, decision D18).

What it does. For one capture, it scores every ATT&CK technique by how closely the words in the capture's
log events match the words in the technique's name and description, and it returns the best-scoring
techniques. The matching method is TF-IDF with cosine similarity, explained at `KeywordIndex` below.

Why it exists. It shows what word matching alone achieves, so the two model conditions (no-retrieval and
RAG) have a reference point. Its design was fixed before any full run (D18, adopted 2026-11-03).

Rules that come from the study design:
- The baseline never reads the query text. On advisory queries it ranks only the query's candidate list.
  On proactive and incident queries it ranks every profiled technique (D18 item 3, D23).
- It profiles the ATT&CK techniques that are active and apply to Windows, at the pinned ATT&CK version
  (mitre/cti commit 8543c5b).
- The code is ported from the trial script (notebooks/trial/step5_keyword_baseline.py) with the same word
  splitting, weighting and tie-breaking, so the trial number and the full-study number come from one method.

Used by scripts/run_keyword_baseline.py, which also does the scoring. Standard library only.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Iterable, Mapping, Sequence

# Common English words that carry no meaning for matching. They are removed from the technique
# profiles and from the event text alike.
STOP = set("""a about above after again against all also an and any are as at be because been before being
below between both but by can could did do does doing down during each few for from further had has have
having here how if in into is it its itself may might more most no nor not of off on once only or other
our out over own same should so some such than that the their them then there these they this those
through to too under until up upon use used uses using very was were what when where which while who
whom why will with within would you your""".split())

# The two ways of scoring a capture (D18 item 4).
# 'whole capture' pools the words of all events into one text. It is the headline setting.
# 'best event' scores each event on its own and keeps, per technique, the highest score any event
# reached. It is reported as a sensitivity row.
WHOLE, BEST = "whole capture", "best event"


def tokens(text: str) -> list[str]:
    """Split text into lower-case words for matching.

    A word starts with a letter and has at least three characters (letters, digits or underscore).
    Stop words are dropped."""
    return [t for t in re.findall(r"[a-z][a-z0-9_]{2,}", text.lower()) if t not in STOP]


def event_text(event: Mapping) -> str:
    """The text of one log event: every field value joined by spaces, as in the trial.

    Field names are left out. A nested value is converted to its text form."""
    return " ".join(str(v) for v in event.values())


def load_attack(path: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Read the ATT&CK file and return two things.

    1. profiles: technique ID -> the text the baseline matches against (the technique's name, then its
       description). Only techniques that are active (not revoked, not deprecated) and list Windows as a
       platform are kept.
    2. revoked: revoked technique ID -> the ID that replaced it (ATT&CK "revoked-by" links, see D32).

    `path` is the ATT&CK STIX bundle at the pinned commit (enterprise-attack.json).
    """
    bundle = json.loads(Path(path).read_text(encoding="utf-8"))
    # by_stix: ATT&CK's internal object ID -> technique ID, needed to read the revoked-by links.
    by_stix, profiles, revoked = {}, {}, {}
    # First pass: the techniques. ATT&CK calls a technique an "attack-pattern".
    for o in bundle["objects"]:
        if o.get("type") != "attack-pattern":
            continue
        # The technique ID (for example T1003.001) is stored among the external references.
        tid = next(r["external_id"] for r in o["external_references"] if r.get("source_name") == "mitre-attack")
        by_stix[o["id"]] = tid
        # Skip techniques that are revoked, deprecated or not for Windows. Their ID was recorded above,
        # so a revoked-by link that involves them can still be resolved.
        if o.get("revoked") or o.get("x_mitre_deprecated") or "Windows" not in o.get("x_mitre_platforms", []):
            continue
        # Clean the description: remove citation markers.
        desc = re.sub(r"\(Citation:[^)]*\)", " ", o.get("description", ""))
        desc = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", desc)  # markdown links: keep the link text
        profiles[tid] = f"{o['name']}. {desc}"
    # Second pass: which revoked ID was replaced by which current ID.
    for o in bundle["objects"]:
        if o.get("type") == "relationship" and o.get("relationship_type") == "revoked-by":
            if o["source_ref"] in by_stix and o["target_ref"] in by_stix:
                revoked[by_stix[o["source_ref"]]] = by_stix[o["target_ref"]]
    return profiles, revoked


class KeywordIndex:
    """The technique profiles in a form that can be compared with event text.

    Method (TF-IDF with cosine similarity):
    - Every text becomes a list of weighted words. A word weighs more the more often it occurs in the text
      (term frequency, dampened by a logarithm) and the fewer technique profiles contain it (inverse
      document frequency, IDF). Rare, specific words therefore count more than common ones.
    - Two texts are compared by cosine similarity: 1 means the same mix of weighted words, 0 means no
      shared words.
    - IDF is computed from the technique profiles only. A word that occurs in no profile is ignored in the
      event text, so the logs cannot influence the weights (D18 item 1).
    """

    def __init__(self, profiles: Mapping[str, str]):
        # Technique IDs in a fixed, sorted order. Position i below always refers to self.ids[i].
        self.ids = sorted(profiles)
        # The words of each profile.
        toks = [tokens(profiles[t]) for t in self.ids]
        # df: the number of profiles each word occurs in.
        df = Counter(t for ts in toks for t in set(ts))
        n = len(self.ids)
        # Smoothed IDF, the same formula as the trial script.
        self.idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}
        # One weighted word vector per technique.
        self.vecs = [self._vec(Counter(ts)) for ts in toks]
        # Inverted index: word -> the techniques whose profile contains it, with the word's weight there.
        # A text can then be compared with all techniques by looking up only the words it contains.
        self.inverted: dict[str, list[tuple[int, float]]] = {}
        for i, v in enumerate(self.vecs):
            for t, w in v.items():
                self.inverted.setdefault(t, []).append((i, w))

    def _vec(self, tf: Counter) -> dict[str, float]:
        """Turn word counts into a weighted vector of length 1.

        Each word's weight is (1 + ln(count)) x IDF. The vector is then scaled to length 1, which makes
        the later sum of products a cosine similarity. Words without an IDF are dropped.
        """
        v = {t: (1 + math.log(c)) * self.idf[t] for t, c in tf.items() if t in self.idf and c > 0}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def _cosines(self, v: Mapping[str, float]) -> list[float]:
        """Cosine similarity between one text vector and every technique profile, in the order of self.ids."""
        s = [0.0] * len(self.ids)
        for t, x in v.items():
            for i, w in self.inverted.get(t, ()):
                s[i] += x * w
        return s

    def score_capture(self, events: Iterable[Mapping]) -> dict[str, dict[str, float]]:
        """Score every technique for one capture, in both variants.

        Returns {variant: {technique ID: score}} for 'whole capture' and 'best event'.
        `events` are the capture's cleaned events, the same events the RAG condition indexes (D18 item 2).

        Speed-up with no effect on the result: events whose counted words are identical get identical
        scores, so each distinct set of word counts is scored once.
        """
        whole: Counter = Counter()
        seen: set[frozenset] = set()
        best = [0.0] * len(self.ids)
        for e in events:
            # Count only the words that occur in some technique profile.
            tf = Counter(t for t in tokens(event_text(e)) if t in self.idf)
            # Whole-capture variant: add this event's words to the capture's total.
            whole.update(tf)
            # Best-event variant: skip an event whose word counts were already scored.
            key = frozenset(tf.items())
            if key in seen:
                continue
            seen.add(key)
            # Keep, per technique, the highest score that any single event reached.
            for i, s in enumerate(self._cosines(self._vec(tf))):
                if s > best[i]:
                    best[i] = s
        whole_s = self._cosines(self._vec(whole))
        return {WHOLE: dict(zip(self.ids, whole_s)), BEST: dict(zip(self.ids, best))}


def predict(scores: Mapping[str, float], pool: Sequence[str], k: int) -> list[str]:
    """The baseline's answer for one query: the k best-scoring techniques from `pool`.

    `pool` is the candidate list on advisory queries and all profiled techniques otherwise. Equal scores
    are ordered by technique ID, so the answer is deterministic. An ID without a profile scores 0.
    """
    return sorted(pool, key=lambda t: (-scores.get(t, 0.0), t))[:k]
