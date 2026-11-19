"""Answer resolution: from what the model wrote to the set of technique IDs that is scored (D8).

Where it fits. The metric compares sets of technique IDs (proposal Section 4, Table 1). A model answer is
text, so one rule decides which IDs it contains. That rule is applied here, at scoring time, identically for
every condition.

Scoring side only. The generation pipeline extracts (ID, name) pairs from the model's text; this module
turns the pairs into the final set of ATT&CK technique IDs that the scorer compares with the labels.
It reads no labels, no queries and no prompts, and it treats every condition the same way (D7, D12).

Rule, applied to each item in order:
1. If the ID has the form T1234 or T1234.567, apply the revoked-ID mapping (D32), then keep it if it is on
   the catalogue (active Windows techniques at mitre/cti 8543c5b, the same list as the keyword baseline, D18).
2. Otherwise, if name_fallback is on, accept an exact match of the normalised technique name: the full
   "Parent: Sub" form, or a bare name when exactly one catalogue technique has it.
3. Otherwise drop the item and count it. A bare name shared by several techniques is dropped as ambiguous.
When a kept ID and a resolvable name point to unrelated techniques, the ID is kept and the mismatch is counted.
Duplicates collapse. An answer with no valid item scores as an empty set. For advisory queries, IDs outside
the candidate list are ignored and counted (D23).

Only the normalisation in `norm` is applied to names. There is no fuzzy matching, by design (D8).
Standard library only.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Collection, Iterable, Mapping, Sequence

from .metrics import parent

# The form of a technique ID: T and four digits, optionally a dot and three digits.
ID_FORM = re.compile(r"^T\d{4}(\.\d{3})?$")
# Characters stripped from both ends of an ID or a name (spaces, punctuation, markup).
_EDGE = " \t\r\n.,;:*`'\"“”‘’()[]"

# How each answer item was resolved. The path is recorded per item, so the counts reported under D8 can be
# checked.
BY_ID, BY_ID_MAPPED, BY_NAME_FULL, BY_NAME_BARE = "id", "id_mapped", "name_full", "name_bare"
DROPPED, DROPPED_AMBIGUOUS = "dropped", "dropped_ambiguous"


def norm(name: str) -> str:
    """Put a technique name in one comparable form: standard Unicode form, lower case, single spaces, no
    surrounding punctuation or markup, and one space after a colon.
    """
    s = unicodedata.normalize("NFKC", name).casefold()
    s = re.sub(r"\s+", " ", s).strip(_EDGE)
    return re.sub(r"\s*:\s*", ": ", s)


def clean_id(raw: str | None) -> str | None:
    """Upper-case and trim an ID. Returns None when it is not of the form T1234 or T1234.567."""
    if not isinstance(raw, str):
        return None
    s = raw.strip(_EDGE).upper()
    return s if ID_FORM.match(s) else None


def related(a: str, b: str) -> bool:
    """Same technique, or one is the parent of the other (a parent-only label covers its sub-techniques, D2)."""
    return a == b or a == parent(b) or b == parent(a)


@dataclass(frozen=True)
class Catalogue:
    """Active technique IDs with their names, plus the revoked-ID mapping.

    names: id -> the technique's own name (a sub-technique's name without its parent).
    full_names: id -> "Parent: Sub" for sub-techniques, the plain name for parents.
    revoked: revoked id -> replacement id (the "revoked-by" relationships).
    """
    names: Mapping[str, str]
    full_names: Mapping[str, str]
    revoked: Mapping[str, str]
    by_full: Mapping[str, str] = field(init=False, repr=False)
    by_bare: Mapping[str, tuple[str, ...]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        full: dict[str, str] = {}
        bare: dict[str, list[str]] = {}
        # Build the two name lookups. A full name maps to one ID. A bare name can belong to several
        # techniques.
        for tid in sorted(self.names):
            full.setdefault(norm(self.full_names[tid]), tid)
            bare.setdefault(norm(self.names[tid]), []).append(tid)
        object.__setattr__(self, "by_full", full)
        object.__setattr__(self, "by_bare", {k: tuple(v) for k, v in bare.items()})

    def follow_revoked(self, tid: str) -> tuple[str, bool]:
        """Apply the revoked-ID mapping, following chains. Returns (id, whether it was mapped)."""
        # Follow the chain of replacements, stopping if it would loop.
        seen, mapped = {tid}, False
        while tid in self.revoked and self.revoked[tid] not in seen:
            tid = self.revoked[tid]
            seen.add(tid)
            mapped = True
        return tid, mapped

    def lookup_name(self, name: str) -> tuple[str | None, str]:
        """Exact normalised-name lookup. Returns (id or None, path)."""
        n = norm(name)
        # First the full "Parent: Sub" form, then the bare name if exactly one technique has it.
        if n in self.by_full:
            return self.by_full[n], BY_NAME_FULL
        ids = self.by_bare.get(n, ())
        if len(ids) == 1:
            return ids[0], BY_NAME_BARE
        return None, (DROPPED_AMBIGUOUS if len(ids) > 1 else DROPPED)


def load_catalogue(path: Path) -> Catalogue:
    """Build the catalogue from the STIX bundle at mitre/cti 8543c5b.

    Same inclusion rule as baseline.keyword.load_attack: attack-patterns that are not revoked or
    deprecated and list Windows among their platforms. Names of parents that fall outside that rule are
    still used to build "Parent: Sub" names.
    """
    bundle = json.loads(Path(path).read_text(encoding="utf-8"))
    by_stix: dict[str, str] = {}
    all_names: dict[str, str] = {}
    active: dict[str, str] = {}
    # First pass: all techniques, and among them the active Windows ones.
    for o in bundle["objects"]:
        if o.get("type") != "attack-pattern":
            continue
        tid = next(r["external_id"] for r in o["external_references"] if r.get("source_name") == "mitre-attack")
        by_stix[o["id"]] = tid
        all_names.setdefault(tid, o["name"])
        if o.get("revoked") or o.get("x_mitre_deprecated") or "Windows" not in o.get("x_mitre_platforms", []):
            continue
        active[tid] = o["name"]
    # Second pass: the revoked-by links.
    revoked: dict[str, str] = {}
    for o in bundle["objects"]:
        if o.get("type") == "relationship" and o.get("relationship_type") == "revoked-by":
            if o["source_ref"] in by_stix and o["target_ref"] in by_stix:
                revoked[by_stix[o["source_ref"]]] = by_stix[o["target_ref"]]
    # Full names: a sub-technique is named "Parent: Sub", a parent technique by its own name.
    full = {}
    for tid, name in active.items():
        p = parent(tid)
        full[tid] = f"{all_names.get(p, p)}: {name}" if p != tid else name
    return Catalogue(names=active, full_names=full, revoked=revoked)


@dataclass
class ItemResult:
    """What happened to one answer item: what the model wrote, the ID it resolved to (if any), by which path,
    and two flags.
    """
    raw_id: str | None
    raw_name: str | None
    final_id: str | None
    path: str
    mismatch: bool = False
    off_list: bool = False


@dataclass
class ResolvedAnswer:
    """The final ID set for one answer, with the counts D8 asks to report per condition.

    kept_by_id includes the items whose ID came through the revoked-ID mapping (mapped_from_revoked is a subset).
    Counts are per item, before duplicates collapse and before the advisory filter. off_list counts items
    resolved to an ID outside the candidate list; those items are left out of ids.
    """
    ids: list[str]
    items: list[ItemResult]
    kept_by_id: int = 0
    mapped_from_revoked: int = 0
    recovered_by_name: int = 0
    dropped: int = 0
    dropped_ambiguous: int = 0  # subset of dropped
    mismatched: int = 0
    off_list: int = 0
    duplicates: int = 0

    def counts(self) -> dict[str, int]:
        return {k: getattr(self, k) for k in (
            "kept_by_id", "mapped_from_revoked", "recovered_by_name", "dropped", "dropped_ambiguous",
            "mismatched", "off_list", "duplicates")}


def resolve_answer(
    items: Iterable[tuple[str | None, str | None]],
    catalogue: Catalogue,
    candidates: Collection[str] | None = None,
    name_fallback: bool = True,
) -> ResolvedAnswer:
    """Turn parsed (ID, name) pairs into the final ID set.

    candidates: the advisory candidate list (D23). IDs not equal to, or parent-related to, a candidate are
        ignored and counted. This relation follows D2 (a parent-only label covers its sub-techniques); align
        it with the advisory scorer when that is written. None means no filter (proactive, incident).
    name_fallback: False gives the IDs-only sensitivity row (D8).
    """
    # Each item is resolved on its own, in the order the model wrote them.
    res = ResolvedAnswer(ids=[], items=[])
    seen: set[str] = set()
    cand = list(candidates) if candidates is not None else None
    for raw_id, raw_name in items:
        name = raw_name if isinstance(raw_name, str) and raw_name.strip() else None
        tid, path = None, DROPPED
        # Rule 1. A well-formed ID that is on the list, after following any revoked-by mapping, is kept.
        cid = clean_id(raw_id)
        if cid is not None:
            mapped_id, mapped = catalogue.follow_revoked(cid)
            if mapped_id in catalogue.names:
                tid, path = mapped_id, (BY_ID_MAPPED if mapped else BY_ID)
        # Rule 2. The name is looked up when the ID failed (the fallback), and also when the ID succeeded,
        # to detect a mismatch.
        name_id = None
        if name is not None and (tid is not None or name_fallback):
            name_id, name_path = catalogue.lookup_name(name)
            if tid is None:
                if name_id is not None:
                    tid, path = name_id, name_path
                else:
                    path = name_path
        # Record the outcome and update the counts reported under D8.
        item = ItemResult(raw_id=raw_id, raw_name=raw_name, final_id=tid, path=path)
        if path in (BY_ID, BY_ID_MAPPED):
            res.kept_by_id += 1
            if path == BY_ID_MAPPED:
                res.mapped_from_revoked += 1
            if name_id is not None and not related(tid, name_id):
                item.mismatch = True
                res.mismatched += 1
        elif path in (BY_NAME_FULL, BY_NAME_BARE):
            res.recovered_by_name += 1
        else:
            res.dropped += 1
            if path == DROPPED_AMBIGUOUS:
                res.dropped_ambiguous += 1
        # Advisory queries: an ID outside the candidate list is ignored and counted (D23). Repeats collapse.
        if tid is not None:
            if cand is not None and not any(related(tid, c) for c in cand):
                item.off_list = True
                res.off_list += 1
            elif tid in seen:
                res.duplicates += 1
            else:
                seen.add(tid)
                res.ids.append(tid)
        res.items.append(item)
    return res
