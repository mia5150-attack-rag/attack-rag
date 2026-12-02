# Stage 2 Held-Out Test — Pooled Results & Report Assets (`D6`-Clean)

Frozen Stage 2 held-out test run (`59` test captures, `466` queries/arm = `1,398` answers: `390` `v0002` + `76` `check_v1`) executed at clean commit `4751495136999cd63e40886cfe316c3dbf63d7c8` (`git_dirty: false`) against Stage 1 test index `fa10450efb3ce959`.

Contains **pooled files only** (`scores.json`, `manifest.json`, `comparison_*.json`, and generated `.tex` tables — zero capture IDs, raw outputs, or labels).

## Contents

- `MIA5150_Stage2_Test_Results_Nov30.pdf` — 1-page landscape summary of all held-out test tables (`v0002`, `check_v1`, `D16` ablation, `D18` Keyword comparison, and `D15`/`D22`/`D24` controls).
- `stage2_pooled_for_michel.zip` — single-archive bundle of the pooled JSONs and `.tex` tables below.
- `evaluation-run-map.json` — run directory mapping:
  - `20261130-195430_rag-test/` (`scores.json`, `manifest.json`) — primary RAG arm (`retrieval.method=hybrid_field_dedup`).
  - `20261130-212140_rag-test/` (`scores.json`, `manifest.json`) — `D16` pure-vector + dedup ablation (`retrieval.method=dense_dedup`).
  - `20261130-223620_unguided-test/` (`scores.json`, `manifest.json`) — `D12` matched-budget no-retrieval baseline (`unguided`).
- Paired 2,000-resample capture-bootstrap comparisons (`scripts/compare_runs.py`):
  - `comparison_test_hybrid_field_dedup_vs_unguided.json`
  - `comparison_test_dense_dedup_vs_unguided.json`
  - `comparison_test_hybrid_vs_dense_dedup.json`
  - `comparison_test_vs_unguided.json` (both RAG arms vs. `unguided`)
- Generated LaTeX tables (`scripts/make_report_assets.py`):
  - `report_test_hybrid_field_dedup/` (`10` `.tex` tables + `assets.json`: `hybrid_field_dedup` vs. `unguided`)
  - `report_test_dense_dedup/` (`10` `.tex` tables + `assets.json`: `dense_dedup` vs. `unguided`)

## Rebuilding Combined 3-System Tables & Figures Locally (With Keyword Run)

From the repository root, pass your converted `D18` Keyword test run directory alongside `unguided` and `hybrid_field_dedup`:

```bash
python scripts/make_report_assets.py \
  --runs <path-to-keyword-test-run> \
         docs/stage2_test_pooled/20261130-223620_unguided-test \
         docs/stage2_test_pooled/20261130-195430_rag-test \
  --comparison docs/stage2_test_pooled/comparison_test_hybrid_field_dedup_vs_unguided.json \
  --out-dir runs/report_test_3sys
```
