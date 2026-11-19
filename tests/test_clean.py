"""What these tests check: the data-cleaning step (ingest/clean.py): duplicates, collector fields, standard
values, and the count check that no line is lost. They run without the project's capture data, a model or a
GPU.
"""
import hashlib
import json
import tempfile
import unittest
import zipfile
from io import BytesIO
from pathlib import Path

from attack_rag.ingest.clean import (
    CleaningReport,
    compute_event_key,
    extract_canonical,
    is_apple_double,
    strip_collector_artifacts,
    clean_member_stream,
    clean_capture_archive,
    SCHEMA_VERSION,
)


class TestClean(unittest.TestCase):
    def test_compute_event_key_determinism_and_uniqueness(self):
        k1 = compute_event_key("CAP1", "sha_A", 0, 1)
        k2 = compute_event_key("CAP1", "sha_A", 0, 1)
        self.assertEqual(k1, k2)

        # Different line
        k3 = compute_event_key("CAP1", "sha_A", 0, 2)
        self.assertNotEqual(k1, k3)

        # Different member
        k4 = compute_event_key("CAP1", "sha_A", 1, 1)
        self.assertNotEqual(k1, k4)

        # Different archive
        k5 = compute_event_key("CAP1", "sha_B", 0, 1)
        self.assertNotEqual(k1, k5)

        # Different capture
        k6 = compute_event_key("CAP2", "sha_A", 0, 1)
        self.assertNotEqual(k1, k6)

        # Verified against manual json + sha256
        expected = hashlib.sha256(b'["CAP1","sha_A",0,1]').hexdigest()
        self.assertEqual(k1, expected)

    def test_is_apple_double(self):
        self.assertTrue(is_apple_double("__MACOSX/._test.json"))
        self.assertTrue(is_apple_double("__MACOSX/test.json"))
        self.assertTrue(is_apple_double("._test.json"))
        self.assertTrue(is_apple_double("subdir/._test.json"))
        self.assertFalse(is_apple_double("normal.json"))
        self.assertFalse(is_apple_double("atomic/windows/test.json"))

    def test_strip_collector_artifacts(self):
        raw = {
            "tags": ["mordorDataset"],
            "host": "wec.internal.cloudapp.net",
            "port": 64545,
            "@version": "1",
            "SourceModuleName": "eventlog",
            "Hostname": "WORKSTATION5.theshire.local",
            "DestPort": 445,
            "EventID": 1,
        }
        cleaned, stripped_count = strip_collector_artifacts(raw)
        self.assertEqual(stripped_count, 5)
        self.assertEqual(cleaned, {
            "Hostname": "WORKSTATION5.theshire.local",
            "DestPort": 445,
            "EventID": 1,
        })

    def test_strip_collector_preserves_non_mordor_tags(self):
        raw = {"tags": ["custom_tag"], "EventID": 1}
        cleaned, stripped_count = strip_collector_artifacts(raw)
        self.assertEqual(stripped_count, 0)
        self.assertEqual(cleaned["tags"], ["custom_tag"])

    def test_extract_canonical_fields(self):
        # Case 1: UtcTime present -> UTC (ISO 8601 with Z) and conflict flagged
        raw1 = {
            "EventID": "10",
            "Channel": "security",
            "SourceName": "Microsoft-Windows-Security-Auditing",
            "Hostname": "HOST1",
            "UtcTime": "2020-10-18 07:50:06.220",
            "TimeCreated": "2020-10-18 03:50:06.220",
        }
        c1 = extract_canonical(raw1)
        self.assertEqual(c1["event_id"], 10)
        self.assertEqual(c1["channel"], "Security")
        self.assertEqual(c1["log_source"], "Microsoft-Windows-Security-Auditing")
        self.assertEqual(c1["host"], "HOST1")
        self.assertEqual(c1["timestamp"], "2020-10-18T07:50:06.220Z")
        self.assertEqual(c1["timestamp_field"], "UtcTime")
        self.assertEqual(c1["timezone_status"], "utc")
        self.assertIsNotNone(c1["timestamp_conflict"])
        self.assertEqual(c1["timestamp_conflict"]["divergent_field"], "TimeCreated")
        self.assertEqual(c1["timestamp_conflict"]["divergent_value"], "2020-10-18 03:50:06.220")
        self.assertEqual(c1["timestamp_conflict"]["delta_seconds"], -14400.0)

        # Case 2: TimeCreated only -> unresolved, canonical timestamp empty
        raw2 = {
            "EventID": 4688,
            "Channel": "Security",
            "TimeCreated": "2020-10-18 03:50:06.220",
        }
        c2 = extract_canonical(raw2)
        self.assertEqual(c2["event_id"], 4688)
        self.assertIsNone(c2["timestamp"])
        self.assertEqual(c2["timestamp_field"], "TimeCreated")
        self.assertEqual(c2["timezone_status"], "unresolved")
        self.assertIsNone(c2["timestamp_conflict"])

        # Case 3: Non-Sysmon with @timestamp matching TimeCreated -> UTC, no conflict
        raw3 = {
            "EventID": 4624,
            "Channel": "Security",
            "SourceName": "Microsoft-Windows-Security-Auditing",
            "TimeCreated": "2020-10-18T07:50:06.220Z",
            "@timestamp": "2020-10-18T07:50:06.220Z",
        }
        c3 = extract_canonical(raw3)
        self.assertEqual(c3["timestamp"], "2020-10-18T07:50:06.220Z")
        self.assertEqual(c3["timestamp_field"], "@timestamp")
        self.assertEqual(c3["timezone_status"], "utc")
        self.assertIsNone(c3["timestamp_conflict"])

        # Case 4: Non-Sysmon with @timestamp divergent from TimeCreated -> UTC, conflict flagged
        raw4 = {
            "EventID": 4624,
            "Channel": "Security",
            "SourceName": "Microsoft-Windows-Security-Auditing",
            "TimeCreated": "2020-10-18 00:50:06.220",
            "@timestamp": "2020-10-18T07:50:06.220Z",
        }
        c4 = extract_canonical(raw4)
        self.assertEqual(c4["timestamp"], "2020-10-18T07:50:06.220Z")
        self.assertEqual(c4["timestamp_field"], "@timestamp")
        self.assertEqual(c4["timezone_status"], "utc")
        self.assertIsNotNone(c4["timestamp_conflict"])
        self.assertEqual(c4["timestamp_conflict"]["divergent_field"], "TimeCreated")

    def test_clean_member_stream_deduplication_and_quarantine(self):
        # Line 1: valid
        # Line 2: exact duplicate of line 1
        # Line 3: blank line
        # Line 4: invalid JSON
        # Line 5: invalid UTF-8 bytes
        # Line 6: valid event
        line1 = json.dumps({"EventID": 1, "Image": "test.exe"}).encode("utf-8")
        line2 = line1
        line3 = b"   "
        line4 = b'{"bad_json": '
        line5 = b'{"text": "\xff\xfe"}'
        line6 = json.dumps({"EventID": 2, "Image": "valid.exe"}).encode("utf-8")

        stream_bytes = b"\n".join([line1, line2, line3, line4, line5, line6])
        report = CleaningReport(capture_id="CAP_TEST")

        events = list(clean_member_stream(
            stream_bytes=stream_bytes,
            capture_id="CAP_TEST",
            archive_sha256="dummy_sha",
            member_index=0,
            member_name="test.json",
            report=report,
        ))

        self.assertEqual(len(events), 2)
        self.assertEqual(report.lines_read, 6)
        self.assertEqual(report.retained_events, 2)
        self.assertEqual(report.duplicates_dropped, 1)
        self.assertEqual(report.blank_lines_skipped, 1)
        self.assertEqual(report.quarantined, 2)

        # Check reconciliation
        report_dict = report.to_dict()
        self.assertTrue(report_dict["reconciled"])

        # Check source line numbering remains original 1-based lines
        self.assertEqual(events[0]["source"]["line"], 1)
        self.assertEqual(events[1]["source"]["line"], 6)

        # Check duplicate alias
        key_line1 = compute_event_key("CAP_TEST", "dummy_sha", 0, 1)
        key_line2 = compute_event_key("CAP_TEST", "dummy_sha", 0, 2)
        self.assertEqual(report.duplicate_aliases[key_line2], key_line1)

        # Check quarantined records
        self.assertEqual(len(report.quarantined_records), 2)
        self.assertEqual(report.quarantined_records[0]["source"]["line"], 4)
        self.assertIn("invalid_json", report.quarantined_records[0]["reason"])
        self.assertEqual(report.quarantined_records[1]["source"]["line"], 5)
        self.assertIn("invalid_utf8", report.quarantined_records[1]["reason"])

    def test_clean_capture_archive_with_appledouble(self):
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            # Valid log member
            zf.writestr("events.json", json.dumps({"EventID": 11, "Hostname": "HOSTA"}) + "\n")
            # AppleDouble member
            zf.writestr("__MACOSX/._events.json", b"\x00\x05\x16\x07AppleDoubleBinary")

        buf.seek(0)
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / "test_archive.zip"
            archive_path.write_bytes(buf.getvalue())

            events, report = clean_capture_archive(
                archive_path=archive_path,
                capture_id="CAP_ZIP",
                archive_sha256="zip_sha",
            )

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["canonical"]["host"], "HOSTA")
        self.assertEqual(events[0]["canonical"]["event_id"], 11)
        self.assertEqual(report.skipped_non_log_members, ["__MACOSX/._events.json"])
        self.assertTrue(report.to_dict()["reconciled"])

    def test_fixture_bundle_matches_cleaner_output(self):
        fixture_dir = Path("tests/fixtures/cleaned_events_v1")
        if not fixture_dir.is_dir():
            self.skipTest("Fixture directory not found")

        raw_sample = (fixture_dir / "raw_sample.jsonl").read_bytes()
        expected_report = json.loads((fixture_dir / "expected_report.json").read_text(encoding="utf-8"))
        expected_cleaned = [
            json.loads(line) for line in (fixture_dir / "cleaned_sample.jsonl").read_text(encoding="utf-8").splitlines()
        ]

        report = CleaningReport(capture_id="FIXTURE_TEST")
        events = list(clean_member_stream(
            stream_bytes=raw_sample,
            capture_id="FIXTURE_TEST",
            archive_sha256="dummy_fixture_sha",
            member_index=0,
            member_name="raw_sample.jsonl",
            report=report,
        ))

        self.assertEqual(report.lines_read, expected_report["total_lines_read"])
        self.assertEqual(report.retained_events, expected_report["retained_events"])
        self.assertEqual(report.duplicates_dropped, expected_report["duplicates_dropped"])
        self.assertEqual(report.quarantined, expected_report["quarantined"])
        self.assertEqual(report.blank_lines_skipped, expected_report["blank_lines_skipped"])
        self.assertTrue(report.to_dict()["reconciled"])
        self.assertEqual(len(events), len(expected_cleaned))

    def test_invalid_bin_fixture_quarantined(self):
        fixture_dir = Path("tests/fixtures/cleaned_events_v1")
        if not (fixture_dir / "invalid_sample.bin").is_file():
            self.skipTest("invalid_sample.bin not found")

        invalid_bytes = (fixture_dir / "invalid_sample.bin").read_bytes()
        report = CleaningReport(capture_id="INVALID_TEST")
        events = list(clean_member_stream(
            stream_bytes=invalid_bytes,
            capture_id="INVALID_TEST",
            archive_sha256="dummy_sha",
            member_index=0,
            member_name="invalid_sample.bin",
            report=report,
        ))
        self.assertEqual(len(events), 0)
        self.assertEqual(report.quarantined, 1)
        self.assertIn("invalid_utf8", report.quarantined_records[0]["reason"])


if __name__ == "__main__":
    unittest.main()
