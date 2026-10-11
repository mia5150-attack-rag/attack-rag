# RAG pipeline: pilot exercise notes

## Pilot chunking exercise — 2026-10-11

Purpose: check whether our trial log formatting can preserve useful evidence and fit the chosen
embedding model. This is a development/feasibility exercise, not a retrieval-quality experiment
or evidence that RAG improves attribution. Final team decisions under D9 remain open.

### Input and original formatting (trial-event-v1)

Used the pinned, checksummed trial capture described in [trial NOTES](../trial/NOTES.md):
184 events, 148 Sysmon and 36 Security-channel events, 88 distinct fields. The parser preserves
raw fields and original file order. The first formatter produced one chunk per event.
Formatted text totals 125,520 characters versus 292,621 in reserialized raw JSON (57.1% fewer);
this is not a token reduction measurement. Raw files remain intact.

### Token audit and splitting (trial-event-v2)

The CPU-loaded `sentence-transformers/all-MiniLM-L6-v2` has configured max_seq_length 256.
Counts include special tokens and disable truncation. The original 184 chunks measured
108–862 tokens (median 196.5); 74 exceeded the limit.

We preserved the 110 fitting events unchanged and split the other 74 into token-bounded parts.
Parts repeat event/source/process context, retain source-line and part references, prefer field
boundaries, and split long fields when necessary. Continuations identify the relevant field.
Source character spans and repeated prefixes are recorded separately from index metadata.

| Verification | Result |
| --- | --- |
| Source events represented | 184 |
| Final chunks | 418 |
| Split / unchanged events | 74 / 110 |
| Final token lengths | 73–256; median 210.5 |
| Oversized final chunks | 0 |
| Exact formatted-text reconstruction | Verified for every original event |
| Automated tests | 53 passed; 1 existing expected failure |

The first run with only process IDs in repeated context produced 356 chunks. Inspection of
LSASS-access fragments motivated adding process image names to the repeated context so parts
identify lsass.exe directly. The final output is 418 chunks. Neither setting was assessed
against retrieval results or model predictions.

### Reproduce

From the repository root:

```sh
PYTHONPATH=src .venv/bin/python scripts/download_trial_capture.py
PYTHONPATH=src .venv/bin/python scripts/preview_trial_chunks.py
PYTHONPATH=src .venv/bin/python scripts/audit_chunk_tokens.py
PYTHONPATH=src .venv/bin/python scripts/split_trial_chunks.py
PYTHONPATH=src .venv/bin/python scripts/audit_chunk_tokens.py --chunks data/processed/trial/embedding_chunks.jsonl --report data/processed/trial/embedding_parts_token_audit.json
PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider
```

Outputs under ignored `data/processed/trial/`: event_chunks.jsonl (v1), embedding_chunks.jsonl
(v2), chunk_split_provenance.json, embedding_token_audit.json and embedding_parts_token_audit.json.
Model revision is not pinned yet; repeat the checks when model/settings or text change.

### Remaining limitations and next step

Retrieval may return only some parts of an event or only some events of a sequence. Repeated
context can affect ranking, and the 418 chunks are not 418 independent evaluation examples.
Preservation checks cover formatted evidence, not fields omitted during formatting. Unknown
formats and excessive repeated context raise errors for review. These checks have created no
vectors or Chroma index, and no Qwen attribution result.

Next: add a length guard at the embedding boundary, generate vectors, then test capture-filtered
Chroma retrieval and inspect its evidence coverage. See the [policy](../../docs/CHUNKING_POLICY.md)
and [chunking examples](CHUNKING_EXAMPLES.md) for the exact rules and a real split event.

