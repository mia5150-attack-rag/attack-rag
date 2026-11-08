# Running on Kaggle (reference environment)

For the existing seven-development-capture index, use the
[restore-only quickstart](KAGGLE_RESTORE_QUICKSTART.md). It does not rebuild an index or
load Qwen. Start there for Michael's recipient-side access/search check.

Every number in the report comes from Kaggle, on one accelerator type. Local machines are for code and GPU-free work.
Items marked (verify) come from the course handbook or my recollection of Kaggle, and have not been tested by us.
Kaggle menu names change, so use these as a guide.

## What the handbook says
Kaggle offers GPUs similar to Colab's, a weekly quota of around 30 hours, and somewhat more predictable sessions.
Plan for about 15 GB of GPU memory per job.

## One-time setup (each of you, on your own Kaggle account)
1. Create a Kaggle account. GPU and internet access may require phone verification (verify).
2. Create a private notebook. In its settings, choose a GPU accelerator and turn Internet on (verify names).
3. Choose the GPU T4 x2 accelerator, the only GPU option Kaggle offered when checked on 2026-09-27 (D19). Use one of
   the two GPUs per job. The manifest records the GPU name, and results from different GPU models must not sit in
   one comparison.
4. On GitHub, create a fine-grained personal access token limited to this one repository, read-only, with an expiry date.
5. In the notebook editor's top menu, Add-ons > Secrets, store it under the name GITHUB_TOKEN. Never paste a token into a cell.
   Optionally add a Hugging Face read token as HF_TOKEN: without it, the first 7B download took about 7 minutes.

## First cell of every session
Use the updated credential-safe clone cell in [KAGGLE_DEV_RUN.md](KAGGLE_DEV_RUN.md).
It sets EXPECTED_COMMIT and CUDA_VISIBLE_DEVICES without putting the token in a clone URL.
Each session uses a known full commit. Do not use the old credential-in-URL clone pattern.
After the safe clone, run `bash scripts/setup_gpu_host.sh` from the checkout. Complete the
first installation/test check with the accelerator set to None; enable one T4 for index builds.

## Pinning after the trial
The first setup installs unpinned versions and warns you. After a run that works:
`python scripts/pin_env.py > requirements-gpu.lock.txt`, review the file, and commit it. From then on the setup script installs
exactly those versions. Torch comes from the Kaggle image and is recorded in the manifest and lock file as a comment only.

## Keep results across sessions
Set `paths.storage_root` (for example `/kaggle/working`) so runs, caches and adapters land in one place.
Files there survive only if the notebook version is saved (verify how outputs are kept and any size cap), and they can be
downloaded or saved as a Kaggle Dataset (verify). Copy runs, the response cache and any adapter out before a session ends.
The evaluation runner resumes from its output file, so an interrupted run continues on the next session.

## Workflow between the three of us
1. Write and test code locally, then commit/push under D29 (branches and pull requests optional).
2. In Kaggle, clone the merged commit. Never edit code inside the notebook.
3. Reported runs come from a "Save Version" run (verify) of a notebook that only calls into `src/`.
4. A run is valid for the report only if its manifest shows the reference platform, the agreed GPU model, and `git_dirty: false`.

## Trial timing task
In the trial, on Kaggle: confirm the accelerator, confirm 4-bit loading of the local model works, time one generation, note peak memory.
Also record install time and any package conflicts. If installs or timing fail, decision D19 is reopened.

The script is `notebooks/trial/step6_qwen_timing.py`. After the first cell, in a new cell:

```bash
%%bash
cd attack-rag
python notebooks/trial/step6_qwen_timing.py                                              # Qwen2.5-7B, 4-bit
python notebooks/trial/step6_qwen_timing.py --model Qwen/Qwen2.5-3B-Instruct --quant none  # optional, 16-bit
```

Each run writes a JSON record to `runs/`. Download it before the session ends.
