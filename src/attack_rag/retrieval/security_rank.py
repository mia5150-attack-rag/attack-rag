"""Experimental evidence-richness reranking, not maliciousness classification.

No gold labels, technique names, candidate IDs, capture-specific rules or training.
Only reorders the existing dense pool; original hit objects/scores are retained.
"""
from __future__ import annotations

import re
from typing import Sequence

from ..schemas import RetrievedChunk


def evidence_features(text: str) -> dict[str, bool]:
    fields: dict[str, list[str]] = {}
    for line in text.splitlines():
        match = re.match(r"^\s*([A-Za-z][A-Za-z0-9_]*)\s*:\s*(.+)$", line)
        if match:
            key, value = match.groups()
            if value.strip().lower() not in {"-", "null", "none", "n/a"}:
                fields.setdefault(key.lower(), []).append(value.strip())
    def has(*names):
        return any(name in fields for name in names)
    # Payload fields, unlike an executable name alone, expose an operation.
    payload = any(len(v) >= 16 for k in (
        "commandline", "parentcommandline", "scriptblocktext",
        "hostapplication", "payload", "commandinvocation") for v in fields.get(k, []))
    process_access = (has("sourceimage") and has("targetimage")
                      and has("grantedaccess", "calltrace"))
    registry_operation = (has("targetobject", "objectname")
                          and has("details", "newvalue", "accessmask", "accesslist"))
    file_operation = has("targetfilename") and has("image", "processname")
    network_operation = (has("destinationip", "destinationhostname")
                         and has("destinationport") and has("image", "application"))
    return dict(payload=payload, process_access=process_access,
                registry_operation=registry_operation,
                file_operation=file_operation, network_operation=network_operation)


def security_rerank(hits: Sequence[RetrievedChunk]) -> list[RetrievedChunk]:
    """Bounded promotion: payload +3, actor/target operation +2, network +1.

    Effective position = original zero-based rank - min(8, 2*strength).
    Ties keep dense rank. Max promotion credit is eight positions; this does
    not guarantee max actual displacement when many candidates are boosted.
    No deduplication, hard filtering, expansion or score mutation.
    """
    def key(item):
        rank, hit = item
        f = evidence_features(hit.chunk.text)
        strength = (3*int(f['payload']) + 2*int(f['process_access'])
                    + 2*int(f['registry_operation']) + 2*int(f['file_operation'])
                    + int(f['network_operation']))
        return rank-min(8, 2*strength), rank
    return [hit for _, hit in sorted(enumerate(hits), key=key)]
