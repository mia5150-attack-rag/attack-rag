# Cleaned Events Integration Fixture (v1)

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
- `cleaned_sample.jsonl`: Retained output envelopes (10 events) matching `cleaned-event-v1`.
- `provenance.json`: Mapping of source coordinates `[capture_id, archive_sha256, member_index, line]`, duplicate aliases, and quarantined errors.
- `expected_report.json`: Reconciliation counts verifying `in (13) == retained (10) + dupes (1) + quarantined (1) + blank (1)`.

## Usage
Xin can adapt `attack_rag.ingest.chunk` to consume `cleaned_sample.jsonl` envelopes without waiting for full dataset generation.
