# Development run of the model conditions on Kaggle

For Xin and Michael (handoff item 26). Written 2026-11-21 by Michel with an AI assistant, from the code on `main`.

**Current handoff, recorded 2026-11-24:** the 59-capture **test** index completed
and its private backup/restore passed engineering acceptance; see
[the artifact record](KAGGLE_TEST_INDEX_BUILD.md). It is not the input to this
development run. Per the Nov 23 meeting update (`a82c09b`), use the seven-capture
development index, **3,000 tokens only**, two arms / **96 answers**. The latest
configuration must be pinned for the new run; the historical eight-answer pilot
pin below is not the new development configuration. D40 is settled at **512 answer
tokens**, and the D6 amendment was confirmed by Michael and Xin on Nov 24
(`4daef69`): Michel may read development outputs/logs, but does not tune prompts or
retrieval and must not open test artifacts before the test run is complete.
Keep v0001 and the existing parser unchanged for the first 96 answers; review the
techniques-plus-NONE conflict across that run afterward (`6669f58`). Historical
Nov 22 budget comparisons below do not reopen D12. Section 9 now includes the
private backup command; do not use the owner-specific pilot launcher to save a full run.

**Latest status on 2026-11-22: the efficient-attention candidate generated all eight
pilot answers at `51386e3`.** Both 6,000-token conditions completed without a memory
error on the two tested questions. These questions cover only one dev capture;
the full 48-question comparison remains pending. One answer mixed a technique list
with NONE and needs Michael's private review. Private backup recovery succeeded
after shortening an overlong Dataset title; all 25 restored file checksums passed
on Kaggle and Xin's Mac. The GPU session is off. Budget/cap are not frozen.

**Notebook publication status:** the latest first-cell handoff is a saved draft,
not a confirmed new version. Xin approved a code-only save, but Safari controls
failed with `noWindowsAvailable` before it could be completed. Last observed
version counter: 7. An editor should choose **Save Version → Quick Save → Never
save output**, save, and verify the resulting version number. Do not select
Save & Run All or attach private outputs; the backup Dataset is separate.

**Earlier automatic-path pilot:**
At the execution pin below, setup passed 276 tests with one warning, index/input
preflight completed seven capture audits and 192 retrieval checks, and Qwen generated
two answers per condition at 3,000 evidence tokens. The no-retrieval pilot at 6,000
failed with CUDA out of memory in attention; the RAG pilot at 6,000 was not reached.
The private backup was restored and all 21 checksums verified; the GPU session was
stopped. Do not launch the full sweep until the memory issue is resolved and all
pilot conditions are reviewed. See [the freeze review](CONFIGURATION_FREEZE_REVIEW.md)
for pooled observations and [the Qwen guide](QWEN_KAGGLE_GUIDE.md) for an explanation.

**2026-11-22 local preflight correction:** checkout paths and source compatibility below
were corrected locally. The new guard has local tests; this is not Kaggle acceptance.
SFT/LoRA is out of scope (D13). The pilot and all four development runs need only the
existing seven-capture Dataset. Do not build or inspect the 59 test captures for the pilot;
the Kaggle indexer blocks them until the configuration freeze (D5).

**Candidate generation execution pin:** `51386e3a9c71ad978ec114449d7b6329ca511dbc`.
Use this exact pin to resume the eight-answer candidate pilot without changing its
identity, with `llm.attention_backend=efficient_sdpa` in every command. It is not
a frozen test configuration. The automated new-pilot helper at this historical
pin has the overlong backup title noted above; use the subsequent title-fix commit
for a new automated attempt, or the recorded metadata-only recovery for this one.
Later generation-code changes require fresh runs at a new recorded pin.

What this run is: the first answers of the two model conditions, no-retrieval and RAG, on the 7 development
captures (48 queries of the main set), scored and compared. The token budget is frozen at 3,000 for both
conditions (D12, team meeting of 2026-11-23; the 6,000 candidate is dropped). That makes two generation runs, 96
answers. The 22 Nov records in this file that mention 6,000 are kept as history.

What this file is not: the index build (`KAGGLE_DEV_RUN.md`) or the index restore (`KAGGLE_D36_RESTORE.md`). It
uses the second and adds the generation, scoring and comparison steps. The method of the RAG condition and its
tuning options are in `RAG_ARM.md`.

## Modification history

| Date and contributor | Commit | Change and reason | Verification |
| --- | --- | --- | --- |
| 2026-11-24, Xin with an AI assistant | Documentation update after `6669f58`; execution pin unchanged | Added an account-independent private backup cell with exact-version download/checksum verification and explicit artifact selection. Reconciled D40/D6 and removed stale pilot-pin instructions from the active setup. | Python-cell syntax and synthetic local packaging/restore checked; this new backup cell has not run on Kaggle. No model calls or Dataset creation. |
| 2026-11-22, Xin with an AI assistant | Documentation-only session close; generation pin unchanged | Recorded saved-draft versus saved-version status and the code-only publication procedure, to avoid treating an incomplete UI action as a completed handoff. | Draft saved and GPU off observed; new version unconfirmed after Safari control failure. No new model calls. |
| 2026-11-21, Michel with an AI assistant | `b7b8349` | Initial development runbook: restore, prepare events, dry run, four budget/condition runs, scoring and comparison. | Read against code at `5d965e6`; not executed on Kaggle. |
| 2026-11-22, Xin with an AI assistant | `7e35b62` | Corrected the checkout path and removed duplicate setup. Added a narrow source-compatibility check so the cleaner's comment rewrite does not falsely reject the saved index, while executable changes still fail. Added regenerated-input validation and a small real-model pilot with resume instructions. | 275 local tests passed, 1 skipped; Python-cell syntax checked. The guard was checked against original Git source, not a newly downloaded Kaggle artifact. No GPU/model run. |
| 2026-11-22, Xin with an AI assistant | `28d7fe2` | Recorded the exact development code pin and restore-cell assignments so teammates use a reproducible version rather than moving `main`. | Documentation change; development pin remains `7e35b6222e51bb829a7edfe879f4c86ff7702b92`. Not a test-configuration freeze. |
| 2026-11-22, Xin with an AI assistant | Execution `7e35b62`; diagnostic additions not yet committed | Recorded actual Kaggle preflight, four generated pilot answers and the 6,000-token attention-memory failure. Added a synthetic attention probe to investigate kernel feasibility before changing generation. | Private backup restored with 21 checksums verified. Full local suite: 285 passed, 1 skipped; probe guards and existing client unit tests: 13 passed. Probe not yet run on Kaggle; no model execution fix adopted. |
| 2026-11-22, Xin with an AI assistant | Diagnostic execution `502667c` | Published the guide, draft freeze review and synthetic probe; ran the probe on Kaggle T4 at lengths 64 and 6,500. | All four synthetic operations completed with finite output. At 6,500, automatic GQA peaked at 10.51 GiB allocated versus 0.216 GiB for explicit KV repetition plus efficient SDPA. Small reference comparison passed. Downloaded ZIP checksum matched; session stopped. Full Qwen pilot still pending; no generation fix or freeze adopted. |
| 2026-11-22, Xin with an AI assistant | Candidate execution `51386e3`; subsequent storage-title fix | Added opt-in efficient attention, mask registration, cache isolation, execution facts and the committed pilot launcher. Retested all four conditions in new run folders. | Kaggle setup: 303 passed, one warning. Preflight: 7 capture audits / 192 searches. All 8 pilot answers generated; one format conflict flagged. Upload initially failed on title length; metadata-only recovery saved/restored 25 verified files. No full sweep, test processing or freeze. |
| 2026-11-23, Michel with an AI assistant | Documentation only, with the commit that sets `retrieval.context_token_budget: 3000` | Reduced the run to the frozen 3,000-token budget (D12): two generation runs, one comparison. Recorded the D6 amendment under which Michel launches the 25 Nov run, and which steps stay with Michael or Xin. Sections 5 and 7 to 10. | Read against the scripts; not executed on Kaggle. The loops were not rerun. |
| 2026-11-25, Michel with an AI assistant | Execution `6669f58`; documentation only | First full development run: 96 answers at 3,000 evidence tokens and a 512 answer cap, scored and compared. Attempt 1 stopped at the regenerated-input validation on a torch mismatch (image 2.11.0+cu130, index manifest 2.10.0+cu128). Attempt 2 added notebook cells that align the PyTorch family to the manifest, cache the embedding model before validation, sample GPU memory, and include `prepared-dev-validation` in the backup. Provisional until Xin and Michael confirm; see the handoff entries of 2026-11-25. | Executed on Kaggle: 318 passed, one warning (before and after alignment); 2,174 checksums; 7 captures, 100,090 events; 48 queries, 192 results; both dry runs; pilot and full run completed with no answer at the cap; section 9.1 backup cell ran and verified 37 files (`smichelhebert/attack-rag-dev-results-005e6056/1`). |

For later changes, record the date, contributor, commit, what changed, why, and whether
the check was local or executed on Kaggle. Record failed attempts and fixes as well as
successful runs. Keep answer text, evidence IDs and credentials out of this history
(D6); retain those only in the private run artifacts. Documentation-only history edits
do not change the execution pin unless runnable code or procedure requires a new pin.

## Who runs it, and what Michel may see

Michel launches the Nov 25 development run; Xin and Michael own prompt/retrieval changes.

**Run of 25 Nov (team meeting of 2026-11-23):** Michel launches the generation, scoring and comparison steps and
shares the results. After this first run, Xin and Michael adjust the set-up on the development captures and rerun;
each change is a new commit or recorded override, in new run folders. Michel does not revise prompts or choose
retrieval settings.

**D6 amendment confirmed on Nov 24 by Michael and Xin** (`4daef69`): Michel may
read development outputs/logs and inspect failed development steps. He does not
revise prompts or choose retrieval settings. He does not open test-split outputs,
the test index or `data/labels/` before the frozen test run is complete. Scoring
rules are unchanged. The table below is for this development run only.

| File in a run directory | Michel may read it |
| --- | --- |
| `manifest.json` | Yes |
| `scores.json`, the file from `compare_runs.py --out`, the files from `make_report_assets.py` | Yes, pooled numbers only |
| Development `outputs.jsonl`, `scored_rows.jsonl`, `hand_review_sample.csv`, private run logs | Yes, under the confirmed D6 amendment |
| Console output of `score_run.py`, `compare_runs.py`, `make_report_assets.py` | Yes |

## Before allocating a GPU

- Your account can open the D36 development index Dataset (`KAGGLE_D36_RESTORE.md`, "Before allocating GPU").
- Kaggle Secrets hold your repository token and Kaggle token, as in that file.
- Pick the commit to run and write its full SHA down. Reported runs need a clean tree at a named commit (D20).
  Do not run from a branch name.
- The token budget is frozen at 3,000 (D12); the development answer cap is settled
  at 512 (D40). Retain v0001/parser unchanged for the first comparison.

## 1. Clone, install, test

Use the clone/setup cell of `KAGGLE_D36_RESTORE.md` section 1. Before executing it, set
`COMMIT` to a full clean commit containing the evaluation runner **and**
`scripts/verify_d36_source_compatibility.py`, and set
`ALLOW_D36_COMMENT_COMPATIBILITY = True`. Set your own GitHub Secret name as needed.
For the new development run, edit those assignments **inside the restore clone cell** to
`COMMIT = "6669f58b95df3861261213b27aa8a9634fb3af73"` (or a newer explicitly agreed full SHA) and
`ALLOW_D36_COMMENT_COMPATIBILITY = True`; do not execute the old assignments afterward.
That cell already installs packages, runs the tests and prepares the storage client;
do not install a second time. Then change to the checkout it actually created:

```python
import os
os.chdir(repo)   # /kaggle/working/attack-rag-d36-recipient, not /kaggle/working/attack-rag
assert subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == COMMIT
assert not subprocess.check_output(["git", "status", "--porcelain"], text=True).strip()
```

The setup script installs `requirements-gpu.lock.txt` and runs the tests. Stop if a test fails.

The restore file's default pin is older than the evaluation runner. The six held files
are unchanged, but the D36 manifest additionally records `ingest/clean.py`, whose comments
were rewritten. Step 2 now has a narrow, tested compatibility mode: original manifest
hashes must match Git blobs at the original build; current index source must match exactly
except for comment/docstring-only changes in that cleaner. It writes a receipt without
editing the manifest. If any guard fails, stop; do not remove it or relabel the saved index.

## 2. Restore the D36 development index

Run section 2 of `KAGGLE_D36_RESTORE.md` with the variables set in step 1. It ends with `index`, the path of the restored index folder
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

Before generation, verify newly prepared events against the restored index using the
existing development validator (counts, event IDs, regenerated part IDs and sampled text):

```python
validation = run / "prepared-dev-validation"
with (run / "prepared-dev-validation.log").open("w") as log:
    checked = subprocess.run([sys.executable, "scripts/validate_dev_retrieval.py",
        "--index-dir", str(index), "--input-dir", PROCESSED + "/otrf",
        "--allow-d36-comment-compatibility",
        "--device", "cuda:0", "--platform", "kaggle", "--output-dir", str(validation)],
        cwd=repo, stdout=log, stderr=subprocess.STDOUT, timeout=900)
assert checked.returncode == 0, "Inspect private validation log; do not generate yet"
prepared = json.loads((validation / "summary.json").read_text())
assert prepared["status"] == "completed"
assert len(prepared["captures"]) == 7 and len(prepared["queries"]) == 48
assert sum(len(q["results"]) for q in prepared["queries"]) == 192
print("PASS: regenerated development inputs and restored index checked")
```

This is an engineering check with sampled stored-text comparison, not exhaustive semantic
equivalence or relevance acceptance. Keep the log and summary private (D6).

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

## 5. Small real-model pilot, then the two generation runs

### Memory investigation before retrying

The Nov 22 failure is a model-execution issue, not a reason to rebuild the index
or silently lower D12. A candidate diagnostic is `scripts/probe_qwen_attention.py`.
Use a new clean commit containing that script; do not paste a replacement attention
implementation into the notebook. The probe reads no project data and downloads no
model. It compares synthetic Qwen-shaped grouped-query attention with an explicit
KV-head repetition plus memory-efficient SDPA candidate. The latter disallows math
fallback and first checks its output against a small math reference.

In the locked Kaggle environment with one visible GPU, first run a small probe,
then the larger probe, retaining receipts outside the checkout:

```bash
CUDA_VISIBLE_DEVICES=0 python scripts/probe_qwen_attention.py --sequence-length 64 --output /kaggle/working/attention-probe-small.json
CUDA_VISIBLE_DEVICES=0 python scripts/probe_qwen_attention.py --sequence-length 6500 --output /kaggle/working/attention-probe-large.json
```

Inspect the JSON even if the command exits nonzero: failure of the automatic path
is a useful diagnostic. The 6,500 value is a synthetic sequence length, not a new
evidence budget or a guarantee that all real prompts fit. A successful single-layer
probe does not prove full-Qwen memory safety, answer equivalence or the actual
backend selected in the failed run. Implement a candidate client change only after
reviewing the diagnostic, record it, then repeat both conditions and budgets with
the same execution path. Keep original failed artifacts and use new run folders
after any code/settings change.

### Pilot and full run commands

**Efficient attention candidate:** the default `llm.attention_backend=auto` is
unchanged. The repeat pilot used `llm.attention_backend=efficient_sdpa` in every
condition. Retain it when resuming that comparison after Michael's format review;
do not mix execution paths. This registers an explicit attention function and the standard
SDPA mask through Transformers 5.0.0's public interfaces, repeats KV heads, and
permits only PyTorch's efficient kernel. Unsupported execution fails rather than
falling back silently. Manifests record the requested/selected implementation and
resolved model revision; cache keys distinguish the execution paths.

`scripts/run_kaggle_qwen_pilot.py --run-dir <new path below /kaggle/working>
--expected-commit <exact clean SHA>` automates this candidate's seven-capture
restore, regenerated-input validation, eight-answer pilot and verified private
backup under Xin's account. The notebook supplies `MIGRATION_KAGGLE_TOKEN` only
to the launcher process from Kaggle Secrets; ordinary model children do not
inherit it. It requires the locked environment to be installed and tested first.
The helper does not run the full sweep or test split. A failed attempt is retained
and backed up when storage is available. Do not reuse the Nov 22 automatic-path
pilot folders for this changed implementation. The candidate passed the eight-answer
Qwen pilot at `51386e3`, not every development prompt. Record its selection explicitly
for the full comparison; no team freeze is implied. That execution's backup title
was too long; use the later storage-title correction for a new automated attempt.

After the dry runs pass, run two questions per arm at the frozen budget first. These are actual
model calls, not dry runs, and use Qwen's tokenizer. Reuse explicit run folders for the full
runs, so the pilot answers are resumed rather than duplicated. Never reuse these folders
after changing settings, prompt or commit; preserve failed attempts and use new folders.

```python
RUN_ROOT = run / "evaluation"   # outside the checkout; preserve this folder before session end
RUN_ROOT.mkdir(exist_ok=False)
RUN_DIRS = {}

def evaluation_command(system, budget):
    command = [sys.executable, "scripts/run_eval.py", "--system", system, "--split", "dev",
        "--override", f"retrieval.context_token_budget={budget}",
        "--override", "llm.attention_backend=efficient_sdpa",
        "--override", "llm.max_tokens=512",
        "--override", f"paths.processed={PROCESSED}",
        "--override", f"paths.runs={RUN_ROOT}"]
    if system == "rag":
        command += ["--override", f"vector_store.index_dir={INDEX}",
                    "--override", "embedding.device=cuda:0"]
    return command

for budget in (3000,):   # D12: frozen at 3,000 on 2026-11-23
    for system in ("unguided", "rag"):
        before = set(RUN_ROOT.glob("*/manifest.json"))
        command = evaluation_command(system, budget) + ["--limit", "2"]
        with (run / f"pilot-{system}-{budget}.log").open("w") as log:
            pilot = subprocess.run(command, cwd=repo, stdout=log, stderr=subprocess.STDOUT)
        assert pilot.returncode == 0, "Stop and inspect the private pilot log"
        added = set(RUN_ROOT.glob("*/manifest.json")) - before
        assert len(added) == 1, "Expected exactly one new pilot run"
        RUN_DIRS[f"{system}-{budget}"] = str(added.pop().parent)
        (run / "evaluation-run-map.json").write_text(json.dumps(RUN_DIRS, indent=2))
```

Inspect answers privately for formatting, token accounting, evidence counts, output-cap
hits and peak memory. A two-question pilot cannot establish quality
across all seven captures. Do not launch the full sweep unattended before this review.

One run per condition. The first run downloads Qwen2.5-7B-Instruct.

```python
for budget in (3000,):   # D12: frozen at 3,000 on 2026-11-23
    for system in ("unguided", "rag"):
        command = evaluation_command(system, budget) + ["--run-dir", RUN_DIRS[f"{system}-{budget}"]]
        with (run / f"full-{system}-{budget}.log").open("w") as log:
            completed = subprocess.run(command, cwd=repo, stdout=log, stderr=subprocess.STDOUT)
        assert completed.returncode == 0, "Stop and inspect the private run log"
```

- These commands resume the two timestamp-named folders under `RUN_ROOT`, containing
  `outputs.jsonl` and `manifest.json`. Pass those actual paths to scoring/comparison/report
  commands below instead of the illustrative `runs/<run id>` placeholders. Check
  `git status --porcelain` prints nothing before the first run.
- `--run-dir` resumes an **existing** manifest; it cannot create a new run. The pilot
  deliberately omits it, records the created paths in `evaluation-run-map.json`, and
  the full sweep resumes those paths. To resume after session loss, restore the private
  outputs and load that map; keep all original overrides (including `paths.runs`)
  and input/index paths identical, or the run refuses to resume.
- To change the answer-length cap, add `--override llm.max_tokens=<n>` to both commands. Every condition must
  use the same value (D7).
- The RAG run stops before any model call if a query exceeds the embedding model's limit. None does at this
  commit (`scripts/check_question_length.py`).

List the runs with their condition, budget and status:

```python
import json, pathlib
for d in sorted(RUN_ROOT.glob("*-dev")):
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

## 7. Compare the conditions

```python
!python scripts/compare_runs.py --baseline runs/<no-retrieval run, 3000> --runs runs/<RAG run, 3000> --out runs/comparison_dev_3000.json
```

It prints the headline F1 of both runs and the difference, paired by capture, with its interval.

Optional, for the keyword row: `python scripts/run_keyword_baseline.py --split dev`, then
`python scripts/convert_keyword_run.py --keyword-run runs/keyword/dev-<stamp>` and score the converted run.

## 8. Tables for the report

```python
!python scripts/make_report_assets.py --runs runs/<no-retrieval run, 3000> runs/<RAG run, 3000> --comparison runs/comparison_dev_3000.json --out-dir runs/report_dev_3000 --no-figure
```

The figure needs matplotlib, which is not in the GPU lock file. Either keep `--no-figure` and
let Michel draw it later from the `scores.json` files, or `pip install matplotlib` in a separate step after the
runs, so the run manifests record the locked environment.

## 9. What to record

- GPU allocation time for the whole session in the team sheet, including setup, downloads and idle time.
- Per run, from `manifest.json`: seconds per session, and tokens in and out (`generation`). These replace the
  estimates in the proposal and in D12.
- Per run, from the same place: the longest answer and the number of answers that reached the answer-length cap
  (`tokens_out_longest`, `answers_at_output_cap`). An answer at the cap was probably cut off (D40).
- Peak GPU memory during the runs (`nvidia-smi`).
- How many answers had little or no evidence (`evidence_chunk_ids` in `outputs.jsonl`; `RAG_ARM.md` section 4,
  "Underfilled searches").
- Anything that had to be changed to make a command work.

Save `RUN_ROOT` and the enclosing `run` folder's receipts/validation/logs as a private
Dataset before the session ends. Also preserve repository `runs/` if scoring/cache outputs
were placed there. Notebook code alone is not a backup.

### 9.1 Save and verify a private Dataset under your own account

Do **not** run `run_kaggle_qwen_pilot.py` to do this: that launcher runs model calls
and targets Xin's pilot account. Reuse the storage helpers already present at
`6669f58` instead. No Qwen calls or index rebuild are needed for this backup.

Run the cell below after generation/scoring/comparison finish writing files. It uses
`repo`, `run`, `storage` from the restore/setup cell and `RUN_ROOT` from section 5.
Set `OWNER` to your own Kaggle username. Your enabled `KAGGLE_API_TOKEN` Secret
must belong to that account; never paste its value into the cell. The helper uses
`public=False` and creates a new Dataset, then downloads exact version `/1` and
checks every packaged file hash. It does not add collaborators.

The selected folders include the evaluation runs, top-level run JSON/log receipts,
validation/receipts, and repository `runs/` (where sections 7–8 place comparisons and
tables). Review the selection: use a clean development-only checkout; do not include
credentials, unrelated runs or test artifacts. Add any results saved elsewhere to
`EXTRA_DIRS`. Restored indexes, model caches and installed packages are deliberately
excluded. The `.bin` container is packaging, **not encryption**.

```python
import json, os, shutil, subprocess, sys
from pathlib import Path
from uuid import uuid4
from kaggle_secrets import UserSecretsClient
from scripts.run_kaggle_timestamp_migration import package_opaque, unpack_opaque

OWNER = "YOUR_KAGGLE_USERNAME"
EXTRA_DIRS = []  # e.g. [Path("/kaggle/working/extra-dev-report")]
if OWNER == "YOUR_KAGGLE_USERNAME":
    raise ValueError("Set OWNER to your own Kaggle username")
if not RUN_ROOT.is_dir() or not any(RUN_ROOT.rglob("manifest.json")):
    raise ValueError("RUN_ROOT must contain the development run manifests")

backup = Path("/kaggle/working") / f"dev-backup-{uuid4().hex[:8]}"
receipts = backup / "receipts"
receipts.mkdir(parents=True)
for pattern in ("*.log", "*.json"):
    for source in run.glob(pattern):
        if source.is_file():
            shutil.copy2(source, receipts / source.name)

inputs = [(RUN_ROOT, "evaluation"), (receipts, "receipts")]
for name in ("validation", "receipts"):
    if (run / name).is_dir():
        inputs.append((run / name, f"run-{name}"))
if (repo / "runs").is_dir():
    inputs.append((repo / "runs", "repository-runs"))
for i, directory in enumerate(EXTRA_DIRS):
    directory = Path(directory).resolve()
    if not directory.is_dir() or backup.is_relative_to(directory):
        raise ValueError("Extra directory missing or contains the backup destination")
    inputs.append((directory, f"extra-{i}"))

upload = backup / "upload"
hashes = package_opaque(upload, inputs)
if not hashes:
    raise RuntimeError("No files selected")
reference = f"{OWNER}/attack-rag-dev-results-{uuid4().hex[:8]}"
(upload / "dataset-metadata.json").write_text(json.dumps({
    "id": reference,
    "title": "Attack RAG private development results",
    "licenses": [{"name": "other"}],
    "description": "Private development outputs and diagnostics. Retain upstream terms; no additional license grant.",
}))
helper = str(repo / "scripts/run_kaggle_timestamp_migration.py")
restored = backup / "restored"
token = UserSecretsClient().get_secret("KAGGLE_API_TOKEN").strip()
env = dict(os.environ, KAGGLE_API_TOKEN=token, PYTHONPATH=str(storage))
try:
    for operation, folder, ref in (
        ("create", upload, reference),
        ("download-opaque", restored, reference + "/1"),
    ):
        with (backup / f"{operation}.log").open("w") as log:
            result = subprocess.run(
                [sys.executable, helper, "--storage-op", operation,
                 "--reference", ref, "--folder", str(folder)],
                cwd=repo, env=env, stdout=log,
                stderr=subprocess.STDOUT, timeout=1800,
            )
        if result.returncode:
            raise RuntimeError(f"{operation} failed; keep session and inspect its private log")
finally:
    del token, env

verified = unpack_opaque(restored)
if verified != len(hashes):
    raise RuntimeError("Restored file count differs")
receipt = {"dataset": reference + "/1", "verified_files": verified,
           "backup_verified": True,
           "commit": subprocess.check_output(
               ["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()}
(backup / "verification.json").write_text(json.dumps(receipt, indent=2))
print(f"VERIFIED private backup: {reference}/1 — {verified} files")
```

Do not stop the session unless verification passes or another durable copy is
confirmed. If upload succeeds but verification fails, retain the Dataset reference
from `upload/dataset-metadata.json` and retry download/verification separately; do
not rerun generation. The final verification receipt lives outside the uploaded
archive, so retain it separately (download it or save it with private notebook
outputs). A backup of an incomplete run does not make the evaluation complete.

Record the versioned Dataset reference, commit, verified file count and GPU time in
the team handoff. After verification, the owner may grant Xin/Michael Dataset access
through Kaggle's sharing controls; the backup cell grants nobody access. Keep the
Dataset private and do not share tokens or raw answers in chat/public notebook output.

This exact new full-development backup cell has not been executed on Kaggle. Its
packaging/storage helpers were used for the verified pilot backup; local synthetic
packaging/restore and cell syntax checks do not replace the run-time verification.

## 10. After the first run

The budget is no longer chosen from this run: it was frozen at 3,000 on 2026-11-23 (D12). Michael's inspection of
21 Nov bears on that value: at 3,000 neither condition is shown the pieces of 3,000 to 4,000 tokens described in
`RAG_ARM.md` section 4 (item 33).

Xin and Michael read the comparison, the timing and the answer-length counts in the manifests, then adjust the
set-up on the development captures and rerun. Still to freeze before the test run (Stage 2,
`CONFIGURATION_FREEZE_REVIEW.md`): the attention setting and any retrieval or prompt
change made after this run. Record each on its decision with the reason.
The answer cap is already settled at 512 (D40, Nov 24); still inspect cap hits and
incomplete answers. Any later change is a new recorded development configuration.

After the freeze, any setting shared by the conditions stays fixed for the test run (D5).

## Not verified

- Any command in this file on Kaggle.
- `run_eval.py` with the real embedding model, the restored D36 index and `LocalClient`.
- Budget counting and packing speed with the Qwen tokenizer inside a run.
- That the restored index manifest has every field `run_eval.py` reads (`model`, `revision`, and in the checkpoint
  `status`, `captures`, `committed_parts`). The restore checks in step 2 read the same fields, which is a good
  sign and not a test.
- Time and memory at prompts of about 3,400 and 6,400 tokens.
