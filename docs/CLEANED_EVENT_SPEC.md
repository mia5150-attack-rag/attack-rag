# Cleaned-event handoff: draft for Michael and Xin

Recorded 2026-10-25. Status: proposal for review, not an implemented format or adopted team decision.
This bridges [CLEANING_WORKFLOW](CLEANING_WORKFLOW.md) and Xin's existing trial chunker.
It does not modify LogEvent, LogChunk or other shared interfaces.

## Goal

Produce a reproducible cleaned event stream that every experimental arm can consume, while
keeping raw source records and cleaning decisions traceable. Full-selection indexing should
wait until this handoff and the remaining cleaning choices are agreed.

## Proposed on-disk format

Write one JSON object per line to `data/processed/otrf/<capture_id>.jsonl`.
Use an envelope around event fields, so provenance is never mistaken for security evidence:

```json
{
  "schema_version": "cleaned-event-v1",
  "capture_id": "CAPTURE_EXAMPLE",
  "event_key": "opaque-stable-hash-of-source-reference",
  "source": {
    "archive_sha256": "archive-digest-from-manifest",
    "member_index": 0,
    "member_name": "original-log-member.json",
    "line": 75
  },
  "canonical": {
    "timestamp": null,
    "timestamp_field": null,
    "timezone_status": "unresolved",
    "timestamp_offset": null,
    "host": "HOST_EXAMPLE",
    "log_source": "Microsoft-Windows-Sysmon",
    "channel": "Microsoft-Windows-Sysmon/Operational",
    "event_id": 11
  },
  "event": {
    "Image": "C:\\Windows\\System32\\example.exe",
    "ProcessId": "1234",
    "TargetFilename": "C:\\Temp\\example.dmp"
  }
}
```

This abbreviated, synthetic example illustrates structure, not a real event or finalized
field policy. `event` holds all fields retained by the agreed cleaner, including original
timestamp fields. The immutable source archive remains authoritative for removed fields.
`canonical` provides convenient typed values without erasing original representations.

## Stable source identity

Proposed event key: `sha256` of a canonical JSON array containing
`[capture_id, archive_sha256, member_index, original_line_number]`, serialized as UTF-8 with
fixed separators. member_index is zero-based ZIP entry position; line is one-based.
Store member_name for human tracing, but exclude it from model-visible text. ZIP entry
position distinguishes even repeated member names. Archive digests must be verified first.

The source line is assigned before decoding/JSON filtering/deduplication, not from output
row number. Skipping an invalid event must never renumber subsequent source references.
If exact duplicates are removed, keep an external alias/provenance record for dropped source
references and their retained event. Do not merge distinct captures or archive members by default.

For derived chunks, propose opaque IDs based on event_key and deterministic part number.
Resolve the exact format before implementation; current trial line-based IDs remain unchanged.
Index metadata can still use the current allowed keys. Do not add source paths to its allowlist.

## Cleaning-to-chunking boundary

1. Cleaner verifies manifest inputs and writes cleaned events, provenance and a report.
2. A future adapter reads the envelope and maps event/canonical values to the existing
   ingestion structures. It must keep the source mapping separately; the current LogEvent
   schema has no source-reference field. Do not inject the envelope into LogEvent.raw.
3. Formatter reads reviewed event fields only. It must not embed source names, event_key,
   capture IDs, cleaning diagnostics or evaluation labels as event evidence.
4. Splitter enforces the selected embedding token limit and retains a mapping from each part
   to its source event. Retrieval may later expand sibling parts through that mapping.

The current trial formatter and chunk_events() cannot directly read this envelope. Its
allowlist and stream-position IDs need adaptation after review; this is not a drop-in schema.
Only labels/evaluation code reads published labels, decoy exclusions and expected answers.

## Choices still requiring agreement

Each row gives a suggested default, not an adopted decision. Michael and the team can accept,
amend or reject it; record the outcome and rationale before implementing it.

| Choice | Suggested default | Example / review point |
| --- | --- | --- |
| Provenance and event identity | Preserve capture, archive digest, ZIP member index/name and original line outside event evidence. Derive event_key as described above. | Member 0 line 75 and member 1 line 75 produce distinct keys. The source reference survives filtering and splitting. |
| Event versus canonical fields | Preserve retained source values in event; add typed equivalents in canonical. Do not overwrite the originals. | Source EventID is the string "10"; canonical.event_id is integer 10. |
| Multiple files per capture (D28) | Propose one capture as one evaluation unit, with all its selected files searchable under that capture. Preserve file/member distinctions. | A question scoped to capture A can retrieve from both its members, but each result maps to its own source. D28 remains proposed until agreed. |
| Invalid UTF-8 or JSON | Propose quarantining the affected line with a source reference and reason, preserving original bytes. Stop on archive integrity failure. Replacement decoding is an alternative requiring explicit approval and reporting. | Line 42 has invalid JSON: record it in quarantine; line 43 keeps source line 43, even if it becomes the next retained output event. Define line boundaries from bytes before decoding. |
| Timestamps | Preserve every original timestamp. Populate canonical time only when the source mapping/timezone is justified; otherwise leave null with timezone_status unresolved. | Conflicting TimeCreated and UtcTime values remain intact. Do not infer UTC from the machine running the cleaner. Agree precedence per supported source, not one blanket rule. |
| EventID and channel | Normalize known values using explicit mappings; flag unknown or invalid conversions for review. | EventID "10" becomes canonical 10; channel "security" becomes canonical "Security". Retain original spellings in event. |
| Collector fields | Strip reviewed collector artifacts, including dataset-identifying tags; report the rule. Do not globally remove keys merely because they are named host or port. | Collector tags ["mordorDataset"] are removed. Observed Hostname and DestPort remain evidence. Confirm other tag values before dropping them. |
| Exact duplicates | Initially compare original line payload bytes within one ZIP member, excluding the line terminator. Keep the first; record aliases and counts for later identical lines. | Identical lines 20 and 35: retain 20, record 35 → 20. Different whitespace/key order is not an exact duplicate under this rule; no cross-member merging. |
| Identifiers (D22) | Provisionally retain host/user names, following Michel's proposal, with the planned name-reuse checks and sensitivity analysis. | WORKSTATION5 remains consistent in events and question scope. Any future replacement must update both through one deterministic mapping. Team agreement is still pending. |
| Volume controls | Initially retain all valid nonduplicate event types; measure costs before considering additional filtering. | Keep process-access events even though they dominate volume; they may contain the relevant evidence. |

A source-level timestamp policy, quarantine details and the exact reviewed field mappings still
need definition. Accepting the envelope alone does not settle every cleaning rule.

## Requested sample for pipeline integration

After reviewing this specification, propose that the cleaning owners provide 10–20 representative
cleaned events, plus their source references and raw-to-cleaned pairs. This is an integration
fixture, not an evaluation set or a representative statistical sample of the whole dataset.
Choose by structure/event coverage, not by which examples make retrieval perform best.

| Include | What Xin will check |
| --- | --- |
| Process creation, process access, file, registry and network events where available | Adapter reads the envelope; reviewed evidence fields survive formatting. |
| Events from multiple members/files of a capture | Distinct stable IDs; source mapping is correct even when line numbers repeat. |
| A long command line, call trace or other long field | Token splitting preserves formatted evidence, repeats context and meets the model limit. |
| String EventID, channel-case variation and ambiguous timestamp examples | Canonical values follow the agreed mapping; original representations remain available. |
| Exact duplicates and malformed JSON/UTF-8, preferably synthetic fixtures | Reports/aliases/quarantine match expected outcomes and counts reconcile. Invalid records are not inserted as normal cleaned events. |
| Collector artifacts versus legitimate host/network fields | Reviewed artifacts are removed while real host and connection evidence remains. |

Suggested fixture bundle (paths/names are proposals, not existing files):

```text
tests/fixtures/cleaned_events_v1/
  raw_sample.jsonl          valid source examples; synthetic cases clearly marked
  invalid_sample.bin        optional byte-level malformed-input fixture
  cleaned_sample.jsonl      envelope records for retained events
  provenance.json           source references, duplicate aliases and quarantine references
  expected_report.json      agreed counts, transformations and error reasons
  README.md                 provenance, policy version and expected behavior
```

Use real immutable archive/member/line references for real examples; give synthetic fixtures
explicit synthetic identities rather than pretending they came from the dataset. Keep scenario
titles and label-derived answers out of the adapter/chunker inputs. The agreed fixture can be
committed for team reproduction; full generated cleaned data remains under ignored data/processed/.

First test the fixture through adapter → formatter → splitter → embeddings → Chroma and verify
source tracing and capture filtering. Whether retrieval supplies useful evidence, and whether
Qwen answers correctly, require separate evaluation; this sample cannot establish either.

## First implementation acceptance checks

- Verify source bytes against the manifest and exercise one multi-member archive.
- Every retained event and derived part maps to an original capture/archive/member/line.
- Each source member's counts reconcile: input lines = retained events + duplicates dropped
  + invalid/quarantined lines + explicitly classified non-events (for example blank lines).
- Reports name the cleaning policy/version and all changes; a rerun produces identical
  event keys, ordering and content for identical inputs and settings.
- All experimental arms use the same cleaned event stream. Formatter and token splitting
  choices must be coordinated across arms, not used to give RAG extra evidence.
- No source paths or label-derived values leak into searchable text or prompts; retain
  actual observed command lines and file paths as legitimate event evidence.

Implement initially on structural fixtures and the trial capture. Choose additional development
captures with the team before examining retrieval results; do not tune on a frozen test split.
The separate pending decoy/anchor spot check is required before freezing evaluation queries;
this handoff does not complete it.

**Update 2026-11-08 (D36, proposed):** `canonical.timestamp_offset` is `null` for UtcTime and unresolved events, and `{"seconds": n, "status": "measured" | "unmeasured"}` when an `@timestamp` was shifted by, or nulled for lack of, a measured per-(capture, host) offset. See `docs/TIMESTAMP_OFFSETS.md`.
