# ATT&CK-RAG: Technique Attribution over Security Logs

MIA 5150 (Fall 2026, University of Ottawa) course project. A retrieval-augmented pipeline that
answers natural-language queries over Mordor/OTRF security logs and returns MITRE ATT&CK
technique-mapped triage summaries, evaluated against Mordor's labels and two comparison systems.

Scope and motivation live in the project proposal. Task breakdown and dates live in `docs/WORKPLAN.md`.
Design questions live in `docs/DECISIONS.md`. AI-tool use is logged in `docs/AI_USE.md`.
Current ingestion/indexing progress and next steps: [PIPELINE_STATUS](docs/PIPELINE_STATUS.md).

This is an **offline research prototype**, not a production monitoring or alerting service.
Continuous ingestion, large-scale operation and production deployment are not implemented or
validated. The current trial pilot ends at retrieved evidence; end-to-end Qwen attribution
and research evaluation remain unfinished. See [scope and limitations](docs/PIPELINE_LIMITATIONS.md).

## Systems compared

| System | Sees | Notes |
| --- | --- | --- |
| Keyword baseline | Query and logs, no model | Runs without a GPU. First to run in the trial. |
| Unguided (no retrieval) | Query plus a seeded sample of raw events | Same model, prompt, and budget as RAG |
| RAG | Query plus retrieved chunks | Same model as above |
| RAG + tuned (conditional) | As RAG, with a LoRA adapter | Same base model and quantization, requires instructor clearance |

## Layout

```
configs/            run configuration (hash recorded per run)
data/               raw, processed, labels, eval (only the selected OTRF captures and their labels are committed)
docs/               WORKPLAN, DECISIONS, AI_USE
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

The evaluation runs in two stages. Generation, on Kaggle for model arms: `python scripts/run_eval.py --system <unguided|rag> --split <dev|test>`
(add `--allow-test` for test, `--run-dir runs/<run id>` to resume). Scoring, on CPU: `python scripts/score_run.py --run-dir runs/<run id>`,
which also runs the label-shuffle control. Compare arms with `python scripts/compare_runs.py --baseline runs/<a> --runs runs/<b>`. Write the report's tables (LaTeX) and the figure of the main comparison from the scored runs with `python scripts/make_report_assets.py --runs runs/<a> runs/<b> --out-dir runs/<dir>` (pooled files only; the figure needs `pip install -e ".[report]"`).
The keyword baseline has its own script (`scripts/run_keyword_baseline.py`, D18); `scripts/convert_keyword_run.py` puts its output in the same layout.
The RAG arm uses dense retrieval from a completed index checkpoint (`docs/RAG_ARM.md`). Seeds come from the config, and every run writes a manifest in `runs/`. The numbers in the report must match the manifests.
The selected Mordor/OTRF captures are committed under `data/raw/otrf/` as published (pinned commit, SHA-256 per file in `MANIFEST.csv`). Check them with `python scripts/verify_otrf_data.py`; rebuild the selection from an OTRF checkout with `scripts/select_otrf_captures.py`. See `docs/DATA_SELECTION.md`.

## Working agreements

1. `schemas.py` and the `Protocol` classes are contracts. Changing one needs review from both of us.
2. Committing straight to `main` is allowed. Branches and pull requests are optional, for work someone wants reviewed first. Each of us must still be able to explain all of the code, so read teammates' commits on `main`.
3. Ground-truth labels are read only by `attack_rag.eval`. Nothing label-derived enters the index or a prompt, and prompts never contain capture ids.
4. Evaluation queries never contain technique names or descriptions.
5. Prompts are append-only files. Each run writes a manifest (config hash, prompt hash, seed, git SHA, timing, GPU, status). Failed runs stay.
6. The test split is frozen before prompt iteration and used once per finished configuration. Run the label-shuffle control on every system.
7. AI tools are allowed for coding, debugging, reading, and writing. Record use in `docs/AI_USE.md`, verify everything, and verify every reference against its source.
8. Repository stays private. Teams may discuss ideas with other teams but may not share code or results.
