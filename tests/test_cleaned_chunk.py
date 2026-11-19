"""What these tests check: turning cleaned events into log chunks and splitting long events into parts that fit
the embedding model (D9). They run without the project's capture data, a model or a GPU.
"""
import copy
import json
from pathlib import Path

import pytest

from attack_rag.ingest.chunk import (chunk_cleaned_event, chunk_events, read_cleaned_events,
                                     EXPANDED_EVIDENCE_FIELDS)
from attack_rag.ingest.clean import compute_event_key
from attack_rag.ingest.token_split import split_chunk

FIXTURE = Path(__file__).parent / "fixtures/cleaned_events_v1/cleaned_sample.jsonl"


def test_real_cleaning_fixture_provenance_metadata_and_policy():
    records = list(read_cleaned_events(FIXTURE))
    chunks = list(chunk_events(records))
    assert len(chunks) == len(records) == 10
    assert len({chunk.chunk_id for chunk in chunks}) == 10
    for chunk, record in zip(chunks, records):
        assert chunk.chunk_id == "event:" + record["event_key"]
        assert chunk.metadata.get("timestamp") == record["canonical"]["timestamp"]
        assert chunk.capture_id == record["capture_id"]
        assert record["capture_id"] not in chunk.text
        assert record["source"]["member_name"] not in chunk.text
        assert "mordorDataset" not in chunk.text
        assert "archive_sha256" not in chunk.text
        chunk.validate()
    assert all(field in EXPANDED_EVIDENCE_FIELDS for field in
               ("ScriptBlockText", "Payload", "PipeName", "DestinationIp", "ServiceName"))
    # Input position no longer determines IDs for cleaned records.
    assert [chunk.chunk_id for chunk in chunk_events(reversed(records))] == \
        [chunk.chunk_id for chunk in reversed(chunks)]


def test_expanded_powershell_fields_and_large_repeated_context():
    record = next(read_cleaned_events(FIXTURE))
    record = copy.deepcopy(record)
    record["event"] = {"ScriptBlockText": "Write-Output example " * 100,
                       "Payload": "forensic evidence", "Image": "C:" + "x" * 400}
    record["canonical"]["event_id"] = 4104
    record["canonical"]["log_source"] = "Microsoft-Windows-PowerShell"
    chunk = chunk_cleaned_event(record)
    assert "ScriptBlockText:" in chunk.text and "Payload: forensic evidence" in chunk.text
    parts = split_chunk(chunk, len, 256, context_token_budget=80)
    assert len(parts) > 1
    assert all(len(part.chunk.text) <= 256 for part in parts)
    assert "".join(part.chunk.text[len(part.prefix):] for part in parts) == chunk.text


def test_same_line_in_different_members_has_distinct_id():
    record = next(read_cleaned_events(FIXTURE))
    other = copy.deepcopy(record)
    other["source"]["member_index"] += 1
    source = other["source"]
    other["event_key"] = compute_event_key(other["capture_id"], source["archive_sha256"],
                                            source["member_index"], source["line"])
    assert chunk_cleaned_event(record).chunk_id != chunk_cleaned_event(other).chunk_id


def test_unknown_fields_and_corrupt_provenance_fail_with_line(tmp_path):
    record = next(read_cleaned_events(FIXTURE))
    record["event"]["attack_mappings"] = "must not embed"
    with pytest.raises(ValueError, match="Unreviewed"):
        chunk_cleaned_event(record)
    record["event_key"] = "bad-key"
    path = tmp_path / "invalid.jsonl"
    path.write_text(json.dumps(record) + "\n")
    with pytest.raises(ValueError, match="line 1: Event key"):
        list(read_cleaned_events(path))
