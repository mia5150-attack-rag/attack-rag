# ATT&CK-RAG: Technique Attribution over Security Logs

MIA 5150 (Fall 2026, University of Ottawa) course project. A retrieval-augmented pipeline that
answers natural-language queries over Mordor/OTRF security logs and returns MITRE ATT&CK
technique-mapped triage summaries, evaluated against Mordor's labels and two comparison systems.

Scope and motivation live in the project proposal. Task breakdown and dates live in `docs/WORKPLAN.md`.
Design questions live in `docs/DECISIONS.md`. AI-tool use is logged in `docs/AI_USE.md`.
Current ingestion/indexing progress and next steps: [PIPELINE_STATUS](docs/PIPELINE_STATUS.md).

This is an **offline research prototype**, not a production monitoring or alerting service.
Continuous ingestion, large-scale operation and production deployment are not implemented or
validated. The evaluation is complete: the test run was made once, on 2026-11-30, and its results
are in the final report and in [RESULTS](docs/RESULTS.md). See also
[scope and limitations](docs/PIPELINE_LIMITATIONS.md).

## Systems compared

The report compares four systems. The names in the first column are the report's; the second column is how each
is selected in the code.

| System in the report | In the code | Sees | Notes |
| --- | --- | --- | --- |
| Keyword baseline | `scripts/run_keyword_baseline.py` | The whole capture, no model | Runs without a GPU (D18) |
| No-retrieval | `--system unguided` | Question plus a seeded random sample of events | Same model, prompt and evidence budget as the retrieval conditions (D12) |
| Vector search | `--system rag`, `retrieval.method=dense_dedup` | Question plus parts retrieved by vector search, repeated material moved back | The retrieval ablation (D16) |
| Combined retrieval | `--system rag`, `retrieval.method=hybrid_field_dedup` | Question plus events found by a keyword search over log fields, then the vector-search results | The main retrieval condition |

A tuned (LoRA) condition was planned in the proposal and cut on 2026-11-21 (D13); `llm.adapter_path` stays null.
The configuration file's defaults (`prompt.version: v0001`, `retrieval.method: dense`) are where development
started. The reported runs pass the settings below as overrides.

## Layout

```
configs/            run configuration (hash recorded per run)
data/               raw, processed, labels, eval (only the selected OTRF captures and their labels are committed)
docs/               WORKPLAN, DECISIONS, handoff, RESULTS, GLOSSARY (terms of the report and the code),
                    INDEX_CODE_GUIDE, AI_USE; stage2_test_pooled/ holds the pooled test scores
notebooks/trial/    exploratory two-day trial, outside the package
notebooks/rag_pipeline/   RAG walkthrough, development steps and progress log
requirements-*.lock.txt   pinned versions (dev now, GPU after the trial)
prompts/            append-only prompt versions
runs/               per-run manifests and outputs (not committed)
scripts/            entry points (run_eval, score_run, compare_runs) and environment tools (setup_gpu_host.sh, pin_env.py)
src/attack_rag/
  schemas.py        shared data contracts, including the label-leakage guard
  config.py         config loading, dotted overrides, path resolution
  runlog.py         seeding, run manifests, compute accounting
  envinfo.py        package versions for manifests and lock files
  ingest/           A: parse captures, chunk events
  retrieval/        B: embed, vector store, retrieve
  llm/              B: model interface, local and reference clients, response cache, factory
  pipeline/         B: prompt and context formatting, technique resolution, RAG and unguided systems
  baseline/         C: keyword baseline
  eval/             C: labels, metrics, controls, evaluation runner
tests/
```

## Environments

For the current CPU trial pipeline on Mac/Linux or Windows, follow [PIPELINE_SETUP](docs/PIPELINE_SETUP.md).
It covers dependencies, token-bounded chunks, local MiniLM/Chroma and saved retrieval results.

**Reference environment for results: Kaggle**, on one agreed accelerator type. The project budget is about 15 GB of GPU memory
per job and about 20 GPU-hours in total. Runbook: `docs/KAGGLE.md`.

**Local machines (either of us, any OS)** are for writing code and for GPU-free work: tests, ingestion, chunking, the keyword baseline, metrics.
```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.lock.txt
.venv\Scripts\python.exe -m pip install -e . --no-deps
.venv\Scripts\python.exe -m pytest -q
```
These commands are for Windows PowerShell. On Mac or Linux, replace `.venv\Scripts\python.exe` with `.venv/bin/python`. Activating the environment is optional, and PowerShell may block the activation script, so the commands call the environment's Python directly.

Numbers reported in the paper come only from Kaggle runs whose manifest shows the reference platform, the agreed GPU model,
and `git_dirty: false`. Packages are pinned after the trial (`scripts/pin_env.py`), and every manifest records package versions and the commit.
Optional local extras (`pip install -e ".[dev,rag]"`) are unpinned and are not a source of reported results.

## Reproduce the main table

The main table of the report (Table 4) has one row per system on the 59 test captures. There are two ways to check it.

### Check the reported numbers without a GPU

The pooled scores, run manifests and paired comparisons of the three model runs are committed under
`docs/stage2_test_pooled/` (its README lists the files). Each `scores.json` holds the F1, precision, recall,
controls and intervals for one run; each `comparison_*.json` holds the paired differences.

| Row of Table 4 | Run |
| --- | --- |
| No-retrieval | `20261130-223620_unguided-test` |
| Vector search | `20261130-212140_rag-test` |
| Combined retrieval | `20261130-195430_rag-test` |

The keyword baseline runs on a CPU from the committed data:

```
python scripts/clean_otrf_data.py
python scripts/run_keyword_baseline.py --split test --allow-test
```

It prints the pooled numbers behind Section 4.2 of the report (D18). To put its output in the same
layout as a model run and score it with the controls:
`python scripts/convert_keyword_run.py --keyword-run runs/keyword/<run>` and then
`python scripts/score_run.py --run-dir runs/keyword/<run>_as_run`.

### Rerun the model conditions

The reported runs were made on Kaggle with one T4 GPU, at commit `4751495` with no uncommitted changes, with
torch 2.10.0+cu128 installed to match the index manifest (`docs/KAGGLE_EVAL_DEV_RUN.md` describes the
environment steps), against test index `fa10450efb3ce959`.

1. **Index.** The test index and the generated answers are held in private Kaggle datasets and are not in this
   repository. Rebuild the index with `docs/KAGGLE_TEST_INDEX_BUILD.md` (about 6.5 hours on one T4). The six files
   whose text is part of the index identity are unchanged since the build (`docs/INDEX_CODE_GUIDE.md`).
2. **Generation**, one command per condition. `<PROCESSED>` is the folder of cleaned events and `<INDEX>` the index
   folder:

```
COMMON="--split test --allow-test --override prompt.version=v0003_corrected --override llm.attention_backend=efficient_sdpa --override paths.processed=<PROCESSED>"

python scripts/run_eval.py --system unguided $COMMON
python scripts/run_eval.py --system rag $COMMON --override retrieval.method=dense_dedup --override vector_store.index_dir=<INDEX> --override embedding.device=cuda:0
python scripts/run_eval.py --system rag $COMMON --override retrieval.method=hybrid_field_dedup --override vector_store.index_dir=<INDEX> --override embedding.device=cuda:0
```

   The evidence budget (3,000 tokens) and the answer cap (512 tokens) are the configuration defaults. Each run
   answers the 466 test questions (390 in the main set, 76 in the hand-written check set) and writes its answers and
   a manifest under `runs/`.
3. **Scoring**, on CPU, with the label-shuffle control: `python scripts/score_run.py --run-dir runs/<run id>`.
4. **Paired differences**: `python scripts/compare_runs.py --baseline runs/<no-retrieval run> --runs runs/<retrieval run> --out <file>`.
5. **Tables**: `python scripts/make_report_assets.py --runs runs/<a> runs/<b> --comparison <file> --out-dir runs/<dir>`
   writes the LaTeX tables from the scored runs (pooled files only; the figure needs `pip install -e ".[report]"`).

Seeds are fixed: 42 for the run configuration, the no-retrieval sample and the question build; 5150 for the split,
the bootstrap, the label-shuffle control and the hand-review sample. Every run writes a manifest with its commit,
configuration hash, prompt hash, packages and hardware. The numbers in the report must match the manifests.

The selected Mordor/OTRF captures are committed under `data/raw/otrf/` as published (pinned commit, SHA-256 per file in `MANIFEST.csv`). Check them with `python scripts/verify_otrf_data.py`; rebuild the selection from an OTRF checkout with `scripts/select_otrf_captures.py`. See `docs/DATA_SELECTION.md`.

## Working agreements

1. `schemas.py` and the `Protocol` classes are contracts. Changing one needs review from both of us.
2. Committing straight to `main` is allowed. Branches and pull requests are optional, for work someone wants reviewed first. Each of us must still be able to explain all of the code, so read teammates' commits on `main`.
3. Ground-truth labels are read only by `attack_rag.eval`. Nothing label-derived enters the index or a prompt, and prompts never contain capture ids.
4. Evaluation queries never contain technique names or descriptions.
5. Prompts are append-only files. Each run writes a manifest (config hash, prompt hash, seed, git SHA, timing, GPU, status). Failed runs stay.
6. The test split is frozen before prompt iteration and used once per finished configuration. Run the label-shuffle control on every system.
7. AI tools are allowed for coding, debugging, reading, and writing. Record use in `docs/AI_USE.md`, verify everything, and verify every reference against its source.
8. The repository was private during the project and was made public on 2026-12-06 so that the report's code link works for grading.
