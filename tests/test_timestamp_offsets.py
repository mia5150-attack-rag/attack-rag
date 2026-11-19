"""What these tests check: the time correction in data cleaning (ingest/clean.py, D36): measured offsets are
applied, and hosts without one get no canonical time. They run without the project's capture data, a model
or a GPU.

D36 option A: per-(capture, host) @timestamp correction in the cleaner.
"""
import json
from pathlib import Path

import pytest

from attack_rag.ingest.clean import (CleaningReport, apply_offset_table, clean_member_stream, extract_canonical,
                                     load_offset_table, format_iso_utc, parse_iso_timestamp)

HOST = "WKS01.lab.local"
SEC = {"Channel": "Security", "EventID": 4688, "Hostname": HOST, "@timestamp": "2020-10-18T03:50:06.220Z",
       "TimeCreated": "2020-10-18T03:50:06.220Z"}
SYS = {"Channel": "Microsoft-Windows-Sysmon/Operational", "EventID": 1, "Hostname": HOST,
       "@timestamp": "2020-10-18T03:50:06.220Z", "UtcTime": "2020-10-18 10:50:06.218"}


@pytest.mark.parametrize(('raw', 'expected'), [
    ('2020-01-01T02:00:00+02:00', '2020-01-01T00:00:00Z'),
    ('2020-01-01T23:30:00-02:00', '2020-01-02T01:30:00Z'),
    ('2020-01-01T02:00:00.123+02:00', '2020-01-01T00:00:00.123Z'),
])
def test_utc_format_converts_aware_time_instead_of_relabelling(raw, expected):
    assert format_iso_utc(parse_iso_timestamp(raw)) == expected


def canon(raw, offsets, cid="C1"):
    return apply_offset_table(extract_canonical(raw), cid, offsets)


def test_measured_offset_shifts_non_sysmon_and_records_it():
    c = canon(SEC, {("C1", HOST.lower()): 25200})
    assert c["timestamp"] == "2020-10-18T10:50:06.220Z" and c["timezone_status"] == "utc"
    assert c["timestamp_field"] == "@timestamp" and c["timestamp_offset"] == {"seconds": 25200, "status": "measured"}


def test_zero_offset_keeps_value_but_is_marked_measured():
    c = canon(SEC, {("C1", HOST.lower()): 0})
    assert c["timestamp"] == "2020-10-18T03:50:06.220Z" and c["timestamp_offset"]["status"] == "measured"


@pytest.mark.parametrize("offsets", [{}, {("C1", "other-host"): 25200}, {("C2", HOST.lower()): 25200}])
def test_unmeasured_host_is_nulled_and_unresolved(offsets):
    c = canon(SEC, offsets)
    assert c["timestamp"] is None and c["timezone_status"] == "unresolved"
    assert c["timestamp_offset"] == {"seconds": None, "status": "unmeasured"}


def test_sysmon_utctime_is_untouched():
    c = canon(SYS, {("C1", HOST.lower()): 25200})
    assert c["timestamp"] == "2020-10-18T10:50:06.218Z" and c["timestamp_field"] == "UtcTime"
    assert c["timestamp_offset"] is None


def test_timecreated_only_stays_unresolved_and_untouched():
    c = canon({"Channel": "Security", "Hostname": HOST, "TimeCreated": "2020-10-18 03:50:06"}, {})
    assert c["timestamp"] is None and c["timestamp_field"] == "TimeCreated" and c["timestamp_offset"] is None


def test_conflict_flag_is_kept():
    raw = dict(SEC, TimeCreated="2020-10-18T05:50:06.220Z")
    c = canon(raw, {("C1", HOST.lower()): 25200})
    assert c["timestamp_conflict"]["divergent_field"] == "TimeCreated"


def test_stream_applies_table_only_when_given():
    line = json.dumps(SEC).encode()
    kw = dict(capture_id="C1", archive_sha256="x", member_index=0, member_name="m.json")
    (a,) = clean_member_stream(line, report=CleaningReport(capture_id="C1"), **kw)
    assert a["canonical"]["timestamp"] == "2020-10-18T03:50:06.220Z"          # earlier rule, no table
    (b,) = clean_member_stream(line, report=CleaningReport(capture_id="C1"), offsets={("C1", HOST.lower()): 25200}, **kw)
    assert b["canonical"]["timestamp"] == "2020-10-18T10:50:06.220Z"
    assert b["event"]["@timestamp"] == "2020-10-18T03:50:06.220Z"             # original kept


def test_committed_table_loads_accepted_entries_with_the_right_sign():
    path = Path(__file__).resolve().parents[1] / "configs" / "timestamp_offsets.json"
    data = json.loads(path.read_text())
    table = load_offset_table(path)
    accepted = [(c, h, e) for c, hs in data["captures"].items() for h, e in hs.items() if e["accepted"]]
    assert len(table) == len(accepted) > 0
    assert all(table[(c, h)] == -3600 * e["dominant_hour"] and abs(table[(c, h)]) <= 14 * 3600 for c, h, e in accepted)
    assert any(v == 25200 for v in table.values())   # a host whose @timestamp runs 7 h behind UtcTime
