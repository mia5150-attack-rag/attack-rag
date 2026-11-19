"""Adding events of the same process to the evidence. Experimental: not used by the reported systems.

Where it fits. Windows logs give each process a unique identifier (ProcessGuid). Events of one process are
spread through a capture, and dense retrieval may find only some of them. This module was written to test,
on the development captures, whether adding other events that share a process identifier with the top-ranked
events helps (experiment E2 in docs/RETRIEVAL_IMPROVEMENT_LOG.md). The log records that it should not be
adopted globally.

It never consults labels.
Terms are defined in docs/GLOSSARY.md.
"""
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import zip_longest
from uuid import UUID

from ..schemas import LogChunk
from .context_expansion import parent_event_id, sibling_candidates

# The event fields that hold the identifier of the process that produced or started the event.
GUID_FIELDS = ("ProcessGuid", "ProcessGUID", "SourceProcessGUID", "SourceProcessGuid")


@dataclass(frozen=True)
class ProcessLink:
    """For one event: its capture, its host and the process identifiers it carries."""
    capture_id: str
    host: str
    guids: frozenset[str]


def normalize_guid(value):
    """A process identifier in one standard form, or None when the value is missing, malformed or all zeros."""
    if not isinstance(value, str):
        return None
    try:
        guid = UUID(value.strip().strip("{}"))
        return str(guid) if guid.int else None
    except ValueError:
        return None


def build_process_links(records: Iterable[Mapping], capture_id: str) -> dict[str, ProcessLink]:
    """Build the lookup from event ID to its process identifiers, for one capture.

    Only the owner and source process identifiers are used. Process numbers (PIDs) and times are not used as
    a fallback, because PIDs are reused and some timestamps are unresolved, so they are not safe ways to
    join events. The target process identifier is left out, so that a commonly accessed process does not
    link a large number of unrelated events.
    """
    links = {}
    for record in records:
        # Every record must belong to the capture being indexed.
        if record["capture_id"] != capture_id:
            raise ValueError("Out-of-scope capture in process lookup")
        # An event without a host cannot be linked.
        host = record["canonical"].get("host")
        if not isinstance(host, str) or not host.strip():
            continue
        # Collect the event's process identifiers, in standard form.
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
    """Reorder retrieved chunks so the top events come with events of the same process.

    The result lists the first `seed_count` retrieved chunks (the seeds), then up to `max_related_events`
    other events that share a host and a process identifier with a seed's event, then the sibling parts of
    the seeds, then the remaining retrieved chunks.

    Only one step from the seeds is taken: related events do not pull in further events. Order depends on
    the seeds' rank and on event IDs, never on labels or event types. The parts of the related events are
    interleaved, so one long event cannot fill every place.
    """
    if max_related_events < 1:
        raise ValueError("max_related_events must be positive")
    # Start from the sibling ordering (seeds, their parts, the rest).
    base = sibling_candidates(ranked, siblings, seed_count)
    if not base:
        return []
    capture = base[0].capture_id
    # The events the seeds belong to, in rank order, each once.
    seed_parents = list(dict.fromkeys(parent_event_id(c.chunk_id) for c in ranked[:seed_count]))
    selected = []
    # For each seed event, pick other events on the same host that share a process identifier, up to the
    # limit.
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
    # Fetch the parts of each related event and check that they belong to it and to this capture.
    groups = []
    for parent in selected:
        group = sorted(siblings.get(parent, ()), key=lambda c: c.chunk_id)
        for chunk in group:
            chunk.validate()
            if (parent_event_id(chunk.chunk_id) != parent or chunk.capture_id != capture
                    or chunk.metadata.get("capture_id") != capture):
                raise ValueError("Invalid related-event chunk or capture")
        groups.append(group)
    # Interleave: the first part of every related event, then the second parts, and so on.
    related = [c for level in zip_longest(*groups) for c in level if c is not None]
    # Final order: seeds, related events, then the sibling ordering. Repeats keep their first position.
    unique = {}
    for chunk in [*ranked[:seed_count], *related, *base]:
        if chunk.chunk_id in unique and unique[chunk.chunk_id] != chunk:
            raise ValueError("Conflicting related chunk text")
        unique.setdefault(chunk.chunk_id, chunk)
    return list(unique.values())
