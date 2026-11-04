"""Workstream C: keyword baseline (D18, adopted 2026-11-03).

TF-IDF match of capture text against ATT&CK technique profiles (name plus description). Ported from
notebooks/trial/step5_keyword_baseline.py with the same tokenizer, weighting and tie-breaking, so the
trial number and the full-study number come from one method. The baseline never reads the query text:
advisory queries rank their candidate list, proactive and incident queries rank every profiled
technique. Standard library only.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Iterable, Mapping, Sequence

STOP = set("""a about above after again against all also an and any are as at be because been before being
below between both but by can could did do does doing down during each few for from further had has have
having here how if in into is it its itself may might more most no nor not of off on once only or other
our out over own same should so some such than that the their them then there these they this those
through to too under until up upon use used uses using very was were what when where which while who
whom why will with within would you your""".split())

WHOLE, BEST = "whole capture", "best event"


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z][a-z0-9_]{2,}", text.lower()) if t not in STOP]


def event_text(event: Mapping) -> str:
    """Every field value of one event, joined (as in the trial). Nested values are stringified."""
    return " ".join(str(v) for v in event.values())


def load_attack(path: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Active Windows techniques {id: profile text}, and revoked id -> replacement id."""
    bundle = json.loads(Path(path).read_text(encoding="utf-8"))
    by_stix, profiles, revoked = {}, {}, {}
    for o in bundle["objects"]:
        if o.get("type") != "attack-pattern":
            continue
        tid = next(r["external_id"] for r in o["external_references"] if r.get("source_name") == "mitre-attack")
        by_stix[o["id"]] = tid
        if o.get("revoked") or o.get("x_mitre_deprecated") or "Windows" not in o.get("x_mitre_platforms", []):
            continue
        desc = re.sub(r"\(Citation:[^)]*\)", " ", o.get("description", ""))
        desc = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", desc)  # markdown links: keep the link text
        profiles[tid] = f"{o['name']}. {desc}"
    for o in bundle["objects"]:
        if o.get("type") == "relationship" and o.get("relationship_type") == "revoked-by":
            if o["source_ref"] in by_stix and o["target_ref"] in by_stix:
                revoked[by_stix[o["source_ref"]]] = by_stix[o["target_ref"]]
    return profiles, revoked


class KeywordIndex:
    """TF-IDF profiles of the techniques; IDF fitted on the profiles only (terms outside it drop out)."""

    def __init__(self, profiles: Mapping[str, str]):
        self.ids = sorted(profiles)
        toks = [tokens(profiles[t]) for t in self.ids]
        df = Counter(t for ts in toks for t in set(ts))
        n = len(self.ids)
        self.idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}
        self.vecs = [self._vec(Counter(ts)) for ts in toks]
        self.inverted: dict[str, list[tuple[int, float]]] = {}
        for i, v in enumerate(self.vecs):
            for t, w in v.items():
                self.inverted.setdefault(t, []).append((i, w))

    def _vec(self, tf: Counter) -> dict[str, float]:
        """Sublinear term frequency times IDF, L2-normalised."""
        v = {t: (1 + math.log(c)) * self.idf[t] for t, c in tf.items() if t in self.idf and c > 0}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def _cosines(self, v: Mapping[str, float]) -> list[float]:
        s = [0.0] * len(self.ids)
        for t, x in v.items():
            for i, w in self.inverted.get(t, ()):
                s[i] += x * w
        return s

    def score_capture(self, events: Iterable[Mapping]) -> dict[str, dict[str, float]]:
        """{variant: {technique: score}} for the whole capture and for its best single event.

        Identical in-vocabulary event term counts give identical scores, so they are scored once.
        """
        whole: Counter = Counter()
        seen: set[frozenset] = set()
        best = [0.0] * len(self.ids)
        for e in events:
            tf = Counter(t for t in tokens(event_text(e)) if t in self.idf)
            whole.update(tf)
            key = frozenset(tf.items())
            if key in seen:
                continue
            seen.add(key)
            for i, s in enumerate(self._cosines(self._vec(tf))):
                if s > best[i]:
                    best[i] = s
        whole_s = self._cosines(self._vec(whole))
        return {WHOLE: dict(zip(self.ids, whole_s)), BEST: dict(zip(self.ids, best))}


def predict(scores: Mapping[str, float], pool: Sequence[str], k: int) -> list[str]:
    """Top k of pool by score, ties broken by technique ID. Unprofiled IDs score 0."""
    return sorted(pool, key=lambda t: (-scores.get(t, 0.0), t))[:k]
