"""What these tests check: reading a raw capture file into events, as used in the trial (ingest/parse.py). They
run without the project's capture data, a model or a GPU.
"""
import json

import pytest

from attack_rag.ingest.parse import parse_capture


def test_preserves_varying_fields_order_and_source_line(tmp_path):
    path = tmp_path / "capture.jsonl"
    records = [
        {"TimeCreated": "2020-10-18 07:50:06.220", "Hostname": "WORKSTATION5",
         "SourceName": "Microsoft-Windows-Security-Auditing", "EventID": 4689},
        {"CommandLine": "rundll32.exe comsvcs.dll MiniDump", "EventID": 1,
         "nested": {"keep": True}},
    ]
    path.write_text("\n".join(map(json.dumps, records)), encoding="utf-8-sig")
    (tmp_path / "metadata.yaml").write_text("not valid metadata: [", encoding="utf-8")
    events = list(parse_capture(path, "trial"))
    assert [event.raw for event in events] == records
    assert all(event.capture_id == "trial" for event in events)
    assert events[0].timestamp == records[0]["TimeCreated"]
    assert events[0].host == "WORKSTATION5"
    assert events[0].log_source == records[0]["SourceName"]
    assert events[1].timestamp is None
    assert events[1].host is None
    assert events[1].log_source is None


@pytest.mark.parametrize("bad_line", ["{", "", "[]", "null", '"text"'])
def test_invalid_record_reports_original_line(tmp_path, bad_line):
    path = tmp_path / "broken.jsonl"
    path.write_text('{}\n' + bad_line + '\n', encoding="utf-8")
    with pytest.raises(ValueError, match=r"broken.jsonl: line 2:"):
        list(parse_capture(path, "trial"))
