# Guide to the six index-identity files

Written 2026-12-06 (Michel, with an AI assistant). It closes handoff item 31 without editing the files.

## Why these six files have no rewritten comments

On 19 November the comments in the repository were rewritten for a human reader, in the words of the proposal and
the report (`docs/GLOSSARY.md`, D39). Six files were left as their authors wrote them:

- `src/attack_rag/ingest/chunk.py`
- `src/attack_rag/ingest/field_policy.py`
- `src/attack_rag/ingest/token_split.py`
- `src/attack_rag/ingest/index_runtime.py`
- `src/attack_rag/retrieval/embed.py`
- `scripts/index_cleaned_otrf.py`

The reason is reproducibility. The index build records the SHA-256 of each of these files in the identity of the
index it produces, and the identifier of an index is a hash of that identity. Two things follow.

1. An index rebuilt from an edited file, even one with only a comment changed, gets a different identifier from the
   indexes used in the report (test index `fa10450efb3ce959`, development index `34e71f6f168516b1`).
2. `scripts/verify_d36_source_compatibility.py` requires the five source files to match, byte for byte, the versions
   that built the development index. It accepts a comment-only difference in `ingest/clean.py` and in no other file.

On 2026-12-06 the six files are identical to their versions at the test-index build (commit `9ced661`) and at the
test run (commit `4751495`). This guide gives the reader what the comments would have given, and leaves that
position intact.

## How the six files fit together

These files turn cleaned events into the vector index that the two retrieval conditions search (report
Section 3.2). The report calls the search over this index "vector search". The steps are:

1. `scripts/index_cleaned_otrf.py` reads the cleaned events of the selected captures.
2. `ingest/chunk.py` turns each event into one log chunk: a block of text made of the event's evidence fields. The
   fields that count as evidence are listed in `ingest/chunk.py` and `ingest/field_policy.py`.
3. `ingest/token_split.py` splits a chunk that is too long for the embedding model into parts. The report says
   "part" for a unit in the index, whether it is a whole event or a piece of one.
4. `retrieval/embed.py` turns each part into a vector with all-MiniLM-L6-v2.
5. The script stores the vectors in a Chroma vector store and writes the manifest that identifies the index.
6. `ingest/index_runtime.py` supplies the checks on which captures may be indexed and on which machine.

No label enters at any step. The files read cleaned events and the split file only (D4, report Section 3.1).

## File by file

### `src/attack_rag/ingest/chunk.py`

Place in the study: it writes the text of each log chunk, which is what the embedding model reads and what the
language model later sees as evidence. It implements the one-event-per-chunk policy (D9, `docs/CHUNKING_POLICY.md`).

| Name | What it does |
| --- | --- |
| `EVIDENCE_FIELDS` | The 80 Windows event fields kept as evidence in the trial, in a fixed order, so the text of a chunk does not depend on the key order of the source JSON. |
| `OMITTED_FIELDS` | Eight fields that are never written into a chunk, such as `Message` and file-version details. |
| `TRIAL_EVENT_TYPES` | The event types the trial capture contained. `format_event` refuses any other type. |
| `format_event` | Formats one trial event as `field: value` lines. It raises an error on an event type or a field that has not been reviewed, so evidence is never dropped silently and dataset metadata never enters the text. Used for the trial only. |
| `chunk_events` | Turns a stream of events into log chunks. A cleaned event goes to `chunk_cleaned_event`. A trial event is formatted with `format_event` and identified by its line number in the capture. Each chunk is checked with `validate()`. |
| `EXPANDED_EVIDENCE_FIELDS` | The 161 evidence fields of the full study: the 80 trial fields followed by the 81 added in `field_policy.py`. |
| `read_cleaned_events` | Reads the cleaned events of one capture file, one per line, and checks each with `validate_envelope`. It reads no labels. |
| `validate_envelope` | Checks that a record is a cleaned event in the expected format (`cleaned-event-v1`), names its capture and its source line, and carries the event key that the cleaner computes from that source reference. |
| `chunk_cleaned_event` | Builds the log chunk of one cleaned event. It refuses unreviewed fields, fills in the host, log source, event ID and channel from the cleaner's values where the event lacks them, and writes the evidence fields as `field: value` lines. The chunk's metadata holds only the capture ID, timestamp, host, log source and event ID. |

Leakage guard: every chunk passes through `LogChunk.validate()` (`schemas.py`), which rejects any metadata key
outside the allowed list. This is the code behind the sentence "The code enforces an allowed list of index
metadata fields" in report Section 3.1 (D4).

### `src/attack_rag/ingest/field_policy.py`

Place in the study: it holds the two field lists that extend the trial's evidence fields to the 66 captures of the
full study (`docs/FIELD_POLICY.md`). The file contains data only, no functions.

| Name | What it holds |
| --- | --- |
| `NEW_EVIDENCE_FIELDS` | The 81 fields added as evidence after an inventory of the fields in the selected captures (`scripts/inventory_fields.py`, 2026-10-31). They cover accounts and logons, shares and pipes, PowerShell script blocks, network addresses, and services. |
| `OBSERVED_FIELDS` | The 380 field names seen in the selected captures. `chunk_cleaned_event` accepts a field in this set and raises an error on any other, so a new field cannot enter the index without review. |

### `src/attack_rag/ingest/token_split.py`

Place in the study: it splits an event that is too long for the embedding model into parts. Report Section 3.2
describes the result: "oversized events are split into parts of at most 256 tokens as counted by the embedding
model's tokenizer".

| Name | What it does |
| --- | --- |
| `CONTEXT_FIELDS` | The fields repeated at the top of every part of a split event: time, host, log source, event ID, and the process IDs and program names. They let a part be read on its own. |
| `ChunkPart` | One part: its chunk, the character span it covers in the original event text, and the repeated context placed in front of it. |
| `split_chunk` | Returns a chunk unchanged if it fits the token limit. Otherwise it cuts the text into consecutive parts, each starting with the repeated context and each within the limit. It prefers to cut at the end of a line. A part that starts inside a field repeats that field's name. The parts are numbered `:part:001`, `:part:002`, and so on. |

Three properties of `split_chunk` matter for the study:

- Nothing is truncated or dropped. The function joins the parts back together and raises an error if the result is
  not the original text.
- The repeated context is capped (128 tokens in the index build), so a long program path cannot use up a part.
- Token counts include the model's special tokens, so a part that passes the check is embedded whole.

### `src/attack_rag/retrieval/embed.py`

Place in the study: it turns text into vectors for vector search. The same embedder is used for the parts when the
index is built and for the question when it is searched (D0b, report Section 3.2).

| Name | What it does |
| --- | --- |
| `Embedder` | The interface: a list of texts in, a list of vectors out. |
| `build_embedder` | Creates the embedder named in the configuration. The model must be named explicitly. |
| `SentenceTransformerEmbedder` | Loads the pretrained model and records its token limit and its exact revision. `embed` counts the tokens of every input first and raises an error if one exceeds the limit, so no chunk or question is cut short without notice. Vectors are normalized, which makes cosine similarity the comparison used in the search. |

### `src/attack_rag/ingest/index_runtime.py`

Place in the study: it holds the checks that keep an index build inside the study's rules on data and environment
(D5, D19, D20).

| Name | What it does |
| --- | --- |
| `development_capture_ids` | Reads the split file and returns the seven development captures. It reads capture IDs and split names only, and raises an error unless there are exactly seven. |
| `git_state` | Returns the current commit and whether the working tree has uncommitted changes. Both go into the index manifest. |
| `validate_development_scope` | Refuses to index a test capture unless the caller states that the configuration is frozen. This is the code behind "test captures were evaluated once, under a single frozen configuration" (report Section 3.1). |
| `validate_runtime` | Checks the device. It never falls back to the CPU without being told to. A build on Kaggle must run on one T4 GPU, from a clean checkout of the expected commit. |

### `scripts/index_cleaned_otrf.py`

Role in the study: it builds a vector index from cleaned events. The development index and the test index used in
the report were both built with it on Kaggle (`docs/KAGGLE_TEST_INDEX_BUILD.md`).

What `main` does, in order:

1. Selects the captures: named ones, the seven development captures (`--dev`), the test fixture, or all 66.
2. Checks the scope and the machine with the functions of `index_runtime.py`.
3. Pins the embedding model to one exact revision.
4. Builds the identity of the index: the SHA-256 of each cleaned input file, the SHA-256 of the six files in this
   guide, the model and its revision, the settings, the commit, and the versions of four packages. The first 16
   characters of the hash of this identity are the identifier of the index and the name of its folder.
5. Writes the identity as `manifest.json`, and records the session (start, end, device, duration).
6. Calls `run_index`.

What `run_index` does:

1. Reads each cleaned event, builds its chunk (`chunk_cleaned_event`), and splits it if needed (`split_chunk`, with
   the model's limit of 256 tokens and 128 tokens of repeated context).
2. Embeds the parts in batches and adds them to the Chroma vector store. After each batch it saves a provenance file
   (which event and which character span each part came from) and a checkpoint.
3. Resumes from the checkpoint if a session was interrupted, skipping the parts already stored.
4. Stops with an error if less than 3 GiB of disk is free, or if the number of stored parts does not match the
   number generated.
5. Marks the index complete, with its counts of events, split events and captures.
6. Unless told to skip it, reopens the index and runs one search as a smoke test. The test-index build ran with this
   step disabled (`scripts/run_kaggle_test_index.py`).

The provenance files stay outside the index. They are what lets a retrieved part be traced back to its event
without putting source references into the text the model reads.

## Terms used here and in the report

| Report | Code | Note |
| --- | --- | --- |
| Part | `ChunkPart`, chunk ID ending in `:part:NNN` | A unit in the index. An event that fits the limit is one part. |
| Vector search | `retrieve`, `retrieval.method` `dense` or `dense_dedup` | Ranks parts by cosine similarity to the question. |
| Evidence budget | `retrieval.context_token_budget` | Applied later, when evidence is packed into a prompt (`pipeline/prompt.py`). It is not used in these six files. The 128-token figure here is the cap on repeated context inside a part, a different quantity. |
| Test index, development index | folders named by the index identifier | `fa10450efb3ce959` and `34e71f6f168516b1`. |

## For the authors

This guide was written from a reading of the code on 2026-12-06 and has not been checked by the files' authors.
Xin and Michael: correct anything that misdescribes the code.
