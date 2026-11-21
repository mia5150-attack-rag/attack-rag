# Development run of the model conditions on Kaggle

For Xin and Michael (handoff item 26). Written 2026-11-21 by Michel with an AI assistant, from the code on `main`.

**Status: not executed.** Every command below was read against the scripts at commit `5d965e6`, but none has been
run on Kaggle, and no Qwen call has been made through `run_eval.py`. Expect to fix things on the first pass, and
correct this file when you do.

What this run is: the first answers of the two model conditions, no-retrieval and RAG, on the 7 development
captures (48 queries of the main set), scored and compared. It is also where the token budget is chosen: D12
proposes running both conditions at 3,000 and at 6,000 tokens and freezing one value from the results. That makes
four generation runs, 192 answers.

What this file is not: the index build (`KAGGLE_DEV_RUN.md`) or the index restore (`KAGGLE_D36_RESTORE.md`). It
uses the second and adds the generation, scoring and comparison steps. The method of the RAG condition and its
tuning options are in `RAG_ARM.md`.

## Who runs it, and what Michel may see

Xin or Michael. The outputs hold model answers and evidence IDs, so the query writer does not open them (D6).

| File in a run directory | Michel may read it |
| --- | --- |
| `manifest.json` | Yes |
| `scores.json`, the file from `compare_runs.py --out`, the files from `make_report_assets.py` | Yes, pooled numbers only |
| `outputs.jsonl`, `scored_rows.jsonl`, `hand_review_sample.csv` | No |
| Console output of `score_run.py`, `compare_runs.py`, `make_report_assets.py` | Yes |

## Before allocating a GPU

- Your account can open the D36 development index Dataset (`KAGGLE_D36_RESTORE.md`, "Before allocating GPU").
- Kaggle Secrets hold your repository token and Kaggle token, as in that file.
- Pick the commit to run and write its full SHA down. Reported runs need a clean tree at a named commit (D20).
  Do not run from a branch name.
- Two settings are still open and change the run. Agree on them first, or run with the defaults and say so:
  the token budget values (D12 proposes 3,000 and 6,000) and the answer-length cap (`llm.max_tokens`; D40 proposes
  512, which is now the value in the configuration).

## 1. Clone, install, test

Use the clone cell of `KAGGLE_D36_RESTORE.md` section 1 with `COMMIT` set to the commit you chose, then:

```python
%cd /kaggle/working/attack-rag
!bash scripts/setup_gpu_host.sh
```

The script installs `requirements-gpu.lock.txt` and runs the tests. Stop if a test fails.

The restore file pins an older commit for its own acceptance record. This run needs the current code, which has
the evaluation runner. The six files that define the index identity have not changed since the index was built
(`GLOSSARY.md` section 4), and the restore check in step 2 compares their hashes with the index manifest. If
that check fails at your commit, stop and report it; do not bypass it.

## 2. Restore the D36 development index

Run section 2 of `KAGGLE_D36_RESTORE.md` unchanged. It ends with `index`, the path of the restored index folder
(`.../34e71f6f168516b1`). Its checks must print PASS. Optionally run its section 3 for one scoped search.

## 3. Prepare the cleaned development events

The no-retrieval condition samples from the cleaned events of each capture, which are not in the repository.

```python
PROCESSED = "/kaggle/working/data/processed"
!python scripts/prepare_dev_captures.py --output-dir {PROCESSED}/otrf
```

This writes `<capture>.jsonl` for the 7 development captures outside the checkout. Expected: 7 captures, 100,090
events. Do not use the default output folder: the script also writes `cleaning_report_dev.json` there, which git
does not ignore, so the tree would count as changed and every run manifest would record `git_dirty` (D20).

The runs are pointed at this folder with `--override paths.processed={PROCESSED}`. Leave `paths.storage_root`
unset: when it is set, the prompt and query folders are also looked up beneath it, and the run does not find them.

To confirm (Xin): that the events prepared here have the same text as the events the D36 index was built from.
`PIPELINE_STATUS.md` records that the D36 migration left text and vectors unchanged.

## 4. Plumbing check without the model

A dry run answers with a fixed text. For the RAG condition it still opens the index, loads the embedding model
and counts the length of every query, so it tests the path that has only been exercised with stand-ins.

```python
INDEX = str(index)   # from step 2
!python scripts/run_eval.py --system unguided --split dev --dry-run --limit 5 --override retrieval.context_token_budget=3000 --override paths.processed={PROCESSED}
!python scripts/run_eval.py --system rag --split dev --dry-run --limit 5 --override retrieval.context_token_budget=3000 --override paths.processed={PROCESSED} --override vector_store.index_dir={INDEX} --override embedding.device=cuda:0
```

Dry runs are named `..._dryrun-<system>-dev` and are never results. In a dry run the budget is counted as
characters divided by four, since no model tokenizer is loaded.

## 5. The four generation runs

One run per condition and budget. The first run downloads Qwen2.5-7B-Instruct.

```python
for budget in (3000, 6000):
    !python scripts/run_eval.py --system unguided --split dev --override retrieval.context_token_budget={budget} --override paths.processed={PROCESSED}
    !python scripts/run_eval.py --system rag --split dev --override retrieval.context_token_budget={budget} --override paths.processed={PROCESSED} --override vector_store.index_dir={INDEX} --override embedding.device=cuda:0
```

- Each run writes `runs/<date-time>_<system>-dev/` with `outputs.jsonl` and `manifest.json`. The `runs/` folder is
  ignored by git. Check `git status --porcelain` prints nothing before the first run.
- A lost session costs only the unanswered queries. Resume with the same command plus `--run-dir runs/<run id>`.
  The overrides must be identical, or the run refuses to resume.
- To change the answer-length cap, add `--override llm.max_tokens=<n>` to all four commands. Every condition must
  use the same value (D7).
- The RAG run stops before any model call if a query exceeds the embedding model's limit. None does at this
  commit (`scripts/check_question_length.py`).

List the runs with their condition, budget and status:

```python
import json, pathlib
for d in sorted(pathlib.Path("runs").glob("*-dev")):
    m = json.loads((d / "manifest.json").read_text())
    print(d.name, m["evaluation"]["system"], m.get("system_facts", {}).get("evidence_token_budget"), m.get("status"))
```

## 6. Score each run

```python
!python scripts/score_run.py --run-dir runs/<run id>
```

Once per run. It prints the pooled table and the label-shuffle control and writes `scores.json` and
`scored_rows.jsonl`. With 7 captures the intervals are wide and the shuffle control has little power; these
numbers check the pipeline and are reported as development numbers.

For the hand review of answers (D15), add `--review-sample` on the runs you want to read.

## 7. Compare the conditions, per budget

```python
!python scripts/compare_runs.py --baseline runs/<no-retrieval run, 3000> --runs runs/<RAG run, 3000> --out runs/comparison_dev_3000.json
!python scripts/compare_runs.py --baseline runs/<no-retrieval run, 6000> --runs runs/<RAG run, 6000> --out runs/comparison_dev_6000.json
```

Each prints the headline F1 of both runs and the difference, paired by capture, with its interval.

Optional, for the keyword row: `python scripts/run_keyword_baseline.py --split dev`, then
`python scripts/convert_keyword_run.py --keyword-run runs/keyword/dev-<stamp>` and score the converted run.

## 8. Tables for the report

```python
!python scripts/make_report_assets.py --runs runs/<no-retrieval run, 3000> runs/<RAG run, 3000> --comparison runs/comparison_dev_3000.json --out-dir runs/report_dev_3000 --no-figure
```

Repeat for 6,000. The figure needs matplotlib, which is not in the GPU lock file. Either keep `--no-figure` and
let Michel draw it later from the `scores.json` files, or `pip install matplotlib` in a separate step after the
runs, so the run manifests record the locked environment.

## 9. What to record

- GPU allocation time for the whole session in the team sheet, including setup, downloads and idle time.
- Per run, from `manifest.json`: seconds per session, and tokens in and out (`generation`). These replace the
  estimates in the proposal and in D12.
- Per run, from the same place: the longest answer and the number of answers that reached the answer-length cap
  (`tokens_out_longest`, `answers_at_output_cap`). An answer at the cap was probably cut off (D40).
- Peak GPU memory during the 6,000-token runs (`nvidia-smi`). Untested at that prompt size.
- How many answers had little or no evidence (`evidence_chunk_ids` in `outputs.jsonl`; `RAG_ARM.md` section 4,
  "Underfilled searches").
- Anything that had to be changed to make a command work.

Save the whole `runs/` folder as a private Dataset before the session ends. Notebook code alone is not a backup.

## 10. Choosing the budget

Xin and Michael read the two comparisons, the timing and the memory, and freeze one value (D5, D12). Record it on
D12 with the reason. Freeze the answer-length cap at the same time, from the counts in the manifests (D40). The pieces of 3,000 to 4,000 tokens described in `RAG_ARM.md` section 4 bear on the choice:
at 3,000 neither condition is shown them, at 6,000 they fit and take more than half of the budget (item 33).

After the freeze, any setting shared by the conditions stays fixed for the test run (D5).

## Not verified

- Any command in this file on Kaggle.
- `run_eval.py` with the real embedding model, the restored D36 index and `LocalClient`.
- Budget counting and packing speed with the Qwen tokenizer inside a run.
- That the restored index manifest has every field `run_eval.py` reads (`model`, `revision`, and in the checkpoint
  `status`, `captures`, `committed_parts`). The restore checks in step 2 read the same fields, which is a good
  sign and not a test.
- Time and memory at prompts of about 3,400 and 6,400 tokens.
