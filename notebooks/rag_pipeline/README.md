# RAG pipeline walkthrough and development log

Started 2026-10-11 with Xin. This document records our understanding, proposed development steps,
and verified progress. It follows the trial's documentation pattern; implementation belongs in
`src/attack_rag/`, rather than a second pipeline inside this folder.

## Read the trial first

- [Current pipeline status](../../docs/PIPELINE_STATUS.md): latest milestones, build locations and next steps.
- [Cleaned-event handoff](../../docs/CLEANED_EVENT_SPEC.md): original proposal; cleaner and adapter now implement the envelope path, with decisions still requiring team review.
- [Teammate setup guide](../../docs/PIPELINE_SETUP.md): reproduce the local trial pipeline on Mac/Linux or Windows.
- [Pilot exercise notes](NOTES.md): measured chunking/token-audit findings and remaining limitations.
- [Chunking examples](CHUNKING_EXAMPLES.md): three complete trial events beside their generated text and metadata.
- [Chunking policy record](../../docs/CHUNKING_POLICY.md): current field choices, grouping, limitations and revision history.
- [Trial checklist](../trial/README.md): what the feasibility trial set out to do.
- [Trial findings](../trial/NOTES.md): data inspection, label schema, baseline and Qwen timing.
- [Reviewed queries](../trial/queries.json): the final trial questions; use these rather than the raw drafts.
- [Qwen timing script](../trial/step6_qwen_timing.py): how the trial supplied evidence to Qwen.
- [Design decisions](../../docs/DECISIONS.md): team decisions and unresolved research choices.

The trial used one Windows capture, SDWIN-201018195009, containing 184 JSON Lines events.
Its supplied capture-level label is T1003.001. Events have different fields and are not in time order.
The keyword prototype ran and Qwen fit on a Kaggle T4. Qwen received the first five events within
a token budget and returned incorrect technique IDs. This was a timing/feasibility test, not a
completed RAG experiment or the final seeded-random no-retrieval comparison.

## Scope and terminology

Our current project evaluates technique attribution over recorded captures. Continuous live-log
monitoring and alerting would require additional design and evaluation.

An event is one JSON object; fields are its keys and values. A capture is a recording of a scenario,
including attack, supporting and background activity. Do not assume every event is malicious or
that every capture has exactly one technique. The YAML metadata supplies capture-level ground truth.
A chunk is the text unit we embed and retrieve; it may contain one event or several related events.

Start with the trial capture. Expansion to other captures depends on the dataset audit and a
team-agreed selection; handling the entire OTRF repository is not an assumed requirement.

## Data flow

```text
Index preparation:
raw log file -> parse events -> format useful evidence -> chunks
              -> pretrained MiniLM embeddings -> persistent Chroma collection

Question answering:
question + capture selection -> query embedding -> capture-filtered top-k chunks
                            -> question + evidence prompt -> Qwen -> predicted technique IDs

Evaluation, separately:
metadata YAML -> expected technique IDs -> compare with predictions -> precision / recall / F1
```

Raw logs are the input to indexing. A question is the input to retrieval. We can index several
captures together, but search only the selected capture for each evaluation example.
Capture IDs may be internal search filters; they must not enter the model prompt.

MiniLM is a pretrained embedding model: using it to produce vectors does not require training it.
Chroma stores and searches those vectors. Local embedding and retrieval can run on the Mac;
Qwen generation is planned for the agreed Kaggle environment. LoRA is an optional later
generation-model fine-tuning experiment, separate from this first milestone.

## Development steps

| Step | Work | Evidence of completion |
| --- | --- | --- |
| 1. Rebuild trial input | Download the pinned archive; verify the recorded checksum and event count. | Reproducible local input with source provenance. |
| 2. Parse | Read JSON Lines into the existing LogEvent contract; preserve raw events and source locations. | All 184 events parse; malformed input has an understandable error. |
| 3. Format and chunk | Produce useful text from varying event schemas. Pilot one event per chunk, subject to team review. | Inspect examples with process, command-line, target and time evidence. |
| 4. Embed and store | Use all-MiniLM-L6-v2 and Chroma through the existing retrieval interfaces. | Index can be reopened and queried without rebuilding it. |
| 5. Retrieve | Embed a reviewed trial question and return top-k chunks from its selected capture. | Returned text, scores and original-event references can be inspected. |
| 6. Connect Qwen | Build the evidence prompt and run generation in the reference environment. | Predictions recorded with configuration, prompt and run information. |
| 7. Compare systems | Run keyword, seeded-random no-retrieval and RAG conditions under the agreed protocol. | Comparable evaluation outputs; optional LoRA follows only if approved and feasible. |

First milestone: steps 1–5, ending with retrieved evidence that we can trace back to raw events.
It tests ingestion and retrieval without requiring Qwen on the Mac.

## Choices still to settle

- Field formatting and final chunking strategy: single events, time windows or related process events.
- Timestamp interpretation: inspect conflicting timestamp fields before normalizing or ordering them.
- Retrieval k, similarity metric, embedding choice and context budget; record settings for each run.
- Capture selection, data splits and query protocol, including the trial's advisory candidate lists.

Keep source logs intact. Exclude answer-revealing dataset metadata, labels and archive titles from
retrieved text and prompts. Preserve legitimate evidence inside events, such as command lines and
observed file paths. The existing metadata guard alone does not prove text is free of leakage.

A high similarity score does not establish that a chunk is malicious. Inspect whether retrieved
evidence helps answer the question. The six comsvcs events listed in the trial notes are useful
examples, but are not an exhaustive event-level ground-truth set.

## Progress log

| Date | Progress | Verification / remaining work |
| --- | --- | --- |
| 2026-10-10 | Local project environment prepared; Chroma and sentence-transformers imports checked. | Existing tests: 36 passed, 1 expected failure. Local packages are not the pinned reference environment for reported results. |
| 2026-10-11 | Trial documentation reviewed; scope, terminology and first retrieval milestone documented here. | Core parsing, chunking, retrieval and pipeline modules still contain stubs. No new RAG result yet. |

Append concrete findings as each step runs. Add a separate NOTES.md when we have measured retrieval
results or failures to preserve. Do not mark proposed settings as settled team decisions.

### Trial parsing milestone — 2026-10-11

Run from the repository root:

```sh
.venv/bin/python scripts/download_trial_capture.py
.venv/bin/python -m pytest -q -p no:cacheprovider
```

The downloader uses the pinned trial URL, verifies the archive SHA-256, checks its ZIP member,
and extracts to ignored `data/raw/trial/`. Existing differing logs are rejected rather than overwritten.
Verified: 184 events, 148 Sysmon / 36 Security, 88 distinct fields. Tests: 42 passed, 1 existing
expected failure. Rows 1, 17 and 107 are printed for inspection.

`parse_capture()` preserves raw fields and file order, copies TimeCreated, SourceName and Hostname
when strings, and rejects malformed JSON, blank lines and non-object records with a source line.
It reads no YAML. Source line is the 1-based position in the parser output; no new schema field
was introduced. Downstream code must retain that position before filtering or sorting events.
This pilot does not normalize timestamps or generalize field mappings to all dataset formats.
Next: inspect representative event types and agree on a compact event formatting/chunking pilot.

### Event chunking pilot — 2026-10-11

Implemented `ingest/chunk.py`: one original-order event per chunk, with a deterministic ID
whose suffix identifies the source line. Chunk text excludes the capture ID; index metadata
uses only the existing allowed keys. Always chunk a complete capture before filtering/sorting.

Retained fields cover process creation/termination, process access, DLL loading, file creation,
registry changes, object handles and network activity, including process IDs/GUIDs, parent links,
command lines, paths, access masks and full call traces. Both timestamp fields remain unchanged.
Omitted fields: Message (usually repeats structured fields), Company, Product, FileVersion,
Description, OriginalFileName, Hashes and RuleName. Eventlog 1102 keeps Message because its
action lacks a structured field. These exclusions are a pilot choice, not universally noise:
hashes, descriptions and detection-rule names may be useful in other captures. Raw events remain intact.
Unknown fields or source/event-type combinations raise an error for review before indexing.
This is deliberately limited to the inspected trial formats, not a general Mordor cleaner.

Run `PYTHONPATH=src .venv/bin/python scripts/preview_trial_chunks.py` from the repo root.
It saves 184 chunks to ignored `data/processed/trial/event_chunks.jsonl` and prints source
rows 1, 17, 74, 75, 83 and 107. This is a preview; it has not embedded or indexed anything.
One-event grouping remains provisional under D9. Identifier replacement remains open under D22;
real trial host/user names are retained so existing queries match. Resolve before the full index.
For a fair final comparison, coordinate event formatting and context budgets for both model arms.

### Embedding token audit — 2026-10-11

`PYTHONPATH=src .venv/bin/python scripts/audit_chunk_tokens.py` loads pretrained MiniLM on CPU
and counts all chunk tokens without truncation, including special tokens. Configured limit: 256.
Results: minimum 108, median 196.5, maximum 862 tokens; 74/184 chunks exceed the limit.
Report: ignored `data/processed/trial/embedding_token_audit.json`.
No embeddings or Chroma index created. Next: choose/document overflow handling and re-audit
before indexing. See [chunking policy](../../docs/CHUNKING_POLICY.md) for details.

### Token-bounded splitting — 2026-10-11

Implemented `ingest/token_split.py` and `scripts/split_trial_chunks.py`. Policy trial-event-v2
keeps fitting events unchanged and splits oversized ones with repeated source/event/process
context and deterministic part IDs. Exact original formatted text is reconstructable from
the parts after removing repeated prefixes; spans are recorded in local split provenance.
184 events → 418 chunks; 74 events split, 110 unchanged. Repeat tokenizer audit: 73–256 tokens,
median 210.5, zero oversized parts. Tests: 53 passed, 1 existing expected failure.
Final local input for embedding: `data/processed/trial/embedding_chunks.jsonl`.
No vectors/index created yet. Next: add an embedding-boundary length guard, create vectors,
then build and test the capture-filtered Chroma index. Partial-event/sequence retrieval remains
a limitation to inspect once retrieval runs.

### Local embeddings and retrieval — 2026-10-11

Generated 418 normalized 384-dimensional MiniLM vectors on CPU, indexed them in persistent
Chroma, reopened it and queried with capture filtering. Repeat indexing preserves 418 records.
The embedding boundary rejects over-limit text. Tests: 56 passed, 1 existing expected failure.
Top-5 results for reviewed queries P1 and I3 did not include the clear LSASS dump sequence;
retrieval quality still needs work. No Qwen calls or attribution scores yet.
See [NOTES](NOTES.md) for exact results, reproduction commands and limitations.
