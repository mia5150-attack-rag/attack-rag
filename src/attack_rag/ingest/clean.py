"""Workstream A: Data and labels - Cleaning and Provenance Normalization.

Implements the cleaned-event specification (docs/CLEANED_EVENT_SPEC.md) and
workflow (docs/CLEANING_WORKFLOW.md). Produces reproducible cleaned events with
immutable provenance envelopes, canonical field normalization, collector artifact
stripping, and exact in-member deduplication.
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence


SCHEMA_VERSION = "cleaned-event-v1"

# Collector forwarding artifacts to strip (from Mordor/Azure WEC logging pipeline)
COLLECTOR_FIELDS = frozenset({
    "tags",
    "host",
    "port",
    "@version",
    "SourceModuleName",
})

# Channel casing normalizations
CHANNEL_CASE_MAP = {
    "security": "Security",
    "system": "System",
}


def compute_event_key(
    capture_id: str,
    archive_sha256: str,
    member_index: int,
    line_number: int,
) -> str:
    """Derive deterministic, opaque event key from source coordinate array.

    Uses fixed JSON serialization separators (",", ":") encoded in UTF-8.
    """
    elements = [capture_id, archive_sha256, member_index, line_number]
    payload = json.dumps(elements, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def is_apple_double(filename: str) -> bool:
    """Identify AppleDouble resource-fork members created by macOS zip archiving."""
    return filename.startswith("__MACOSX/") or Path(filename).name.startswith("._")


def parse_iso_timestamp(val: Any) -> datetime | None:
    """Parse raw timestamp strings safely into UTC datetimes."""
    if not isinstance(val, str) or not val.strip():
        return None
    clean_s = val.strip().rstrip("Z")
    try:
        dt = datetime.fromisoformat(clean_s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(clean_s[:26], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def format_iso_utc(dt: datetime) -> str:
    """Format datetime as UTC ISO 8601 string ending with Z.

    If microsecond is present, outputs 3 millisecond digits.
    """
    # Appending Z must not relabel a non-UTC wall clock as UTC.
    dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    if dt.microsecond:
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def extract_canonical(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Extract and normalize typed canonical fields without altering raw values."""
    # Event ID
    event_id_raw = raw.get("EventID")
    event_id: int | None = None
    if event_id_raw is not None:
        try:
            event_id = int(event_id_raw)
        except (ValueError, TypeError):
            event_id = None

    # Channel
    channel_raw = raw.get("Channel")
    channel: str | None = None
    if isinstance(channel_raw, str) and channel_raw.strip():
        ch_clean = channel_raw.strip()
        channel = CHANNEL_CASE_MAP.get(ch_clean.lower(), ch_clean)

    # Log Source
    log_source: str | None = None
    for src_key in ("SourceName", "Provider_Name", "ProviderName"):
        val = raw.get(src_key)
        if isinstance(val, str) and val.strip():
            log_source = val.strip()
            break
    if log_source is None and channel:
        if "Sysmon" in channel:
            log_source = "Microsoft-Windows-Sysmon"
        elif "Security" in channel:
            log_source = "Microsoft-Windows-Security-Auditing"

    # Host
    host: str | None = None
    for host_key in ("Hostname", "ComputerName"):
        val = raw.get(host_key)
        if isinstance(val, str) and val.strip():
            host = val.strip()
            break

    # Timestamp extraction with source-aware rules and conflict flagging:
    # 1. Sysmon events: UtcTime is authoritative UTC.
    # 2. Non-Sysmon channels: @timestamp is authoritative UTC if present.
    # 3. Unresolved: standalone TimeCreated or EventTime without confirmed UTC.
    utc_raw = raw.get("UtcTime")
    tc_raw = raw.get("TimeCreated")
    at_raw = raw.get("@timestamp")
    et_raw = raw.get("EventTime")

    utc_dt = parse_iso_timestamp(utc_raw)
    tc_dt = parse_iso_timestamp(tc_raw)
    at_dt = parse_iso_timestamp(at_raw)
    et_dt = parse_iso_timestamp(et_raw)

    is_sysmon = bool(
        (log_source and "Sysmon" in log_source)
        or (channel and "Sysmon" in channel)
        or (utc_dt is not None)
    )

    timestamp: str | None = None
    timestamp_field: str | None = None
    timezone_status: str = "unresolved"
    timestamp_conflict: dict[str, Any] | None = None

    if is_sysmon and utc_dt is not None:
        timestamp = format_iso_utc(utc_dt)
        timestamp_field = "UtcTime"
        timezone_status = "utc"

        # Check for conflict with TimeCreated, @timestamp, or EventTime
        other_raw = tc_raw or at_raw or et_raw
        other_dt = tc_dt or at_dt or et_dt
        other_field = "TimeCreated" if tc_dt else ("@timestamp" if at_dt else ("EventTime" if et_dt else None))
        if other_dt is not None and other_field is not None:
            delta = (other_dt - utc_dt).total_seconds()
            if abs(delta) > 2.0:
                timestamp_conflict = {
                    "authoritative_utc": str(utc_raw),
                    "divergent_field": other_field,
                    "divergent_value": str(other_raw),
                    "delta_seconds": round(delta, 3),
                }
    elif at_dt is not None:
        timestamp = format_iso_utc(at_dt)
        timestamp_field = "@timestamp"
        timezone_status = "utc"

        # Check for conflict with TimeCreated or EventTime
        other_raw = tc_raw or et_raw
        other_dt = tc_dt or et_dt
        other_field = "TimeCreated" if tc_dt else ("EventTime" if et_dt else None)
        if other_dt is not None and other_field is not None:
            delta = (other_dt - at_dt).total_seconds()
            if abs(delta) > 2.0:
                timestamp_conflict = {
                    "authoritative_utc": str(at_raw),
                    "divergent_field": other_field,
                    "divergent_value": str(other_raw),
                    "delta_seconds": round(delta, 3),
                }
    elif tc_dt is not None:
        timestamp = None
        timestamp_field = "TimeCreated"
        timezone_status = "unresolved"
    elif et_dt is not None:
        timestamp = None
        timestamp_field = "EventTime"
        timezone_status = "unresolved"

    return {
        "timestamp": timestamp,
        "timestamp_field": timestamp_field,
        "timezone_status": timezone_status,
        "timestamp_conflict": timestamp_conflict,
        "host": host,
        "log_source": log_source,
        "channel": channel,
        "event_id": event_id,
    }


DEFAULT_OFFSETS_PATH = Path(__file__).resolve().parents[3] / "configs" / "timestamp_offsets.json"

OffsetTable = Mapping[tuple[str, str], int]


def load_offset_table(path: Path | str = DEFAULT_OFFSETS_PATH) -> dict[tuple[str, str], int]:
    """Load the measured @timestamp corrections: {(capture_id, host lowercased): seconds to add to @timestamp}.

    Built by scripts/measure_timestamp_offsets.py from Sysmon events (UtcTime is true UTC). Only entries that passed
    its acceptance rules are returned, so a (capture, host) missing from the table is unmeasured.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    table: dict[tuple[str, str], int] = {}
    for cid, hosts in data["captures"].items():
        for host, entry in hosts.items():
            if entry.get("accepted"):
                table[(cid, host)] = -3600 * int(entry["dominant_hour"])
    return table


def apply_offset_table(canonical: dict[str, Any], capture_id: str, offsets: OffsetTable) -> dict[str, Any]:
    """Option A (D36): put non-Sysmon @timestamp on UTC using the measured per-(capture, host) offset.

    Only the branch that took @timestamp as UTC is touched. Measured offset: shift by it (zero leaves the value
    as it was). No measured offset: the canonical time is nulled and marked unresolved, because @timestamp is
    local time labelled Z in part of the data. UtcTime events and TimeCreated or EventTime only events are
    left alone. The original values stay in the event; `timestamp_offset` records what was applied.
    """
    canonical["timestamp_offset"] = None
    if canonical.get("timestamp_field") != "@timestamp" or canonical.get("timestamp") is None:
        return canonical
    key = (capture_id, (canonical.get("host") or "?").lower())
    shift = offsets.get(key)
    if shift is None:
        canonical["timestamp"] = None
        canonical["timezone_status"] = "unresolved"
        canonical["timestamp_offset"] = {"seconds": None, "status": "unmeasured"}
        return canonical
    if shift:
        shifted = parse_iso_timestamp(canonical["timestamp"])
        canonical["timestamp"] = format_iso_utc(shifted + timedelta(seconds=shift))
    canonical["timestamp_offset"] = {"seconds": shift, "status": "measured"}
    return canonical


def strip_collector_artifacts(raw: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
    """Remove collector telemetry artifacts while preserving legitimate endpoint evidence.

    Specifically removes top-level lowercase `tags`, `host`, `port`, `@version`, and
    `SourceModuleName`, which identify the Mordor collection infrastructure (D15).
    Endpoint Hostname, ComputerName, SourcePort, DestPort, etc. are retained.
    """
    cleaned: dict[str, Any] = {}
    stripped_count = 0
    for key, val in raw.items():
        if key in COLLECTOR_FIELDS:
            # Special safeguard: if tags is present and NOT mordorDataset, keep it for review
            if key == "tags" and val != ["mordorDataset"]:
                cleaned[key] = val
                continue
            stripped_count += 1
            continue
        cleaned[key] = val
    return cleaned, stripped_count


@dataclass
class CleaningReport:
    capture_id: str
    lines_read: int = 0
    blank_lines_skipped: int = 0
    quarantined: int = 0
    duplicates_dropped: int = 0
    retained_events: int = 0
    collector_fields_stripped: int = 0
    duplicate_aliases: dict[str, str] = field(default_factory=dict)
    quarantined_records: list[dict[str, Any]] = field(default_factory=list)
    skipped_non_log_members: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "capture_id": self.capture_id,
            "lines_read": self.lines_read,
            "blank_lines_skipped": self.blank_lines_skipped,
            "quarantined": self.quarantined,
            "duplicates_dropped": self.duplicates_dropped,
            "retained_events": self.retained_events,
            "collector_fields_stripped": self.collector_fields_stripped,
            "reconciled": (
                self.lines_read
                == self.retained_events
                + self.duplicates_dropped
                + self.quarantined
                + self.blank_lines_skipped
            ),
            "duplicate_alias_count": len(self.duplicate_aliases),
            "quarantined_count": len(self.quarantined_records),
            "skipped_non_log_members": self.skipped_non_log_members,
        }


def clean_member_stream(
    stream_bytes: bytes,
    capture_id: str,
    archive_sha256: str,
    member_index: int,
    member_name: str,
    report: CleaningReport,
    offsets: OffsetTable | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield cleaned event envelopes from one raw log member.

    offsets: the table from load_offset_table(). None keeps the earlier rule (non-Sysmon @timestamp taken as UTC),
    which is wrong for part of the data; production cleaning passes the table (D36).

    Maintains 1-based source line numbers even when lines are skipped or quarantined.
    Deduplication is performed per-member using raw byte payloads.
    """
    # Track byte hash of raw line payloads seen within this member to detect exact duplicates
    seen_line_hashes: dict[str, str] = {}  # sha256(payload_bytes) -> retained_event_key

    # Split lines preserving byte identity
    lines = stream_bytes.splitlines()

    for line_number, raw_line_bytes in enumerate(lines, start=1):
        report.lines_read += 1
        stripped_bytes = raw_line_bytes.strip()

        event_key = compute_event_key(capture_id, archive_sha256, member_index, line_number)
        source_ref = {
            "archive_sha256": archive_sha256,
            "member_index": member_index,
            "member_name": member_name,
            "line": line_number,
        }

        # 1. Blank lines
        if not stripped_bytes:
            report.blank_lines_skipped += 1
            continue

        # 2. UTF-8 decode
        try:
            line_text = raw_line_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            report.quarantined += 1
            report.quarantined_records.append({
                "event_key": event_key,
                "source": source_ref,
                "reason": f"invalid_utf8: {exc}",
                "snippet": raw_line_bytes[:80].hex(),
            })
            continue

        # 3. JSON parse
        try:
            raw_obj = json.loads(line_text)
            if not isinstance(raw_obj, dict):
                raise ValueError("Expected JSON object")
        except Exception as exc:
            report.quarantined += 1
            report.quarantined_records.append({
                "event_key": event_key,
                "source": source_ref,
                "reason": f"invalid_json: {exc}",
                "snippet": line_text[:120],
            })
            continue

        # 4. Exact Deduplication within member
        payload_hash = hashlib.sha256(stripped_bytes).hexdigest()
        if payload_hash in seen_line_hashes:
            retained_key = seen_line_hashes[payload_hash]
            report.duplicates_dropped += 1
            report.duplicate_aliases[event_key] = retained_key
            continue

        # Record this payload hash as retained
        seen_line_hashes[payload_hash] = event_key

        # 5. Collector field stripping
        cleaned_event, stripped_count = strip_collector_artifacts(raw_obj)
        report.collector_fields_stripped += stripped_count

        # 6. Canonical extraction
        canonical = extract_canonical(raw_obj)
        if offsets is not None:
            canonical = apply_offset_table(canonical, capture_id, offsets)

        report.retained_events += 1

        envelope = {
            "schema_version": SCHEMA_VERSION,
            "capture_id": capture_id,
            "event_key": event_key,
            "source": source_ref,
            "canonical": canonical,
            "event": cleaned_event,
        }
        yield envelope


def clean_capture_archive(
    archive_path: Path,
    capture_id: str,
    archive_sha256: str,
    report: CleaningReport | None = None,
    offsets: OffsetTable | None = None,
) -> tuple[list[dict[str, Any]], CleaningReport]:
    """Clean all valid log members within one ZIP archive."""
    if report is None:
        report = CleaningReport(capture_id=capture_id)

    events: list[dict[str, Any]] = []

    with zipfile.ZipFile(archive_path) as zf:
        members = zf.infolist()
        for member_index, member in enumerate(members):
            if is_apple_double(member.filename):
                report.skipped_non_log_members.append(member.filename)
                continue

            member_bytes = zf.read(member)
            for envelope in clean_member_stream(
                member_bytes,
                capture_id=capture_id,
                archive_sha256=archive_sha256,
                member_index=member_index,
                member_name=member.filename,
                report=report,
                offsets=offsets,
            ):
                events.append(envelope)

    return events, report
