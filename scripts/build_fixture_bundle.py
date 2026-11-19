"""Role in the study: builds the small made-up data set that the tests of the cleaning step run on. Tooling; it
touches no project data.

Generate the tests/fixtures/cleaned_events_v1 fixture bundle.

Follows docs/CLEANED_EVENT_SPEC.md requirements for team integration testing.
Uses standard Windows event logs from the trial capture (SDWIN-201018195009) and
multi-archive capture (SDWIN-220708104215).
"""
from __future__ import annotations

import csv
import hashlib
import json
import zipfile
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from attack_rag.ingest.clean import (
    compute_event_key,
    extract_canonical,
    strip_collector_artifacts,
    SCHEMA_VERSION,
)

RAW_DIR = Path("data/raw/otrf")
FIXTURE_DIR = Path("tests/fixtures/cleaned_events_v1")


def get_raw_line(manifest_map, capture_id, line_target, member_match=None):
    row = manifest_map[capture_id]
    with zipfile.ZipFile(RAW_DIR / row["file"]) as zf:
        for idx, m in enumerate(zf.infolist()):
            if m.filename.startswith("__MACOSX"):
                continue
            if member_match and member_match not in m.filename:
                continue
            text = zf.read(m).decode("utf-8-sig", errors="replace")
            for l_no, line in enumerate(text.splitlines(), start=1):
                if l_no == line_target:
                    return {
                        "capture_id": capture_id,
                        "archive_sha256": row["sha256"],
                        "member_index": idx,
                        "member_name": m.filename,
                        "line": l_no,
                        "raw_json": line,
                    }
    raise ValueError(f"Line {line_target} not found in {capture_id}")


def main():
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    manifest_rows = list(csv.DictReader(open(RAW_DIR / "MANIFEST.csv", encoding="utf-8")))
    m_by_id = {r["capture_id"]: r for r in manifest_rows}

    # Gather real events from trial and multi-archive captures
    candidates = []

    # 1. Sysmon 1 (Process Create) - Trial capture
    candidates.append(get_raw_line(m_by_id, "SDWIN-201018195009", 107))
    # 2. Sysmon 10 (Process Access to lsass) - Trial capture
    candidates.append(get_raw_line(m_by_id, "SDWIN-201018195009", 58))
    # 3. Sysmon 11 (File Create) - Trial capture
    candidates.append(get_raw_line(m_by_id, "SDWIN-201018195009", 63))
    # 4. Sysmon 13 (Registry modification) - Trial capture
    candidates.append(get_raw_line(m_by_id, "SDWIN-201018195009", 42))
    # 5. Security 4688 (Process creation) - Trial capture
    candidates.append(get_raw_line(m_by_id, "SDWIN-201018195009", 17))
    # 6. Security 5156 (Network permitted) - Trial capture
    candidates.append(get_raw_line(m_by_id, "SDWIN-201018195009", 28))
    # 7. Collector artifacts (tags: ["mordorDataset"], host, port, @version, SourceModuleName)
    candidates.append(get_raw_line(m_by_id, "SDWIN-190301174830", 56))
    # 8. Channel lowercase "security"
    candidates.append(get_raw_line(m_by_id, "SDWIN-190301174830", 21))

    # 9 & 10: Multi-archive capture SDWIN-220708104215 (files 1 and 2)
    multi_rows = [r for r in manifest_rows if r["capture_id"] == "SDWIN-220708104215"]
    c9 = get_raw_line({multi_rows[0]["capture_id"]: multi_rows[0]}, "SDWIN-220708104215", 1)
    c10 = get_raw_line({multi_rows[1]["capture_id"]: multi_rows[1]}, "SDWIN-220708104215", 1)
    candidates.append(c9)
    candidates.append(c10)

    # 11. Synthetic duplicate of item 3 (Sysmon 11) within same source context
    c11 = dict(candidates[2])
    c11["line"] = 200 # Appears later in the member
    c11["is_duplicate"] = True

    # 12. Synthetic invalid JSON line
    c12 = {
        "capture_id": "SDWIN-201018195009",
        "archive_sha256": candidates[0]["archive_sha256"],
        "member_index": 0,
        "member_name": candidates[0]["member_name"],
        "line": 9999,
        "raw_json": '{"EventID": 10, "broken_json": ',
        "is_invalid_json": True,
    }

    # 13. Synthetic blank line
    c13 = {
        "capture_id": "SDWIN-201018195009",
        "archive_sha256": candidates[0]["archive_sha256"],
        "member_index": 0,
        "member_name": candidates[0]["member_name"],
        "line": 10000,
        "raw_json": "",
        "is_blank": True,
    }

    all_fixture_items = candidates + [c11, c12, c13]

    # Write raw_sample.jsonl
    raw_sample_path = FIXTURE_DIR / "raw_sample.jsonl"
    with raw_sample_path.open("w", encoding="utf-8") as f:
        for item in all_fixture_items:
            f.write(item["raw_json"] + "\n")

    # Write invalid_sample.bin (malformed UTF-8 bytes)
    invalid_bin_path = FIXTURE_DIR / "invalid_sample.bin"
    invalid_bin_path.write_bytes(b'{"EventID": 1, "bad_utf8": "\xff\xfe\xfd"}\n')

    # Process and build cleaned_sample.jsonl, provenance.json, expected_report.json
    cleaned_envelopes = []
    source_references = []
    duplicate_aliases = {}
    quarantined = []
    seen_payload_hashes = {}

    collector_stripped_count = 0
    retained_count = 0
    dupes_count = 0
    quarantine_count = 0
    blank_count = 0

    for item in all_fixture_items:
        cid = item["capture_id"]
        sha = item["archive_sha256"]
        midx = item["member_index"]
        mname = item["member_name"]
        lno = item["line"]
        raw_text = item["raw_json"]
        raw_bytes = raw_text.encode("utf-8")
        event_key = compute_event_key(cid, sha, midx, lno)

        sref = {
            "archive_sha256": sha,
            "member_index": midx,
            "member_name": mname,
            "line": lno,
        }
        source_references.append({
            "event_key": event_key,
            "capture_id": cid,
            "source": sref,
        })

        if item.get("is_blank"):
            blank_count += 1
            continue

        if item.get("is_invalid_json"):
            quarantine_count += 1
            quarantined.append({
                "event_key": event_key,
                "source": sref,
                "reason": "invalid_json: Unterminated string or malformed object",
                "snippet": raw_text[:80],
            })
            continue

        raw_obj = json.loads(raw_text)
        payload_hash = hashlib.sha256(raw_bytes.strip()).hexdigest()

        if item.get("is_duplicate") or payload_hash in seen_payload_hashes:
            retained_k = seen_payload_hashes[payload_hash]
            dupes_count += 1
            duplicate_aliases[event_key] = retained_k
            continue

        seen_payload_hashes[payload_hash] = event_key

        cleaned_event, stripped = strip_collector_artifacts(raw_obj)
        collector_stripped_count += stripped
        canonical = extract_canonical(raw_obj)

        envelope = {
            "schema_version": SCHEMA_VERSION,
            "capture_id": cid,
            "event_key": event_key,
            "source": sref,
            "canonical": canonical,
            "event": cleaned_event,
        }
        cleaned_envelopes.append(envelope)
        retained_count += 1

    # Write cleaned_sample.jsonl
    cleaned_sample_path = FIXTURE_DIR / "cleaned_sample.jsonl"
    with cleaned_sample_path.open("w", encoding="utf-8") as f:
        for env in cleaned_envelopes:
            f.write(json.dumps(env) + "\n")

    # Write provenance.json
    provenance_path = FIXTURE_DIR / "provenance.json"
    provenance_data = {
        "policy_version": SCHEMA_VERSION,
        "source_references": source_references,
        "duplicate_aliases": duplicate_aliases,
        "quarantined": quarantined,
    }
    with provenance_path.open("w", encoding="utf-8") as f:
        json.dump(provenance_data, f, indent=2)

    # Write expected_report.json
    expected_report_path = FIXTURE_DIR / "expected_report.json"
    total_lines = len(all_fixture_items)
    report_data = {
        "policy_version": SCHEMA_VERSION,
        "total_lines_read": total_lines,
        "retained_events": retained_count,
        "duplicates_dropped": dupes_count,
        "quarantined": quarantine_count,
        "blank_lines_skipped": blank_count,
        "collector_fields_stripped": collector_stripped_count,
        "reconciled": total_lines == (retained_count + dupes_count + quarantine_count + blank_count),
    }
    with expected_report_path.open("w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)

    # Write README.md
    readme_path = FIXTURE_DIR / "README.md"
    readme_content = f"""# Cleaned Events Integration Fixture (v1)

This fixture bundle bridges `docs/CLEANING_WORKFLOW.md` and `docs/CLEANED_EVENT_SPEC.md`
for integration testing with Xin's chunker and vector store.

## Files
- `raw_sample.jsonl`: 13 raw event lines covering:
  - Process creation (Sysmon 1, Security 4688)
  - Process access (Sysmon 10 with call trace)
  - File modification (Sysmon 11)
  - Registry modification (Sysmon 13)
  - Network connection (Security 5156)
  - Channel casing variation (`security` vs `Security`)
  - Mordor collector artifacts (`tags: ["mordorDataset"]`, `host`, `port`, `@version`, `SourceModuleName`)
  - Multi-archive capture events (`SDWIN-220708104215` members 1 and 2)
  - Synthetic exact duplicate (line 11 duplicates line 3)
  - Synthetic invalid JSON (line 12)
  - Synthetic blank line (line 13)
- `invalid_sample.bin`: Malformed byte fixture containing invalid UTF-8 bytes for quarantine testing.
- `cleaned_sample.jsonl`: Retained output envelopes (10 events) matching `{SCHEMA_VERSION}`.
- `provenance.json`: Mapping of source coordinates `[capture_id, archive_sha256, member_index, line]`, duplicate aliases, and quarantined errors.
- `expected_report.json`: Reconciliation counts verifying `in ({total_lines}) == retained ({retained_count}) + dupes ({dupes_count}) + quarantined ({quarantine_count}) + blank ({blank_count})`.

## Usage
Xin can adapt `attack_rag.ingest.chunk` to consume `cleaned_sample.jsonl` envelopes without waiting for full dataset generation.
"""
    readme_path.write_text(readme_content, encoding="utf-8")
    print(f"Fixture bundle generated successfully in {FIXTURE_DIR}")


if __name__ == "__main__":
    main()
