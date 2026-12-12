# Glossary and comment rules

Status: first pass 2026-11-19 (Michel, with an AI assistant), merged to `main` at `bda3d59` (D39). Updated
2026-12-10 to the terms and section numbers of the final report (section 6).

Purpose: the code is submitted with the report, so a reader should be able to follow it with the proposal and the
report open beside it. Comments use the words of the proposal and the report. Where the code uses a different name,
the comment says so once.

## 1. Terms

The left column is the wording of the proposal and, where the final report uses a different word, of the report.
Comments use it. The middle column is what the same thing is called in the code.

| Term in the proposal and report | Name in the code | Meaning |
| --- | --- | --- |
| Technique attribution | `TriageResult`, `answer_items` | Naming the MITRE ATT&CK techniques that a set of log events shows. The task of the study. |
| Capture | `capture_id` | One recorded simulated attack from the Mordor/OTRF dataset, with its log events and its ATT&CK labels. The unit of evidence (D1, D3). |
| Event | `LogEvent`, cleaned event, envelope | One log record of a capture, after cleaning. |
| Log chunk; part (report) | `LogChunk`, chunk, part | The unit of text that is embedded and retrieved. One event per chunk; an event too long for the embedding model is split into parts (D9, `docs/CHUNKING_POLICY.md`). The report says "indexed part" for a unit in the index and "whole event" for an event that was not split. |
| Question (report); query (proposal) | `query`, question | One analyst-style question about one capture. The proposal says "query"; the final report says "question". |
| Query-capture pair | `(query_id, capture_id)` | The unit that is scored (D1). |
| Use case | `use` | Advisory, proactive review or incident. Results are reported per use case and never pooled. |
| Candidate list | `candidates` | The techniques an advisory query names: the true ones plus decoys (D32). |
| Decoy | decoy | A technique in a candidate list that did not occur in the capture. |
| Incident anchor | `anchor_type` | The starting point an incident query gives: a user, a process or a time (D25, D31). |
| Condition | system, arm | One of the four systems compared in the report (Section 3.2): the keyword baseline, and three model conditions: no-retrieval, vector search and combined retrieval. The LoRA/PEFT-adapted model is not run (D13, cut 2026-11-21). |
| Keyword baseline | `baseline/keyword.py`, system `keyword` | Word matching of capture text against ATT&CK technique descriptions. No model (D18). |
| No-retrieval (unguided prompting) | `UnguidedPipeline`, system `unguided` | The model sees the question plus a random sample of the capture's events, with the same evidence budget as the retrieval conditions (D12). |
| RAG (retrieval-augmented generation); retrieval condition (report) | `RagPipeline`, system `rag`, RAG arm | The model sees the question plus log evidence that a search selected for it. The report has two retrieval conditions, both run as system `rag` and told apart by `retrieval.method`. |
| Vector search (report); dense retrieval | `retrieval.method=dense_dedup`; `retrieve`, `top_k` | The question is embedded and the 50 indexed parts of its capture nearest to it are taken, then repeated material is moved back. The retrieval ablation (report Section 4.3; D16). `retrieval.method=dense` is the same search without the reordering step (D38). |
| Combined retrieval, combined condition (report) | `retrieval.method=hybrid_field_dedup` | A keyword search over the capture's whole events placed ahead of the vector-search results. The retrieval condition of the main comparison (report Section 4.2; D38). |
| Keyword search (report) | `_CaptureFieldIndex`, `rank_candidates` in `pipeline/rag.py` | The first step of the combined condition: every whole event of the capture is scored on question terms, cue terms, exact anchor matches and the rarity of its action (report Appendix F). Not the keyword baseline. |
| Cue terms, table of search patterns (report) | `TECHNIQUE_CLUES`; `docs/technique_search_patterns.csv` | Strings that Windows logs typically contain when a technique is used. Looked up for the candidate techniques named in an advisory question. |
| Moving repeated material back (report) | `dedup_retrieved_chunks`, `normalized_chunk_body` | Keeping first the highest-ranked part of each event and of each distinct event body; the rest follow. |
| Evidence list, packing routine (report) | `pack_to_budget` in `pipeline/prompt.py` | The ordered evidence a condition selects, and the shared step that adds whole pieces in order up to the evidence budget. |
| Evidence budget (report); token budget (proposal) | `retrieval.context_token_budget` | The amount of log evidence placed in a prompt, in model tokens. One value for all model conditions: 3,000 (D12). |
| Answer cap (report) | `llm.max_tokens` | The most tokens the model may write per answer: 512 (D40). |
| Attention setting (report Appendix C) | `llm.attention_backend=efficient_sdpa`, `llm/efficient_attention.py` | How the attention step is computed on the T4, chosen so that long prompts fit in memory. |
| Expanded answer key (report) | `labels_expanded` | The published labels plus the techniques judged present but unlabelled (D24). |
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
- Author confirmations: `llm/cache.py` confirmed by Michael 2026-11-26 (one JSON file per key).
  Xin's review, 2026-12-11, resolved `eval/retrieval_regression.py` (hit = any reference-event part;
  complete = all sibling parts; probe = complete reference-field span coverage) and
  `retrieval/context_expansion.py` (experimental `[Evidence n]` layout versus reported `[n]`, with
  each packer counting its own rendered context). Reviewed the six Kaggle build, unattended-run,
  integrity, pilot, attention-probe and D36 source-check headers; corrected overstatements about
  model use, integrity guarantees and the source-compatibility exception. The attention-probe header
  required no change. Seven Python files changed only in comments/docstrings; 38 focused tests passed.
- The headers of the retrieval-experiment scripts and their tests were written from each file's own opening line, its
  test names and the experiment documents, without a full reading of the code. Xin should correct any that miss the
  point: `audit_command_coverage.py`, `audit_reference_fields.py`, `audit_timestamp_search_differences.py`,
  `build_service_field_variant.py`, `compare_dev_retrieval.py`, `copy_dev_index.py`, `experiment_*.py`,
  `experimental_search_arms.py`, `migrate_timestamp_index.py`, `profile_dev_retrieval.py`,
  `recover_kaggle_d36_backup.py`, `run_kaggle_timestamp_migration.py`, `validate_dev_retrieval.py`.
- Comments still say "question" in a few places where the code's own variable is named `questions`.

The first three files (`baseline/keyword.py`, `llm/cache.py`, `retrieval/lexical.py`) were the pilot that set the style.

## 6. Update of 2026-12-10: the final report's terms and sections

Done by Michel with an AI assistant, comments and docstrings only, checked with `scripts/check_comments_only.py`
(0 code differences) and the tests (313 passed, 8 skipped, before and after).

- **Code written after the first pass.** `pipeline/rag.py` (the vector-search and combined conditions) and
  `llm/efficient_attention.py` have the full treatment; `scripts/run_eval.py` names the command for each reported
  condition. Seven scripts and seven test files that had no "Role in the study" or "What these tests check" opening
  now have one: the test-index build and its checks, the attention diagnostic, the 22 Nov pilot, the source
  guard, and this pass's own checker.
- **Report section numbers.** References to the November report outline (Sections 4.4 and 4.5, Tables 3 and 4)
  were replaced with the final report's numbering in `eval/report.py`, `eval/figure.py`, `scripts/score_run.py`,
  `scripts/compare_runs.py`, `scripts/make_report_assets.py` and `scripts/run_keyword_baseline.py`.
- **Terms.** The table in section 1 gained the report's terms: question, vector search, combined retrieval,
  keyword search, cue terms, evidence list, evidence budget, answer cap, attention setting.
- **Not changed.** The six files of section 4, and `src/attack_rag/ingest/clean.py`, whose hash is part of the
  index recipe (`configs/index_freeze.json`). Elsewhere, comments written on 19 Nov keep the proposal's words
  ("query", "RAG", "token budget"); section 1 gives the report's word for each. The bodies of the supporting
  scripts keep their authors' comments, as in the first pass.
- **Author reviews, 2026-12-11.** Xin resolved the two "Author to confirm:" notes in
  `eval/retrieval_regression.py` and `retrieval/context_expansion.py` and corrected the openings of her Kaggle
  scripts (`550ca47`). Michael recorded how the keyword-search weights were chosen in `pipeline/rag.py`
  (`2e0e8e4`). No "Author to confirm:" note remains in the code.
