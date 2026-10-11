# RAG pipeline walkthrough and development log

Started 2026-10-11 with Xin. This document records our understanding, proposed development steps,
and verified progress. It follows the trial's documentation pattern; implementation belongs in
`src/attack_rag/`, rather than a second pipeline inside this folder.

## Read the trial first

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
