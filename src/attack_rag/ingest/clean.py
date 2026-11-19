"""Data cleaning: turn the raw capture archives into cleaned events (proposal Section 5, "Data cleaning";
report Section 3.1).

What it does, for each line of each raw log file:
1. skips blank lines, and sets aside lines that are not valid UTF-8 or not valid JSON (none occurred in the
selection);
2. drops exact duplicates of a line already kept from the same file;
3. removes the fields added by the dataset's log collector, which would identify the source (D15);
4. works out a few standard values (event ID, channel, log source, host, time in UTC) without changing the
original fields;
5. wraps the event in an "envelope" that records where it came from: capture, archive, file and line.

The envelope format is cleaned-event-v1 (docs/CLEANED_EVENT_SPEC.md). The steps follow
docs/CLEANING_WORKFLOW.md, and the outcome for the 66 captures is in docs/CLEANING_REPORT.md. The time rule
is decision D36 (docs/TIMESTAMP_OFFSETS.md).

Run by scripts/clean_otrf_data.py. Reads no labels.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence


# The version label written into every envelope.
SCHEMA_VERSION = "cleaned-event-v1"

# Fields added by the log collector of the Mordor recording setup (Azure Windows Event Collector). They
# describe the collection infrastructure and say nothing about the attack, and one of them tags the data
# as Mordor. They are removed (D15).
COLLECTOR_FIELDS = frozenset({
    "tags",
    "host",
    "port",
    "@version",
    "SourceModuleName",
})

# Channel names that occur in two spellings are written one way.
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
    """The unique key of one event: a SHA-256 hash of where it came from.

    The inputs are the capture ID, the archive's checksum, the position of the file inside the archive and
    the line number. The same source line always gives the same key, and the key reveals nothing about the
    capture. It is the event's ID in the index and in every run record.
    """
    elements = [capture_id, archive_sha256, member_index, line_number]
    payload = json.dumps(elements, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def is_apple_double(filename: str) -> bool:
    """True for the small helper files that macOS adds when it creates a zip archive. They are not logs and are
    skipped.
    """
    return filename.startswith("__MACOSX/") or Path(filename).name.startswith("._")


def parse_iso_timestamp(val: Any) -> datetime | None:
    """Read a time written as text. Returns the time, or None when the value is missing or unreadable. A time
    without a zone is taken as UTC at this stage.
    """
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
    # Second attempt for the 'date space time' form that the standard reader refuses.
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(clean_s[:26], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def format_iso_utc(dt: datetime) -> str:
    """Write a time in UTC in the standard form ending in Z, with milliseconds when it has a fraction of a
    second.
    """
    # A time in another zone is converted to UTC first. Adding the Z must never relabel a non-UTC clock time
    # as UTC.
    dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    if dt.microsecond:
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def extract_canonical(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Work out the standard values of one event: event ID, channel, log source, host and time.

    "Canonical" means one agreed form for values that the raw data writes in several ways. The original
    fields are left untouched; these values are stored beside them.

    Time (first stage of D36): a Sysmon event's UtcTime is true UTC and is used as is. For other events,
    @timestamp is taken as UTC here and corrected afterwards by apply_offset_table. An event with only
    TimeCreated or EventTime gets no canonical time. Where two time fields of one event disagree by more
    than 2 seconds, the disagreement is recorded.
    """
    # Event ID, as a whole number.
    event_id_raw = raw.get("EventID")
    event_id: int | None = None
    if event_id_raw is not None:
        try:
            event_id = int(event_id_raw)
        except (ValueError, TypeError):
            event_id = None

    # Channel (the Windows log the event was written to), in one spelling.
    channel_raw = raw.get("Channel")
    channel: str | None = None
    if isinstance(channel_raw, str) and channel_raw.strip():
        ch_clean = channel_raw.strip()
        channel = CHANNEL_CASE_MAP.get(ch_clean.lower(), ch_clean)

    # Log source (the Windows component that wrote the event). When no source field is present, it is
    # inferred from the channel.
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

    # Host (the computer the event was recorded on).
    host: str | None = None
    for host_key in ("Hostname", "ComputerName"):
        val = raw.get(host_key)
        if isinstance(val, str) and val.strip():
            host = val.strip()
            break

    # Time, by source:
    # 1. Sysmon events: UtcTime is true UTC.
    # 2. Other events: @timestamp is taken as UTC at this stage. Part of the data records it in local time,
    # which apply_offset_table corrects afterwards (D36).
    # 3. Events with only TimeCreated or EventTime: no canonical time (unresolved).
    utc_raw = raw.get("UtcTime")
    tc_raw = raw.get("TimeCreated")
    at_raw = raw.get("@timestamp")
    et_raw = raw.get("EventTime")

    utc_dt = parse_iso_timestamp(utc_raw)
    tc_dt = parse_iso_timestamp(tc_raw)
    at_dt = parse_iso_timestamp(at_raw)
    et_dt = parse_iso_timestamp(et_raw)

    # An event counts as Sysmon when its source or channel says so, or when it carries a UtcTime field.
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

        # Record a conflict when another time field of the same event differs from UtcTime by more than 2
        # seconds.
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

        # Record a conflict when another time field of the same event differs from @timestamp by more than 2
        # seconds.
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


# The table of measured time offsets, written by scripts/measure_timestamp_offsets.py.
DEFAULT_OFFSETS_PATH = Path(__file__).resolve().parents[3] / "configs" / "timestamp_offsets.json"

OffsetTable = Mapping[tuple[str, str], int]


def load_offset_table(path: Path | str = DEFAULT_OFFSETS_PATH) -> dict[tuple[str, str], int]:
    """Load the measured corrections for @timestamp.

    Returns (capture ID, host in lower case) -> the seconds to add to @timestamp to obtain UTC. The offsets
    were measured from each host's Sysmon events, whose UtcTime is true UTC. Only hosts that passed the
    acceptance rules of D36 are returned, so a host missing from the table has no measured offset.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    table: dict[tuple[str, str], int] = {}
    for cid, hosts in data["captures"].items():
        for host, entry in hosts.items():
            if entry.get("accepted"):
                # The table stores the offset in whole hours; the correction is its negative, in seconds.
                table[(cid, host)] = -3600 * int(entry["dominant_hour"])
    return table


def apply_offset_table(canonical: dict[str, Any], capture_id: str, offsets: OffsetTable) -> dict[str, Any]:
    """Second stage of the time rule (D36, option A): put the @timestamp of non-Sysmon events on UTC.

    Only events whose canonical time came from @timestamp are changed.
    - The host has a measured offset: the time is shifted by it. An offset of zero leaves the time as it
    was.
    - The host has no measured offset: the canonical time is removed and marked unresolved, because
    @timestamp is local time labelled as UTC in part of the data.
    Events timed by UtcTime, and events with only TimeCreated or EventTime, are left alone. The original
    values stay in the event, and `timestamp_offset` records what was applied.
    """
    canonical["timestamp_offset"] = None
    # Nothing to do unless the canonical time came from @timestamp.
    if canonical.get("timestamp_field") != "@timestamp" or canonical.get("timestamp") is None:
        return canonical
    key = (capture_id, (canonical.get("host") or "?").lower())
    shift = offsets.get(key)
    # No measured offset for this host: remove the time instead of keeping a possibly wrong one.
    if shift is None:
        canonical["timestamp"] = None
        canonical["timezone_status"] = "unresolved"
        canonical["timestamp_offset"] = {"seconds": None, "status": "unmeasured"}
        return canonical
    # A non-zero offset: shift the time.
    if shift:
        shifted = parse_iso_timestamp(canonical["timestamp"])
        canonical["timestamp"] = format_iso_utc(shifted + timedelta(seconds=shift))
    canonical["timestamp_offset"] = {"seconds": shift, "status": "measured"}
    return canonical


def strip_collector_artifacts(raw: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
    """Remove the collector's fields from one event and count how many were removed.

    Removed: the top-level fields `tags`, `host`, `port`, `@version` and `SourceModuleName`, which identify
    the Mordor collection infrastructure (D15). Kept: everything that describes the monitored machines, such
    as Hostname, ComputerName, SourcePort and DestPort.
    """
    cleaned: dict[str, Any] = {}
    stripped_count = 0
    for key, val in raw.items():
        if key in COLLECTOR_FIELDS:
            # Safeguard: a `tags` value other than the Mordor tag is kept for review instead of being
            # removed.
            if key == "tags" and val != ["mordorDataset"]:
                cleaned[key] = val
                continue
            stripped_count += 1
            continue
        cleaned[key] = val
    return cleaned, stripped_count


@dataclass
class CleaningReport:
    """The counts for one capture, used to check that no line was lost.

    A capture reconciles when the lines read equal the events retained plus the duplicates dropped, the
    lines set aside and the blank lines skipped. All 66 captures reconcile (docs/CLEANING_REPORT.md).
    """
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
        """The counts as a plain dictionary for the committed report, with the reconciliation check computed."""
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
    """Clean one raw log file (a "member" of a zip archive) and yield one envelope per retained event.

    offsets: the table from load_offset_table(). None keeps the first-stage rule only (non-Sysmon @timestamp
    taken as UTC), which is wrong for part of the data. The cleaning run for the study passes the table (D36).

    Line numbers count from 1 and refer to the original file, also when lines are skipped or set aside
    ("quarantined"). Duplicates are detected within one file, by comparing the exact bytes of each line.
    """
    # For each distinct line already kept from this file: the hash of its bytes -> the key of the event
    # kept. A later identical line is a duplicate.
    seen_line_hashes: dict[str, str] = {}  # sha256(payload_bytes) -> retained_event_key

    # Split into lines without changing any byte.
    lines = stream_bytes.splitlines()

    for line_number, raw_line_bytes in enumerate(lines, start=1):
        report.lines_read += 1
        stripped_bytes = raw_line_bytes.strip()

        # Every line gets its key and its source reference first, so that a dropped line can still be
        # reported.
        event_key = compute_event_key(capture_id, archive_sha256, member_index, line_number)
        source_ref = {
            "archive_sha256": archive_sha256,
            "member_index": member_index,
            "member_name": member_name,
            "line": line_number,
        }

        # Step 1. Skip blank lines.
        if not stripped_bytes:
            report.blank_lines_skipped += 1
            continue

        # Step 2. Decode the bytes as UTF-8 text. A line that cannot be decoded is set aside with the
        # reason.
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

        # Step 3. Read the text as one JSON object. A line that cannot be read is set aside with the reason.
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

        # Step 4. Drop an exact duplicate of a line already kept from this file, and record which event it
        # duplicates.
        payload_hash = hashlib.sha256(stripped_bytes).hexdigest()
        if payload_hash in seen_line_hashes:
            retained_key = seen_line_hashes[payload_hash]
            report.duplicates_dropped += 1
            report.duplicate_aliases[event_key] = retained_key
            continue

        # First occurrence: remember it.
        seen_line_hashes[payload_hash] = event_key

        # Step 5. Remove the collector's fields.
        cleaned_event, stripped_count = strip_collector_artifacts(raw_obj)
        report.collector_fields_stripped += stripped_count

        # Step 6. Work out the standard values, then apply the measured time offsets when a table was given.
        canonical = extract_canonical(raw_obj)
        if offsets is not None:
            canonical = apply_offset_table(canonical, capture_id, offsets)

        report.retained_events += 1

        # Step 7. The envelope: version, capture, key, source reference, standard values and the cleaned
        # event.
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
    """Clean every log file inside one zip archive of a capture.

    Returns the envelopes and the capture's report. A capture stored in several archives is cleaned by
    calling this once per archive with the same report, so the counts add up (D28).
    """
    if report is None:
        report = CleaningReport(capture_id=capture_id)

    events: list[dict[str, Any]] = []

    with zipfile.ZipFile(archive_path) as zf:
        members = zf.infolist()
        for member_index, member in enumerate(members):
            # Skip the macOS helper files and note them in the report.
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
