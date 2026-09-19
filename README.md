# ATT&CK-RAG: Technique Attribution over Security Logs

MIA 5150 (Fall 2026, University of Ottawa) course project. A retrieval-augmented pipeline that
answers natural-language queries over Mordor/OTRF security logs and returns MITRE ATT&CK
technique-mapped triage summaries, evaluated against Mordor's labels and a baseline.

Scope, motivation, and timeline live in the project proposal. Task breakdown lives in
`docs/WORKPLAN.md`. Open and settled design questions live in `docs/DECISIONS.md`.

## Layout

```
configs/            run configuration (hash recorded per run)
data/               raw, processed, labels, eval (contents not committed)
docs/               WORKPLAN, DECISIONS, AI_USE
prompts/            append-only prompt versions
runs/               per-run manifests and outputs (not committed)
src/attack_rag/
  schemas.py        shared data contracts, including the label-leakage guard
  config.py         config loading and hashing
  runlog.py         seeding and run manifests
  ingest/           A: parse captures, chunk events
  retrieval/        B: embed, vector store, retrieve
  llm/              B: model interface, clients, factory (the swap point)
  pipeline/         B: prompt loading, technique resolution, RAG orchestration
  baseline/         C: keyword or simple-classifier baseline
  eval/             C: labels, metrics, evaluation runner
tests/
```

## Setup

```
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"            # add ,rag  ,claude  ,tune  as needed
cp .env.example .env               # add API key locally, never commit
pytest
```

## Working agreements

1. `schemas.py` and the `Protocol` classes are contracts. Changing one needs review from both of us.
2. Work on branches, merge through pull requests, and keep `main` runnable.
3. Ground-truth labels are read only by `attack_rag.eval`. Nothing label-derived enters the index or a prompt.
4. Prompts are append-only files under `prompts/`. Each run writes a manifest (config hash, prompt hash, seed, git SHA).
5. The test split of evaluation queries is frozen before prompt iteration and used once per finished configuration.
6. Any use of AI tools is logged in `docs/AI_USE.md`.
