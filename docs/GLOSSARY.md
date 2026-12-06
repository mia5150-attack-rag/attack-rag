# Glossary and comment rules

Status: in progress, 2026-11-19 (Michel, with an AI assistant). Merged to `main` at `bda3d59`; proposed as D39. For
review by Michael and Xin (handoff item 30).

Purpose: the code is submitted with the report, so a reader should be able to follow it with the proposal and the
report open beside it. Comments use the words of the proposal and the report. Where the code uses a different name,
the comment says so once.

## 1. Terms

The left column is the wording of the proposal. Comments use it. The middle column is what the same thing is called
in the code.

| Term in the proposal and report | Name in the code | Meaning |
| --- | --- | --- |
| Technique attribution | `TriageResult`, `answer_items` | Naming the MITRE ATT&CK techniques that a set of log events shows. The task of the study. |
| Capture | `capture_id` | One recorded simulated attack from the Mordor/OTRF dataset, with its log events and its ATT&CK labels. The unit of evidence (D1, D3). |
| Event | `LogEvent`, cleaned event, envelope | One log record of a capture, after cleaning. |
| Log chunk | `LogChunk`, chunk, part | The unit of text that is embedded and retrieved. One event per chunk; an event too long for the embedding model is split into parts (D9, `docs/CHUNKING_POLICY.md`). |
| Query | query, question | One analyst-style question about one capture. The proposal says "query"; the report draft sometimes says "question". |
| Query-capture pair | `(query_id, capture_id)` | The unit that is scored (D1). |
| Use case | `use` | Advisory, proactive review or incident. Results are reported per use case and never pooled. |
| Candidate list | `candidates` | The techniques an advisory query names: the true ones plus decoys (D32). |
| Decoy | decoy | A technique in a candidate list that did not occur in the capture. |
| Incident anchor | `anchor_type` | The starting point an incident query gives: a user, a process or a time (D25, D31). |
| Condition | system, arm | One of the things compared: keyword baseline, no-retrieval and RAG. The LoRA/PEFT-adapted model is not run (D13, cut 2026-11-21). |
| Keyword baseline | `baseline/keyword.py`, system `keyword` | Word matching of capture text against ATT&CK technique descriptions. No model (D18). |
| No-retrieval (unguided prompting) | `UnguidedPipeline`, system `unguided` | The model sees the query plus a random sample of the capture's events, with the same token budget as RAG (D12). |
| RAG (retrieval-augmented generation) | `RagPipeline`, system `rag` | The model sees the query plus the log chunks that a search retrieved for it. |
| Retrieval, top-k | `retrieve`, `top_k` | Finding the k chunks most similar to the query. Dense retrieval compares embedding vectors (D38). |
| Token budget | `retrieval.context_token_budget`, evidence budget | The amount of log text shown to the model per query, in model tokens. One value for both model conditions (D12). |
| Frozen and LoRA/PEFT-adapted | `adapter_path` null or set | The base model as released, and the same model after fine-tuning (D7). Only the frozen model is run: the tuned arm was cut on 2026-11-21 (D13). |
| Development and test captures | split `dev`, `test` | The 7 captures used while building and tuning, and the 59 captures run once per frozen configuration (D5). |
| Check set | `check_v1` | The hand-written queries used to confirm results on the generated set (D33). |
| Precision, recall, set F1 | `set_prf`, `prf_subtechnique`, `prf_technique` | The metric: computed over sets of technique IDs for each query-capture pair (D1, D2). |
| Bootstrap confidence interval | `bootstrap_ci` | The reported uncertainty, from resampling captures (D3). |
| Label-shuffle control | `label_shuffle_control` | Rescoring the same answers against answer keys moved between captures. Scores should fall (D15). |
| Answer resolution | `resolve_answer` | Turning the (ID, name) items of a model answer into the final set of technique IDs (D8). |
| Trial | `notebooks/trial/` | The two-day run on one capture, reported in the proposal. |

## 2. Comment rules

1. **Start each file with its place in the study.** One sentence on what the file is, in the proposal's terms, with
   the proposal or report section and the decision (D number) it implements. Then what it does and why it exists.
2. **Say what, then why.** Each function and class gets a plain sentence on what it returns or does. A rule that comes
   from the study design names its decision, for example "(D18 item 3)".
3. **Explain each step of dense code.** A short comment sits above each logical step. A formula gets one sentence on
   what it measures.
4. **Use the glossary's terms.** Introduce a code name once, next to the proposal's term.
5. **Write full sentences a reviewer can check.** No shorthand, no history of how the code was written, no claims
   about results.
6. **Mark what only the author knows.** Where the reason for a choice is not in the documentation, the comment says
   "Author to confirm:" and states the question. The author replaces it.
7. **Change no code.** `python scripts/check_comments_only.py` must report no code differences, and the tests must
   pass before and after.

## 3. What is not a comment

- Files under `prompts/` are inputs to models and are never edited in this pass.
- A script's opening docstring is printed as its command-line help. It may be rewritten, and the checker lists it.
- Markers that steer tools, such as `# noqa`, stay as they are.

## 4. Files left as their authors wrote them

The index build records the SHA-256 of six source files in the identity of each index
(`scripts/index_cleaned_otrf.py`). Editing even a comment in one of them gives a later index build a different
identity from the indexes used in the report, and `scripts/verify_d36_source_compatibility.py` requires five of them
to match the build byte for byte. These files were first held back until the index for the test captures was built.
On 2026-12-06 Michel decided to leave them untouched for good, so that the code submitted with the report is the code
that built the indexes. `docs/INDEX_CODE_GUIDE.md` explains each of them in the report's terms instead.

`src/attack_rag/ingest/chunk.py`, `src/attack_rag/ingest/field_policy.py`, `src/attack_rag/ingest/token_split.py`,
`src/attack_rag/retrieval/embed.py`, `src/attack_rag/ingest/index_runtime.py`, `scripts/index_cleaned_otrf.py`.

## 5. Progress

| Part of the repository | Status on 2026-11-19 |
| --- | --- |
| `src/attack_rag/` (28 files with code) | Done, except the five source files in section 4, which are covered by `docs/INDEX_CODE_GUIDE.md`. Full treatment: file opening, every function, a comment per step. |
| Entry-point scripts (`run_eval.py`, `score_run.py`, `compare_runs.py`, `convert_keyword_run.py`, `run_keyword_baseline.py`, `clean_otrf_data.py`, `build_queries.py`) | Done. Opening "Role in the study", function notes and numbered steps in `main`. |
| Data and split scripts (`select_otrf_captures.py`, `verify_otrf_data.py`, `draw_split.py`, `draw_check_sample.py`, `check_query_pool.py`, `measure_timestamp_offsets.py`, `name_family_check.py`) | Done. Function notes and numbered steps, with decision numbers (D5, D22, D26, D27, D33, D36). |
| The other 32 scripts | Header only: a "Role in the study" paragraph in front of the existing opening text. The body comments are unchanged. `scripts/index_cleaned_otrf.py` is held back (section 4). |
| Tests (37 files) | Header only: "What these tests check". |
| Notebooks | Not touched. |

For the authors to check:
- Places marked "Author to confirm:" in the code: ~~`llm/cache.py` (storage choice)~~ (confirmed by Michael 2026-11-26: one JSON file per key), `eval/retrieval_regression.py`
  (meaning of hit, complete and probe), `retrieval/context_expansion.py` (evidence layout of the experiments).
- The headers of the retrieval-experiment scripts and their tests were written from each file's own opening line, its
  test names and the experiment documents, without a full reading of the code. Xin should correct any that miss the
  point: `audit_command_coverage.py`, `audit_reference_fields.py`, `audit_timestamp_search_differences.py`,
  `build_service_field_variant.py`, `compare_dev_retrieval.py`, `copy_dev_index.py`, `experiment_*.py`,
  `experimental_search_arms.py`, `migrate_timestamp_index.py`, `profile_dev_retrieval.py`,
  `recover_kaggle_d36_backup.py`, `run_kaggle_timestamp_migration.py`, `validate_dev_retrieval.py`.
- Comments still say "question" in a few places where the code's own variable is named `questions`.

The first three files (`baseline/keyword.py`, `llm/cache.py`, `retrieval/lexical.py`) were the pilot that set the style.
