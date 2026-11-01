"""Workstream A: Data and labels."""
from __future__ import annotations

from typing import Iterable, Iterator
import json
from pathlib import Path
from collections.abc import Mapping

from .clean import compute_event_key
from .field_policy import NEW_EVIDENCE_FIELDS, OBSERVED_FIELDS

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


def chunk_events(events: Iterable[LogEvent | Mapping]) -> Iterator[LogChunk]:
    """Turn events into embeddable chunks and call chunk.validate() on each.

    Cleaned envelope records use expanded fields and provenance-derived event keys.
    They may contain multiple captures. Legacy LogEvent input retains the trial policy.

    Pilot policy: one event per chunk. Pass the complete, original-order stream
    from one capture so the ID suffix remains its 1-based source line. Final
    grouping is still open (D9); this is not a time-window or process-tree policy.
    """
    capture_id = None
    for source_line, event in enumerate(events, start=1):
        if isinstance(event, Mapping):
            yield chunk_cleaned_event(event)
            continue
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


EXPANDED_EVIDENCE_FIELDS = tuple(dict.fromkeys((*EVIDENCE_FIELDS, *NEW_EVIDENCE_FIELDS)))


def read_cleaned_events(path: Path) -> Iterator[dict]:
    """Stream envelopes only; never read labels or sibling reports."""
    with path.open(encoding="utf-8") as stream:
        for line, text in enumerate(stream, 1):
            try:
                record = json.loads(text)
                validate_envelope(record)
            except (ValueError, TypeError, KeyError) as error:
                raise ValueError(f"{path}: line {line}: {error}") from error
            yield record


def validate_envelope(record):
    if not isinstance(record, dict) or record.get("schema_version") != "cleaned-event-v1":
        raise ValueError("Expected cleaned-event-v1 envelope")
    if not isinstance(record.get("event"), dict) or not isinstance(record.get("canonical"), dict):
        raise ValueError("Envelope requires event/canonical objects")
    capture = record.get("capture_id")
    source = record.get("source")
    if not isinstance(capture, str) or not capture or not isinstance(source, dict):
        raise ValueError("Missing capture/source reference")
    if not isinstance(source.get("line"), int) or source["line"] < 1:
        raise ValueError("Source line must be positive")
    if not isinstance(source.get("member_index"), int) or source["member_index"] < 0:
        raise ValueError("Invalid member index")
    expected = compute_event_key(capture, source["archive_sha256"],
                                 source["member_index"], source["line"])
    if record.get("event_key") != expected:
        raise ValueError("Event key does not match source reference")


def chunk_cleaned_event(record: Mapping) -> LogChunk:
    """Format expanded-policy evidence, with source provenance kept outside text/index metadata."""
    validate_envelope(record)
    event, canonical = record["event"], record["canonical"]
    unknown = set(event) - OBSERVED_FIELDS - set(EXPANDED_EVIDENCE_FIELDS) - OMITTED_FIELDS
    if unknown:
        raise ValueError(f"Unreviewed cleaned-event fields: {sorted(unknown)}")
    values = dict(event)
    # Fill missing common context from the cleaner, without replacing observed values.
    for field, key in (("Hostname", "host"), ("SourceName", "log_source"),
                       ("EventID", "event_id"), ("Channel", "channel")):
        if field not in values and canonical.get(key) is not None:
            values[field] = canonical[key]
    lines = []
    for field in EXPANDED_EVIDENCE_FIELDS:
        value = values.get(field)
        if value is None or value == "":
            continue
        rendered = json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (dict, list)) else str(value)
        lines.append(f"{field}: {rendered}")
    if canonical.get("log_source") == "Microsoft-Windows-Eventlog" and event.get("Message"):
        lines.append(f"Message: {event['Message']}")
    if not lines:
        raise ValueError("No retained evidence for cleaned event")
    metadata = {"capture_id": record["capture_id"]}
    for key in ("timestamp", "host", "log_source", "event_id"):
        value = canonical.get(key)
        if value is not None:
            if not isinstance(value, (str, int, float)) or isinstance(value, bool):
                raise ValueError(f"Invalid canonical metadata: {key}")
            metadata[key] = value
    chunk = LogChunk(f"event:{record['event_key']}", record["capture_id"],
                     "\n".join(lines), metadata)
    chunk.validate()
    return chunk
