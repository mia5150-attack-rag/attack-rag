# Chunking policy record

## Current cleaned-data path — cleaned-expanded-v1 (2026-11-01)

Subsequent retrieval/context experiments and their rationale/regressions are tracked in
[RETRIEVAL_IMPROVEMENT_LOG](RETRIEVAL_IMPROVEMENT_LOG.md). E1/E2 do not change this chunking
policy, embeddings or default retrieval behavior; experimental gains are not policy adoption.

Keep the original trial policies below as historical experiment records. They still describe
the legacy trial scripts, but their field limits, line-based IDs and counts are not the
current full-selection policy. Nothing has been deleted or retroactively presented as final.

| Aspect | Current behavior |
| --- | --- |
| Input | Michael's cleaned-event-v1 envelopes, not raw logs. Local rebuild: 66 captures / 798,782 retained events. |
| Field selection | Expanded FIELD_POLICY recommendations; exact ordered list is EXPANDED_EVIDENCE_FIELDS in ingest/chunk.py, backed by ingest/field_policy.py. |
| Event types | The trial-only source/EventID restriction does not apply to cleaned envelopes. All retained records pass structural formatting checks. |
| Event identity | event:<event_key>, checked against capture/archive digest/member index/original line. Ordering and deduplication no longer renumber IDs. |
| Part identity | Oversized events add :part:<number>; fitting events retain their original event-key ID. |
| Canonical fields | Index metadata uses the cleaner's canonical timestamp/source/host/EventID. Observed retained field values remain unchanged in text; missing common context can be filled from canonical values. |
| Token limit | MiniLM's measured 256-token limit includes special tokens. The embedding boundary checks every input before encoding. |
| Repeated context | At most 128 tokenizer tokens, selected deterministically from the existing context fields. An overlong header field is omitted from the repeated context only; its original evidence remains in the body. |
| Evidence preservation | Parts reconstruct the entire formatted event after repeated prefixes are removed. This does not restore fields omitted by the field policy. |
| Provenance | Separate batch provenance sidecars retain event key, original source reference, character spans, prefix and token count. Source paths/IDs are not added to searchable text or index metadata. |
| Indexing | Bounded 128-part batches, pinned cached MiniLM snapshot, normalized vectors, persistent cosine Chroma, identity-specific collection and checkpoint files. |

Verified integration cases: Michael's fixture has 10 events → 16 parts; the cleaned trial has
175 events → 388 parts, 68 split events. The earlier raw trial's 184 events → 418 chunks remain
valid historical results. Nine trial duplicates were removed by cleaning; the new context
budget and expanded formatting can also change part boundaries/counts.

Both integration indexes reopened for capture-filtered search. At the original November 1
snapshot, full indexing was running; update 2026-11-07: the local full-selection index is complete,
not a reported Kaggle build. See [PIPELINE_STATUS](PIPELINE_STATUS.md) for the latest
recorded snapshot and how to inspect live completion. Code/tests are recorded alongside this
policy; final D9/team decisions are not silently adopted by this implementation.

Remaining limitations: retrieving only some parts/events, potentially useful omitted fields,
ranking effects of repeated context, and no demonstrated attribution improvement. Generic
background-word contamination and exact-identifier matching still need analysis. Full data
formatting success is not a retrieval-quality or semantic-cleaning audit.

## Canonical timestamp metadata follow-up — 2026-11-08

Timestamp follow-up (2026-11-08): D36 option A is now settled. See
[timestamp policy](TIMESTAMP_OFFSETS.md) and [Kaggle D36 runbook](KAGGLE_D36_RUN.md).
It changes canonical index timestamps, not this field allowlist, text formatter,
256/128-token splitting or retrieval ranking policy. The separate migration rejects
any changed text/part IDs, verifies vectors are unchanged and removes timestamp metadata
when the canonical time is unresolved; it does not remove the event. The index manifest
adds `timestamp_policy: D36-option-A-v1` and the offset-table hash. Original time fields
remain in evidence, so Qwen-context integration must distinguish them from canonical
metadata; frozen query windows are not silently shifted. This does not adopt the
service-field experiment below.

## Separate experimental service-field variant — 2026-11-07

Default `cleaned-expanded-v1` is unchanged. Experimental script
`scripts/build_service_field_variant.py` appends nonempty ServiceFileName/ImagePath under a
separate manifest policy `cleaned-expanded-v1+service-paths-experimental-v1`. All seven dev
captures are considered generically; only four events change. Separate copied databases
reuse 276,224 unchanged vectors; four changed chunks are re-embedded with the existing
256/128-token splitting rules. Original indexes and their provenance remain intact.

Counts, source hashes, changed-text round-trips and seven fresh scoped smoke searches pass.
This is not an adopted allowlist change or a measured retrieval/accuracy improvement.
Two new chunks are roughly 5,500 characters despite fewer than 200 MiniLM tokens; measure
actual Qwen tokens before generation. E7/E8 search tests use unchanged baseline text, NOT
this variant, to keep retention and search changes separate. See the improvement log and
[declared protocol](E7_E8_EXPERIMENT_PROTOCOL.md); field/time review remains pending.

## Historical trial record — trial-event-v1 / trial-event-v2

Historical policy: `trial-event-v2` (recorded in split provenance; not stored in original run manifests).
The original formatting/grouping sections below describe v1; the v2 section specifies its
token-bounded subdivision. Field selection is unchanged.
Recorded: 2026-10-11. Status: implemented pilot, pending team review.
Exercise findings: [pipeline NOTES](../notebooks/rag_pipeline/NOTES.md).
Worked v1/v2 examples: [CHUNKING_EXAMPLES](../notebooks/rag_pipeline/CHUNKING_EXAMPLES.md).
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
   Token-length measurement is complete for the MiniLM pilot (see below); overflow handling
   is still pending. Repeat the check if the model or chunk text changes.

### MiniLM token audit — 2026-10-11

Ran `PYTHONPATH=src .venv/bin/python scripts/audit_chunk_tokens.py` on the 184 saved chunks.
The locally loaded `sentence-transformers/all-MiniLM-L6-v2` exposes a configured
`max_seq_length` of 256. Counts include tokenizer special tokens and disable truncation.

| Measure | Result |
| --- | --- |
| Minimum | 108 tokens |
| Median | 196.5 tokens |
| Maximum | 862 tokens (source row 106) |
| Over the configured limit | 74 of 184 chunks (40.2%) |

Full per-chunk results are saved locally in ignored
`data/processed/trial/embedding_token_audit.json`. The audit loaded the pretrained model on
CPU but did not generate vectors or create an index. Model revision was not resolved in the
report; pin it before reported experiments. Results describe the local development environment.

Do not embed the current chunks with automatic truncation. Long-event handling and
incomplete-sequence retrieval remain separate issues.

### Pilot next step: split oversized events

Pilot step to split oversized events. Implementation and verification are
now complete for the trial (v2 below); this remains a pilot, not a final team decision under D9.

- Keep events that fit the embedding limit as single chunks.
- Split oversized event text into smaller parts without silently discarding formatted evidence.
  Prefer field boundaries where possible; a long individual field may also need splitting.
- Retain each part's original capture/source-line reference and a deterministic part identifier.
  Define the exact ID format during implementation, using the existing schema.
- Repeat sufficient event context in each part to make it understandable independently,
  such as event type, source and relevant process identifiers. Budget that context as part of
  the input length; choose and document the exact context fields during implementation.
- Count each final part with the selected embedding tokenizer, including special tokens.
  Every part must fit the configured limit (currently 256 for the MiniLM pilot).
- Re-run the full token audit before embedding or indexing. Verify that all original events
  remain traceable, formatted evidence is preserved across their parts, and no part is oversized.
  Record the new chunk count and measured lengths, and inspect split examples manually.

Splitting long events does not join evidence across different events. Related-event retrieval
or alternative grouping remains a separate experiment. Add a length guard at the embedding
boundary so later input or policy changes cannot silently introduce truncation.

## Revisions and open decisions

### Implemented token-bounded parts — trial-event-v2

Implementation: [token_split.py](../src/attack_rag/ingest/token_split.py), a separate step after
one-event formatting. Existing schema and parser/chunker interfaces are unchanged.
Fitting chunks retain their original text and ID. Oversized chunks have IDs
`<original chunk_id>:part:<three-digit number>` (larger numbers are not truncated).

Each split part repeats available TimeCreated, Hostname, SourceName, EventID, ProcessId,
ProcessID, NewProcessId, SourceProcessId, TargetProcessId, Image, ProcessName, NewProcessName,
SourceImage and TargetImage fields in an Event context block. Original field order is retained
within that block. Context includes process names so an access fragment can identify LSASS
without fetching another part. No capture ID or source-line identifier enters the text.

Evidence is partitioned into exact, contiguous character spans of the original formatted text,
preferring whole-line boundaries. If a field is too long, it spans parts; a part starting
inside that field includes a Continuation field label. Values are never decoded from token
IDs, normalized or truncated. Repeated context uses some of the token budget; if it leaves
no room for evidence, the splitter raises an error for review instead of dropping content.
The final length of every part is checked with the actual tokenizer, including special tokens.

`chunk_split_provenance.json` records each part's original chunk ID, source-text character
span and repeated prefix. Removing those prefixes and concatenating parts must reconstruct
each original formatted event exactly. This proves preservation of formatted text, not of
fields already omitted by v1. Provenance stays outside index metadata.

Run after rebuilding the original event chunks:

```sh
PYTHONPATH=src .venv/bin/python scripts/split_trial_chunks.py
PYTHONPATH=src .venv/bin/python scripts/audit_chunk_tokens.py --chunks data/processed/trial/embedding_chunks.jsonl --report data/processed/trial/embedding_parts_token_audit.json
```

Verified 2026-10-11: 184 events → 418 final chunks; 74 events split, 110 unchanged.
Minimum 73, median 210.5, maximum 256 tokens; zero oversized chunks. Exact reconstruction
verified for all 184 events. Tests: 53 passed, 1 existing expected failure. All outputs are
under ignored `data/processed/trial/`; no vectors or Chroma index have been created.

Remaining limitation: retrieval can return only some parts of an event, and repeated context
may affect ranking. Parts of one event are not independent observations. Evaluate evidence
coverage and consider sibling-part expansion on development data; it is not implemented.
The embedding boundary still needs its own length guard before vectors are generated.
Model revision remains unpinned; repeat checks whenever tokenizer/settings or text change.
The [chunking examples](../notebooks/rag_pipeline/CHUNKING_EXAMPLES.md) show both v1
event formatting and complete v2 split parts from a real process-access event.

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
| 2026-10-11 | trial-event-v2 | Split oversized formatted events with repeated context, part IDs and exact reconstruction spans. | Implemented; 418 chunks all fit MiniLM's 256-token limit. Team review/final D9 decision pending. |
