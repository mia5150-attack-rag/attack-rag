# Local RAG pipeline setup for teammates

Updated 2026-10-11. This guide reproduces Xin's **trial ingestion and retrieval pilot**:
raw logs → parsed events → formatted chunks → token-bounded parts → MiniLM → Chroma → top-k text.
It does not yet run Qwen or attribution evaluation. The original trial steps are preserved
below; the 2026-11-01 section adds cleaned-envelope ingestion for the full selection.
See [PIPELINE_LIMITATIONS](PIPELINE_LIMITATIONS.md) for research versus production scope,
update/scaling limitations and the remaining scientific checks.

## Requirements

- Access to this private GitHub repository and Git installed.
- Python 3.12 is the tested local version; the package declares Python >=3.10.
  Mac's system Python may be older, so check the version used to create the environment.
- Internet access for installing packages, downloading the pinned trial archive and the first
  MiniLM download. Later model use can run from its local cache.
- CPU is sufficient; no GPU, separate Chroma server, Qwen weights or OpenAI API key needed.

Local RAG dependencies are currently unpinned. Different installs can resolve different versions;
this guide supports development, not identical paper results. Reported experiments must use the
agreed Kaggle environment and run manifests; see [KAGGLE.md](KAGGLE.md).

## 1. Get the current code

For a new checkout, run this from the directory where you want the project folder:

```sh
git clone https://github.com/mia5150-attack-rag/attack-rag.git
cd attack-rag
```

For an existing checkout, inspect local changes before updating:

```sh
git status
git pull --ff-only
```

Do not discard local work if Git reports a conflict. All commands below run from the
repository root (the folder containing pyproject.toml), unless stated otherwise.

## 2. Create an isolated Python environment

### Mac / Linux

Check the interpreter before creating .venv. If `python3` is too old, use your installed
Python 3.12 executable in its place.

```sh
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.lock.txt
.venv/bin/python -m pip install -e ".[rag]"
export PYTHONPATH=src
```

### Windows PowerShell

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.lock.txt
.venv\Scripts\python.exe -m pip install -e ".[rag]"
$env:PYTHONPATH = "src"
```

These commands call the environment's Python directly, so activation is unnecessary.
PYTHONPATH points the scripts at this checkout's source; set it again in a new terminal.
In VS Code, select this .venv as the Python interpreter.

## 3. Check installation and selected source files

Mac/Linux commands:

```sh
.venv/bin/python -c "import chromadb, sentence_transformers, attack_rag; print('Imports OK')"
.venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/python scripts/verify_otrf_data.py
```

On Windows, replace every `.venv/bin/python` below and above with
`.venv\Scripts\python.exe`; the script names and arguments are the same.

At the current pilot revision, tests reported 56 passed and 1 expected failure. The expected
failure covers the unfinished `format_context()` function used to prepare Qwen prompts;
it is not a failed parsing, splitting or retrieval check. Counts can change with later commits.
Chroma tests can skip when the optional package is missing; install the rag extra for this guide.
The source verifier should report 77 files, 66 captures, OK.

## 4. Rebuild the trial input and chunks

```sh
.venv/bin/python scripts/download_trial_capture.py
.venv/bin/python scripts/preview_trial_chunks.py
.venv/bin/python scripts/audit_chunk_tokens.py
.venv/bin/python scripts/split_trial_chunks.py
.venv/bin/python scripts/audit_chunk_tokens.py --chunks data/processed/trial/embedding_chunks.jsonl --report data/processed/trial/embedding_parts_token_audit.json
```

The first audit downloads/caches pretrained MiniLM as needed. It intentionally reports 74
oversized original chunks; that is the finding that motivates the following split step.
The second audit should report zero oversized final chunks.

| Stage | Verified pilot result |
| --- | --- |
| Verified trial archive | 184 events |
| Original formatting | 184 chunks |
| Original MiniLM audit | 74 chunks over configured 256-token limit |
| Token-bounded splitting | 418 chunks; 74 events split, 110 unchanged |
| Final audit | 73–256 tokens, zero oversized; special tokens included |

The splitter verifies exact reconstruction of every original formatted event. It does not
restore fields intentionally omitted during formatting. See [CHUNKING_POLICY.md](CHUNKING_POLICY.md).
The trial downloader still uses the pinned public archive even though the team has now
committed the broader selection; this preserves the original pilot reproduction path.

## 5. Generate vectors, persist Chroma and search

```sh
.venv/bin/python scripts/trial_retrieval.py
.venv/bin/python scripts/trial_retrieval.py --query-id I3
```

The default question is the existing reviewed trial query P1. Default top-k is 5; use
`--top-k 10` to inspect another setting (record the change; it is not a settled research choice).
The runner uses cached MiniLM, checks lengths before encoding, creates 384-dimensional normalized
vectors, upserts chunks, reopens Chroma and searches only the trial capture. There is no Chroma
service to start: PersistentClient runs inside Python and saves local database files.
Stable IDs prevent duplicate records on reruns; input/model settings identify the collection.
The runner currently recomputes embeddings on every invocation; vector caching is not implemented.

The script expects MiniLM to be cached by step 4. To avoid Hub network checks after downloading,
set `HF_HUB_OFFLINE=1` in that terminal (Mac/Linux: `export HF_HUB_OFFLINE=1`;
PowerShell: `$env:HF_HUB_OFFLINE = "1"`). Unset it when you need to download a new model.

## 6. Inspect your local results

| Local path | Contents |
| --- | --- |
| data/raw/trial/ | Original trial ZIP and extracted JSON Lines file |
| data/processed/trial/event_chunks.jsonl | Original one-event chunks |
| data/processed/trial/embedding_chunks.jsonl | Token-bounded final chunks |
| data/processed/trial/chunk_split_provenance.json | Part references and source spans |
| data/processed/trial/embedding_parts_token_audit.json | Token count of each final chunk |
| data/processed/trial/chroma/ | Persistent local vector database |
| data/processed/trial/retrieval_P1.json | Full P1 top-k text, IDs, metadata and similarity scores |
| data/processed/trial/retrieval_I3.json | Full I3 results |

Generated outputs are ignored by Git. The selected raw archives under data/raw/otrf/ are committed;
labels under data/labels/otrf/ are evaluation inputs, never indexing inputs.

Current P1/I3 results are only partly relevant and miss the clear LSASS dump evidence. Matching
vectors does not guarantee useful evidence or accurate attribution. Cosine similarity scores
are not threat probabilities. We have not called Qwen or computed attribution metrics from them.
Findings: [pipeline NOTES](../notebooks/rag_pipeline/NOTES.md).
Worked examples: [CHUNKING_EXAMPLES](../notebooks/rag_pipeline/CHUNKING_EXAMPLES.md).

## Common problems

| Symptom | What to check |
| --- | --- |
| No module named attack_rag | Run from the repo root, use .venv's Python, reinstall `-e ".[rag]"`, and set PYTHONPATH=src. |
| Missing chromadb / sentence_transformers | Install the rag extra into the same .venv used to run the script. |
| MiniLM cache missing / offline error | Run audit_chunk_tokens.py with internet available and offline mode unset before trial_retrieval.py. |
| Embedding input exceeds 256 tokens | Feed embedding_chunks.jsonl; regenerate split parts and re-audit after changes. Do not disable the guard. |
| Archive checksum mismatch / existing log differs | Preserve the existing file for inspection; check provenance before replacing it. |
| Unknown event fields/types | The current allowlist is trial-specific; full-selection cleaning/schema work is still pending. |
| PowerShell cannot activate scripts | Activation is unnecessary; use .venv\Scripts\python.exe directly. |

## Boundary of this setup

### Cleaned-envelope index path (2026-11-01)

Michael's cleaner and Xin's expanded formatter are now available. The original trial commands
above remain useful for reproduction, but no longer describe the only working ingestion path.
Cleaned JSONL files are generated locally, not downloaded by Git.

```sh
.venv/bin/python scripts/clean_otrf_data.py
.venv/bin/python scripts/index_cleaned_otrf.py --fixture
.venv/bin/python scripts/index_cleaned_otrf.py --capture-id SDWIN-201018195009
```

Run from the repo root with PYTHONPATH=src as above. Windows uses its .venv Python equivalent.
Cache MiniLM before indexing. The index runner resolves and pins the cached snapshot revision.
To build all 66 cleaned captures, use `scripts/index_cleaned_otrf.py --all`. This is a substantial
CPU/disk job; start after verifying the fixture/trial and reviewing available space. It does
not produce Qwen answers. Use only one writer per output directory.

The runner processes at most 128 parts per embedding/index batch (configurable), stores
separate provenance and writes checkpoints under ignored `data/processed/cleaned_index/`.
Rerun the exact command with unchanged inputs/code/versions to resume: stored batches are
upserted safely and committed parts are skipped (earlier input still gets scanned/tokenized).
Each distinct input/model/policy/batch identity gets a separate directory and collection.
If less than 3 GiB is free it stops before further batch writes; other failures are recorded.
This is a simple single-writer recovery mechanism, not a production job scheduler.

The source formatter preserves all selected field text. Long events are split with at most
128 tokenizer tokens of repeated context, leaving room for evidence. Overlong context fields
may be omitted from the repeated header, but remain in their original evidence spans. The
embedding boundary still rejects any part over the model limit. All parts reconstruct the
selected formatted evidence exactly. No source-provenance metadata is added to the index.

Verified locally: fixture 10 events → 16 parts; cleaned trial 175 events → 388 parts,
68 events split, maximum 256 tokens, 384-dimensional vectors. Trial index reopened for search.
The trial now has nine fewer events due to the cleaner's within-member deduplication.
All 798,782 cleaned events pass formatting validation. Full-selection indexing completion
must be confirmed from its checkpoint; these figures do not claim a full index is complete.

Do not point the trial formatter at all selected captures yet. Michael's proposed cleaning
workflow has now been implemented separately; use the cleaned-envelope runner, not the old
raw trial-only formatter. See [DATA_SELECTION.md](DATA_SELECTION.md) and
[CLEANING_WORKFLOW.md](CLEANING_WORKFLOW.md). Final retrieval design and Qwen integration
remain unfinished. Model revision/local RAG dependency versions still need pinning before
reported experiments; this guide does not promise identical rankings across environments.
