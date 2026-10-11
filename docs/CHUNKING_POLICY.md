# Chunking policy record

Policy version: `trial-event-v1` (documentation identifier; not yet stored in run manifests).
Recorded: 2026-10-11. Status: implemented pilot, pending team review.
Final grouping remains open under [D9](DECISIONS.md); this record does not settle it.

## Purpose and scope

Convert parsed log events into text units that can be embedded and retrieved, while preserving
useful evidence and a way to find the original event. Parsing preserves all raw fields;
formatting selects fields for the chunk; chunking determines which events belong together.

This version covers the inspected Windows trial capture SDWIN-201018195009: 184 events,
148 Sysmon and 36 Security-channel events. It is not a general policy for all Mordor captures.
Ground truth did not determine which events to keep: every event becomes a chunk.
The examples used to inspect formatting were selected with knowledge of the trial findings;
they demonstrate evidence preservation, not independently evaluated retrieval quality.

Implementation: [chunk.py](../src/attack_rag/ingest/chunk.py).
Input parser: [parse.py](../src/attack_rag/ingest/parse.py).

## Grouping and source references

- One complete event per chunk; no overlap, time grouping, process grouping or deduplication.
- Pass one complete capture in original file order, before filtering or sorting.
- ID format: `<capture_id>:line:<six-digit source line>`, for example
  `SDWIN-201018195009:line:000075`. Positions larger than six digits are not truncated.
- The suffix is the 1-based position in the input stream. It corresponds to a source line only
  when that stream comes directly from the parser. The parser rejects blank/invalid lines.
- Mixed capture IDs are rejected. Repeated ingestion/deduplication in Chroma is not implemented yet.

One-event chunks make source tracing straightforward and give us a simple retrieval pilot.
Their limitation is that an attack sequence is spread across several chunks. Retrieving one
event may omit its parent process or other supporting evidence.

## Text formatting and fields

Text uses `FieldName: value`, one selected field per line, in the stable order defined by
`EVIDENCE_FIELDS` in the implementation. Missing, null and empty-string values are omitted.
Other values, including `-`, zero, original timestamp strings and hexadecimal IDs, remain.
There is no truncation, timezone conversion, identifier replacement or added attack label.

| Evidence group | Examples retained | Reason |
| --- | --- | --- |
| Event context | TimeCreated, UtcTime, CreationUtcTime, Hostname, SourceName, Channel, EventID, EventType, Task | Identify source and recorded time without resolving timezone ambiguity. |
| User and session | User, SubjectUserName, SubjectUserSid, TargetUserName, domain/logon fields | Link activity to users and sessions. |
| Process and parent | Image, ProcessName, ProcessId, ProcessGuid, CommandLine, NewProcessName, parent fields | Preserve execution and parent-child evidence. |
| Process access | SourceImage, TargetImage, process IDs/GUIDs, GrantedAccess, CallTrace | Preserve who accessed which process and how. |
| DLL and files | ImageLoaded, signature fields, TargetFilename | Preserve module loading and file creation. |
| Registry and object access | TargetObject, Details, ObjectName, ObjectType, handle fields, AccessMask, AccessList | Preserve registry changes and object access. |
| Privileges and status | IntegrityLevel, MandatoryLabel, TokenElevationType, PrivilegeList, Status | Preserve permissions and outcomes. |
| Network | Application, SourceAddress/Port, DestAddress/Port, Protocol, Direction, filter/layer fields | Preserve network endpoints and connection context. |

This table groups examples; the exact complete allowlist is `EVIDENCE_FIELDS` in chunk.py.

| Omitted field | Pilot rationale / limitation |
| --- | --- |
| Message | Usually repeats structured evidence and adds long boilerplate. Exception: Microsoft-Windows-Eventlog 1102 retains its original Message because the action lacks a structured field. Other message-only evidence could be lost; inspect new captures before reuse. |
| Company, Product, FileVersion, Description, OriginalFileName | Reduce product/version text for this trial. These can be useful evidence elsewhere. Raw event Description is not automatically dataset-label leakage. |
| Hashes | Reduce long hash strings for this pilot; hash-based questions would require reconsidering this choice. |
| RuleName | Trial values are `-`; meaningful detection-rule names in other captures need review. |

## Supported formats and errors

| SourceName | EventIDs accepted |
| --- | --- |
| Microsoft-Windows-Sysmon | 1, 5, 7, 10, 11, 12, 13 |
| Microsoft-Windows-Security-Auditing | 4656, 4658, 4663, 4688, 4689, 4690, 5156, 5158 |
| Microsoft-Windows-Eventlog | 1102 |

Unknown field names or unsupported source/event combinations raise ValueError for inspection.
They are not silently discarded. This restricts vocabulary/types, but does not fully validate
every field value or guarantee that text contains no answer-revealing content.

## Index metadata and leakage precautions

Each chunk has capture_id and, when available, timestamp, log_source, host and event_id.
`event_id` is the Windows event type, not the unique source row. The row reference lives in chunk_id.
The existing `LogChunk.validate()` guard checks allowed metadata keys.

Dataset YAML, technique labels, scenario titles and archive paths are not input to the formatter.
Internal chunk/capture IDs must be excluded from the later Qwen prompt. Observed paths and commands
inside raw events remain legitimate evidence. Do not remove them merely because they describe the attack.
Identifier replacement is unresolved under D22; this trial retains host/user names so existing queries match.

## Reproduce and inspect

From the repository root, after preparing the local environment:

```sh
PYTHONPATH=src .venv/bin/python scripts/download_trial_capture.py
PYTHONPATH=src .venv/bin/python scripts/preview_trial_chunks.py
PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider
```

Preview output: ignored `data/processed/trial/event_chunks.jsonl`. Source logs remain unchanged.
The preview prints rows 1, 17, 74, 75, 83 and 107. This step performs no embedding or indexing.

Verified on 2026-10-11: 184 events produced 184 chunks. Summed raw JSON representations used
292,621 characters; formatted text used 125,520 characters, 57.1% fewer. These are character
counts, not original file bytes or model-token counts. Tests: 50 passed, 1 existing expected failure.
No retrieval accuracy or Qwen improvement has been measured for this policy.

## Limitations to check before indexing

1. **Incomplete sequences.** One-event retrieval may return only part of a related sequence.
   Trial source rows 107 (process launch), 76 (LSASS access) and 75 (dump-file creation)
   describe connected activity, but are separate chunks. Inspect whether retrieved results
   preserve enough supporting evidence. Consider related-event expansion or alternative
   grouping on development data if needed; neither is implemented in this pilot.
2. **Embedding input limits.** The inspected 184 chunk texts range from 302 to 1,801 characters
   (median 514). Character length does not establish token length. Before indexing, measure
   every chunk with the chosen embedding model's tokenizer, accounting for special tokens
   and its configured maximum sequence length. Report oversized chunks and choose an explicit
   handling policy before embedding them; do not allow silent truncation to remove evidence.
   Token-length measurement and overflow handling are still pending.

## Revisions and open decisions

Before extending to new captures, inspect their fields, event types and message-only evidence.
Before the full study, settle grouping (D9), identifier replacement (D22), embedding token limits,
long-chunk handling and context budgets. Coordinate formatting across RAG and no-retrieval arms
so a comparison does not inadvertently measure formatting differences.

Record each revision with date, field/grouping changes, rationale, affected captures and checks.
Rebuild derived chunks and indexes when the policy changes; add the policy identifier/hash to
run records before reported experiments. Do not select final settings against the frozen test split.

| Date | Version | Change | Status |
| --- | --- | --- | --- |
| 2026-10-11 | trial-event-v1 | One event per chunk, explicit trial Windows field list, Eventlog Message exception, original source-line IDs. | Implemented and tested; team review and final D9 decision pending. |
