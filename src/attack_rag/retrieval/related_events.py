"""Experimental one-hop owner/source ProcessGuid lookup; never consults labels."""
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import zip_longest
from uuid import UUID

from ..schemas import LogChunk
from .context_expansion import parent_event_id, sibling_candidates

GUID_FIELDS = ("ProcessGuid", "ProcessGUID", "SourceProcessGUID", "SourceProcessGuid")


@dataclass(frozen=True)
class ProcessLink:
    capture_id: str
    host: str
    guids: frozenset[str]


def normalize_guid(value):
    if not isinstance(value, str):
        return None
    try:
        guid = UUID(value.strip().strip("{}"))
        return str(guid) if guid.int else None
    except ValueError:
        return None


def build_process_links(records: Iterable[Mapping], capture_id: str) -> dict[str, ProcessLink]:
    """Auxiliary lookup only. Ignore PID, target/parent GUID, time and provenance.

    No PID/time fallback: reused PIDs and unresolved timestamps are not safe joins.
    TargetProcessGUID is excluded to avoid expanding through a commonly accessed target.
    """
    links = {}
    for record in records:
        if record["capture_id"] != capture_id:
            raise ValueError("Out-of-scope capture in process lookup")
        host = record["canonical"].get("host")
        if not isinstance(host, str) or not host.strip():
            continue
        guids = frozenset(guid for key in GUID_FIELDS
                          if (guid := normalize_guid(record["event"].get(key))))
        if guids:
            key = f"event:{record['event_key']}"
            link = ProcessLink(capture_id, host.strip().casefold(), guids)
            if key in links and links[key] != link:
                raise ValueError("Conflicting process links for one event")
            links[key] = link
    return links


def related_candidates(ranked: Sequence[LogChunk], siblings: Mapping[str, Sequence[LogChunk]],
                       links: Mapping[str, ProcessLink], seed_count=5, max_related_events=8):
    """Seeds -> other linked events -> seed siblings -> dense tail.

    One hop from initial seeds only; at most eight other events across the query.
    Parent rank then opaque event ID determines order, never labels/event type.
    Parts of selected related events are interleaved to avoid letting the first
    long event consume every slot. No field-guided selection or semantic scores.
    """
    if max_related_events < 1:
        raise ValueError("max_related_events must be positive")
    base = sibling_candidates(ranked, siblings, seed_count)
    if not base:
        return []
    capture = base[0].capture_id
    seed_parents = list(dict.fromkeys(parent_event_id(c.chunk_id) for c in ranked[:seed_count]))
    selected = []
    for parent in seed_parents:
        seed = links.get(parent)
        if seed is None:
            continue
        if seed.capture_id != capture:
            raise ValueError("Out-of-scope seed link")
        for key, link in sorted(links.items()):
            if key in seed_parents or key in selected:
                continue
            if link.capture_id != capture or link.host != seed.host or not (link.guids & seed.guids):
                continue
            selected.append(key)
            if len(selected) == max_related_events:
                break
        if len(selected) == max_related_events:
            break
    groups = []
    for parent in selected:
        group = sorted(siblings.get(parent, ()), key=lambda c: c.chunk_id)
        for chunk in group:
            chunk.validate()
            if (parent_event_id(chunk.chunk_id) != parent or chunk.capture_id != capture
                    or chunk.metadata.get("capture_id") != capture):
                raise ValueError("Invalid related-event chunk or capture")
        groups.append(group)
    related = [c for level in zip_longest(*groups) for c in level if c is not None]
    unique = {}
    for chunk in [*ranked[:seed_count], *related, *base]:
        if chunk.chunk_id in unique and unique[chunk.chunk_id] != chunk:
            raise ValueError("Conflicting related chunk text")
        unique.setdefault(chunk.chunk_id, chunk)
    return list(unique.values())
