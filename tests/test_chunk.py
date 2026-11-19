"""What these tests check: turning trial events into log chunks (ingest/chunk.py). Evidence fields are kept,
the chunk text never contains the capture ID, and fields or event types that have not been reviewed are
refused. They run without the project's capture data, a model or a GPU.
"""
import pytest

from attack_rag.ingest.chunk import chunk_events, format_event
from attack_rag.schemas import LogEvent


def event(fields, capture="trial"):
    raw = {"SourceName": "Microsoft-Windows-Sysmon", "EventID": 10, **fields}
    return LogEvent(capture, raw, log_source=raw["SourceName"])


def test_access_evidence_retained_without_message_duplication():
    raw = {"SourceImage": "rundll32.exe", "TargetImage": "lsass.exe",
           "GrantedAccess": "0x1fffff", "CallTrace": "comsvcs.dll",
           "Message": "duplicated long explanation", "Hashes": "irrelevant hash"}
    original = event(raw)
    chunk = next(chunk_events([original]))
    for key in ("SourceImage", "TargetImage", "GrantedAccess", "CallTrace"):
        assert f"{key}: {raw[key]}" in chunk.text
    assert "Message:" not in chunk.text
    assert "Hashes:" not in chunk.text
    assert original.raw["Message"] == raw["Message"]
    chunk.validate()


@pytest.mark.parametrize("fields", [
    {"EventID": 1, "CommandLine": "comsvcs.dll MiniDump", "ParentProcessId": "6100"},
    {"EventID": 7, "ImageLoaded": "comsvcs.dll"},
    {"EventID": 11, "TargetFilename": "lsass-comsvcs.dmp"},
    {"EventID": 13, "TargetObject": "registry key", "Details": "value"},
])
def test_behavior_fields_survive(fields):
    text = format_event(event(fields))
    for key, value in fields.items():
        assert f"{key}: {value}" in text


def test_ids_trace_original_positions_and_text_excludes_capture_id():
    chunks = list(chunk_events([event({}), event({})]))
    assert [chunk.chunk_id for chunk in chunks] == ["trial:line:000001", "trial:line:000002"]
    assert all("trial" not in chunk.text for chunk in chunks)
    assert format_event(event({"TargetImage": "lsass.exe", "SourceImage": "rundll32.exe"})) == \
        format_event(event({"SourceImage": "rundll32.exe", "TargetImage": "lsass.exe"}))


def test_unreviewed_fields_and_event_types_are_rejected():
    with pytest.raises(ValueError, match="Unreviewed"):
        format_event(event({"attack_mappings": "secret answer"}))
    with pytest.raises(ValueError, match="Unsupported"):
        format_event(event({"EventID": 999}))
    with pytest.raises(ValueError, match="one complete capture"):
        list(chunk_events([event({}), event({}, capture="other")]))


def test_eventlog_message_keeps_action_without_structured_behavior_field():
    record = event({"SourceName": "Microsoft-Windows-Eventlog", "EventID": 1102,
                    "Message": "The audit log was cleared."})
    assert "Message: The audit log was cleared." in format_event(record)
