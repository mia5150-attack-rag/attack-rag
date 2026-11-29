# RAG arm: method in use, and the options for running and tuning it

Written 2026-11-19 (Michel, with an AI assistant) when `pipeline/rag.py` was written. It records what the
code does today and what can be changed. It adopts nothing: retrieval quality is still "not accepted"
(`docs/PIPELINE_STATUS.md`), and Xin and Michael own the choices below (D6). Experiment results are in
`docs/RETRIEVAL_IMPROVEMENT_LOG.md`; this note does not repeat or judge them.

## 1. Method in use

For each question, `RagPipeline.answer`:

1. **Scope.** Search only the question's own capture. A question without a capture scope is refused.
2. **Retrieve (dense).** Embed the question text as written with the index's embedding model (model and
   revision read from the index manifest; currently all-MiniLM-L6-v2, D0b) and take the `retrieval.top_k`
   nearest parts by cosine similarity. Default candidate depth: 50, the depth of the saved rankings in E6.
3. **Pack.** Walk the candidates in rank order and keep each whole part that still fits
   `retrieval.context_token_budget`, counted on the rendered evidence with the generation model's
   tokenizer. A part that does not fit is skipped and the walk goes on. Text is never truncated.
4. **Prompt.** Render the kept parts with `format_context` (numbered blocks, text only, no capture or chunk
   IDs) into `prompts/<prompt.version>.md`.
5. **Generate and parse.** One call, temperature and length from the config, then `parse_answer_items` (D8).

The no-retrieval arm runs steps 3 to 5 with the same packer, budget, prompt and settings. Its candidates are
the capture's cleaned events in seeded random order (D12). So the arms differ in one thing: how the order of
candidates is produced.

Why dense: it is the control arm in every comparison in the improvement log, the only method the saved
Kaggle index supports without extra structures, and no other method has been adopted.

## 2. Running it

```
python scripts/run_eval.py --system rag --split dev \
    --override retrieval.context_token_budget=<tokens> \
    --override vector_store.index_dir=<index checkpoint directory> \
    --override embedding.device=cuda:0
python scripts/score_run.py --run-dir runs/<run id>
python scripts/compare_runs.py --baseline runs/<no-retrieval run> --runs runs/<rag run>
```

Step-by-step cells for the development run on Kaggle, at both proposed budgets, are in
`docs/KAGGLE_EVAL_DEV_RUN.md` (not yet executed).

The index directory is a completed checkpoint (`manifest.json`, `checkpoint.json`, `chroma/`), restored as in
`docs/KAGGLE_D36_RESTORE.md`. The run stops before any model call if the checkpoint is incomplete, lacks a
capture the questions need, or holds a different number of parts than recorded. The run manifest records the
index checkpoint ID, embedding model, revision and device, the method, `top_k` and the budget (D20).

Settings to fix before the first development run:

| Setting | Where | Notes |
| --- | --- | --- |
| Evidence budget | `retrieval.context_token_budget` | One value for both arms; a different value for the no-retrieval arm is refused (D12). Unset today. Proposed 2026-11-21: run the development split at 3,000 and at 6,000, then freeze one (D12, measurement there). The trial prompt was 2,106 tokens at about 8.5 s per answer on a T4; E6 used caps of 1,024, 2,048 and 4,096 MiniLM proxy tokens, which are not Qwen tokens. |
| Candidate depth | `retrieval.top_k` | 50. Must be deep enough that the budget, not the depth, limits the evidence; otherwise the arms see different amounts. |
| Index | `vector_store.index_dir` | Development index exists on Kaggle. No index for the 59 test captures yet. |
| Prompt | `prompt.version` | `v0001`. Append-only; a change is a new file. |
| Model settings | `llm.*` | Qwen2.5-7B-Instruct, 4-bit, temperature 0, 512 output tokens (proposed, D40). Identical in every arm (D7, D17). |

Not yet verified: the path from `run_eval.py` to the real embedder and the Kaggle index, and budget counting
with the Qwen tokenizer. Both were exercised only with stand-ins (a hashing embedder on a real Chroma store,
and a character count).

## 3. Options when tuning

Each option is a change to one step. `RagPipeline` takes a `retriever` argument, a function from (question,
capture scope) to ranked chunks, so a new method replaces step 2 and leaves packing, prompt and scoring alone.
Only `dense` is wired into `run_eval.py`; adding a method there is a few lines once it is chosen.

| Step | Option | Code that exists | Status |
| --- | --- | --- | --- |
| Retrieve | Dense only | `retrieval/retrieve.py` | In use (`retrieval.method=dense`). Control arm. |
| Retrieve | Dense with parent-event & structural-body deduplication | `pipeline/rag.py` (`dedup_retrieved_chunks`) | Wired opt-in (`--override retrieval.method=dense_dedup`, 2026-11-26) for development testing: keeps highest-ranked part per parent event and unique normalized body before `pack_to_budget` (appending duplicate parts to the fallback tail) so repetitive `Sysmon:10` / `PowerShell` continuation parts do not crowd out distinct lower-ranked events. Uses the unchanged Chroma index. |
| Retrieve | Field-aware hybrid lexical + ATT&CK clue + anchor + rarity fused with deduplicated dense retrieval | `pipeline/rag.py` (`_CaptureFieldIndex`, `_hybrid_field_dedup`) | Wired opt-in (`--override retrieval.method=hybrid_field_dedup`, 2026-11-29) for development testing (Step 4 of `docs/RESULTS.md` & Section 5 of `docs/V0003_DEDUP_GROUNDING_REVIEW.md`): ranks up to 14 distinct-action whole cleaned events per capture by action-field lexical IDF, public ATT&CK Windows telemetry clues (when the query names `T####` candidates), exact PID/hex/account/time anchors, and within-capture structural rarity, fused ahead of `dedup_retrieved_chunks` before `pack_to_budget`. Uses the unchanged Chroma index and existing `data/processed/otrf/` envelopes. |
| Retrieve | Keyword (BM25) and vector lists fused by reciprocal rank (E4) | `retrieval/lexical.py` | Tested on development captures; not adopted. |
| Retrieve | Sibling parts of the top events added after the seeds (E1) | `retrieval/context_expansion.py` | Tested; not adopted. |
| Retrieve | One-hop related events by process GUID, plus siblings (E2) | `retrieval/related_events.py` | Tested; the log says not to adopt it globally. |
| Retrieve | Parent-event keywords, host and source diversity (E7, E8) | `scripts/experimental_search_arms.py` | Tested; not adopted. |
| Retrieve | Candidate depth | config | Free to vary. |
| Retrieve | Text used as the search query | none | Today the whole question. See "Long questions" and "Candidate names". |
| Pack | Budget size | config | Applies to both arms. Larger budgets cost GPU time per answer in both. |
| Pack | Order of evidence in the prompt: by rank (today) or by event time | none | Untested. |
| Index | Embedding model (D0b), chunk unit (D9), secondary field variant | index build scripts | Each needs a new index. |
| Prompt | Wording, layout, examples | `prompts/` | Xin and Michael only (D6). |
| Generate | Model size (D11b), output length | config | Same in every arm. |

Rules that bound the tuning:

- Development captures only, 7 captures and 48 questions. With capture as the unit (D3) that is about 7
  independent observations, so small differences between methods will not be distinguishable.
- Freeze the configuration, then run the test split once (D5). Any setting shared by the arms (budget,
  prompt, model settings) changes for both or for neither (D7, D12).
- The question writer does not tune prompts or inspect evidence (D6). Comparisons he sees are pooled.
- Use `scripts/compare_runs.py` for the decision: it reports the paired difference by capture with its
  interval, which is the quantity the project's claim rests on.
- Every answer records its evidence chunk IDs in `outputs.jsonl`, so a wrong answer can be traced to
  retrieval (evidence absent) or generation (evidence present, answer wrong) by Xin or Michael.

## 4. Open points

**Long questions.** The embedder refuses any text over its limit (256 tokens for MiniLM, special tokens
included). The 48 development questions passed in Xin's searches. Checked on 2026-11-21 (Michel) with the
tokenizer of the pinned snapshot (`1110a24`, `scripts/check_question_length.py`): 0 of the 519 frozen
questions exceed the limit. The longest are 178 tokens (main set, test), 171 (main set, development), 196
(check set, test) and 179 (check set, development); these are advisory questions, which carry up to twelve
candidate IDs and names. `run_eval.py` counts every question before the first model call and stops if any is
too long. If that happens the choices are: cut the search query at the limit, search with the question minus
its candidate list, or use an embedding model with a longer limit (new index). The choice applies to every
question, including those that fit.

**Pieces larger than the budget.** Measured on the development captures on 2026-11-21 (D12,
`scripts/measure_evidence_budget.py`): about 2.3% of cleaned events and 1.1% of index parts are between 3,000
and 4,000 Qwen tokens, and they hold about 19% of event text and 15% of part text. The packer keeps whole
pieces, so with a budget of 3,000 or less neither condition is ever shown them, and RAG skips such a part even
when the search ranks it first. With a budget of 6,000 they fit, and one of them takes more than half of it.
These parts are at most 256 tokens for the embedding model. A likely cause, not checked against the events:
the MiniLM tokenizer turns an unbroken string of more than 100 characters into one unknown token, so a long
encoded string counts as one token for the embedder and as thousands for Qwen. If so, the search does not see
the content of these strings. For Xin or Michael: find which events these are, whether attack evidence sits in
them, and whether they are spread over the captures or concentrated in a few (the measurement pools captures).
Checked on 2026-11-21 (Michael, item 33): index parts `> 3,000` Qwen tokens occur in only 3 of the 7
development captures (the three 2019 Empire captures; 3 other captures have 0 events `> 3,000` tokens, and the
51 `~4,050`-token PowerShell `4104`/`4103` script-block events in the development LSASS campaign split cleanly
into `~30` parts of `≤ 256` Qwen tokens each). Every oversized part in the 3 Empire captures (`1,051` events:
`442`, `286`, and `323`) is caused by a single `~5,150`-character unbroken Base64 `-enc` Empire stager (1
`[UNK]` token to MiniLM, `~3,300` tokens to Qwen); **1,038 of 1,051 (98.8%)** are repetitive `PowerShell:4103`
beacon-loop ticks repeating `Host Application = ... -enc <Base64>`, and the other **13** are the initial stager
launch events. In all 3 captures, the readable evidence for the labelled technique sits in `120–700` Qwen-token
events/parts that fit a `3,000` budget, so skipping `> 3,000`-token parts at `3,000` loses no technique evidence
and avoids spending `~3,500` tokens (`~58%` of a `6,000` budget) on an opaque Base64 blob.

**Candidate names in the search query.** Advisory questions name their candidates, true and decoy, and the
whole question is the search query. The decoy names may pull evidence toward decoys. This is a hypothesis;
nothing here measures it. Searching without the candidate list would test it.

**Underfilled searches.** The 9 Nov audit found five development searches returning fewer parts than asked
in every store, cause not diagnosed. The pipeline accepts a short or empty result and still asks the model,
so such a question is answered with little or no evidence. Check `evidence_chunk_ids` counts after a run.

**One sample per capture in the no-retrieval arm.** The seeded sample depends on the capture and the seed,
so all questions on a capture see the same events. That follows D12 as written. Its variance across seeds is
unmeasured; a second seed on the development split would show it.
