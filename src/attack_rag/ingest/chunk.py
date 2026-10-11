"""Workstream A: Data and labels."""
from __future__ import annotations

from typing import Iterable, Iterator

from ..schemas import LogChunk, LogEvent

# Trial Windows field policy. Order is stable across JSON key ordering.
# Keep evidence across process, DLL, file, registry, access and network events.
EVIDENCE_FIELDS = (
    "TimeCreated", "UtcTime", "CreationUtcTime", "Hostname", "SourceName", "Channel",
    "EventID", "EventType", "Task", "User", "SubjectUserName", "SubjectDomainName",
    "SubjectUserSid", "SubjectLogonId", "TargetUserName", "TargetDomainName", "TargetUserSid",
    "TargetLogonId", "LogonId", "LogonGuid", "Image", "ProcessName", "Application",
    "ProcessId", "ProcessID", "ProcessGuid", "CommandLine", "CurrentDirectory",
    "NewProcessName", "NewProcessId", "ParentImage", "ParentProcessName", "ParentProcessId",
    "ParentProcessGuid", "ParentCommandLine", "SourceImage", "SourceProcessId",
    "SourceProcessGUID", "SourceThreadId", "TargetImage", "TargetProcessId",
    "TargetProcessGUID", "GrantedAccess", "CallTrace", "ImageLoaded", "Signed",
    "Signature", "SignatureStatus", "TargetFilename", "TargetObject", "Details",
    "ObjectName", "ObjectType", "ObjectServer", "HandleId", "SourceHandleId",
    "TargetHandleId", "AccessMask", "AccessList", "AccessReason", "PrivilegeList",
    "ResourceAttributes", "RestrictedSidCount", "TransactionId", "Status",
    "IntegrityLevel", "MandatoryLabel", "TokenElevationType", "TerminalSessionId",
    "SourceAddress", "SourcePort", "DestAddress", "DestPort", "Protocol", "Direction",
    "RemoteMachineID", "RemoteUserID", "FilterRTID", "LayerName", "LayerRTID",
)
OMITTED_FIELDS = frozenset({
    "Message", "Company", "Product", "FileVersion", "Description", "OriginalFileName",
    "Hashes", "RuleName",
})
TRIAL_EVENT_TYPES = {
    "Microsoft-Windows-Sysmon": {1, 5, 7, 10, 11, 12, 13},
    "Microsoft-Windows-Security-Auditing": {4656, 4658, 4663, 4688, 4689, 4690, 5156, 5158},
    "Microsoft-Windows-Eventlog": {1102},
}


def format_event(event: LogEvent) -> str:
    """Format the trial's flat Windows events; metadata is never added to text.

    Unknown event types or fields require inspection before indexing, rather than
    silently dropping evidence or importing possible dataset metadata. Time values
    and process IDs keep their original representations.
    """
    raw = event.raw
    if raw.get("EventID") not in TRIAL_EVENT_TYPES.get(event.log_source, set()):
        raise ValueError("Unsupported event source/type; review field policy before indexing")
    unknown = set(raw) - set(EVIDENCE_FIELDS) - OMITTED_FIELDS
    if unknown:
        raise ValueError(f"Unreviewed event fields: {sorted(unknown)}")
    text = "\n".join(
        f"{key}: {raw[key]}" for key in EVIDENCE_FIELDS
        if key in raw and raw[key] is not None and raw[key] != ""
    )
    # Eventlog 1102 has no structured action field: keep its original message.
    if event.log_source == "Microsoft-Windows-Eventlog" and raw.get("Message"):
        text += f"\nMessage: {raw['Message']}"
    return text


def chunk_events(events: Iterable[LogEvent]) -> Iterator[LogChunk]:
    """Turn events into embeddable chunks and call chunk.validate() on each.

    Pilot policy: one event per chunk. Pass the complete, original-order stream
    from one capture so the ID suffix remains its 1-based source line. Final
    grouping is still open (D9); this is not a time-window or process-tree policy.
    """
    capture_id = None
    for source_line, event in enumerate(events, start=1):
        if capture_id is None:
            capture_id = event.capture_id
        elif capture_id != event.capture_id:
            raise ValueError("Chunk one complete capture at a time")
        metadata = {"capture_id": event.capture_id}
        for key in ("timestamp", "log_source", "host"):
            value = getattr(event, key)
            if value is not None:
                metadata[key] = value
        event_id = event.raw.get("EventID")
        if isinstance(event_id, (str, int, float)):
            metadata["event_id"] = event_id
        chunk = LogChunk(
            chunk_id=f"{event.capture_id}:line:{source_line:06d}",
            capture_id=event.capture_id,
            text=format_event(event),
            metadata=metadata,
        )
        chunk.validate()
        yield chunk
