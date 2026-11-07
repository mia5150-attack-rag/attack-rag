# Move the Attack-RAG Pipeline to Kaggle

Instructions for moving the pipeline and index onto Kaggle, the reference platform (D19, D20). Setup details are in
`docs/KAGGLE.md`. Schedule and owners are tracked in the team spreadsheet.

**Goal:** All reported results come from Kaggle (D19). Retrieval and generation both run there, so any of us can rerun
them.

## Ground rules

- Code lives in GitHub. The notebook only runs it. Every run starts by cloning the repo at a named commit.
- Retrieval checks and prompt work use the 7 development captures only (D5). The 59 test captures stay untouched until
  the freeze.
- Michel stays out of raw log output and prompt tuning (D6).
- Every run records its commit hash, the GPU used and the run time. Each of us logs our own GPU hours in one shared
  sheet, so we can watch the 20-hour ceiling.

## Get Xin and Michael onto Kaggle

Michel's own setup is done. Each of you does the following on your own account.

1. Create a free Kaggle account and verify your phone number in settings. Notebooks need this for internet access.
2. Send Michel your Kaggle username. He adds you as an editor on `attack-rag-trial`. The notebook stays Private.
3. Open the notebook and check that you can see it.
4. On GitHub, create your own fine-grained personal access token. Set the resource owner to `mia5150-attack-rag`,
   limit it to the `attack-rag` repository, set Contents to read-only, and give it an expiry date. Copy the value when
   GitHub shows it. It appears only once.
5. In the notebook, choose Add-ons, then Secrets. Add a secret named `GITHUB_TOKEN` and make sure it is switched on for
   this notebook. Secrets belong to each account, so Michel's does not carry over to yours. Never paste the token into
   a cell, the repo or chat.
6. Check the secret. Run this cell. It prints only "loaded" or "empty":

   ```python
   from kaggle_secrets import UserSecretsClient
   print("loaded" if UserSecretsClient().get_secret("GITHUB_TOKEN") else "empty")
   ```

7. In notebook settings, turn Internet on. Choose the T4 GPU only for sessions that need a GPU, and use one GPU per job.

## First cell of every session

Executable cells and acceptance checks are in [KAGGLE_DEV_RUN.md](KAGGLE_DEV_RUN.md).
Use its credential-safe clone cell and --dev/--device options; no code edits inside the notebook.

- Kaggle wipes its files when a session ends, so each session clones the repo again. Use the first-cell code in
  `docs/KAGGLE.md` and set `EXPECTED_COMMIT` to the commit you want. Then run `bash scripts/setup_gpu_host.sh`. Do not
  edit code inside the notebook. Change it in the repo and re-clone.
- If the clone fails, do not share the error text. It can include the clone URL with your token in it.

## Check the setup

- Run the tests in a CPU session first. Problems with install or token access then show up before any GPU time is used.
- After the first successful clone, your token's entry on GitHub should show a recent last-used date.

## Move the index (Xin)

- Regenerate the cleaned data for each of the 7 development captures with
  `scripts/clean_otrf_data.py --capture-id <ID>`. The script takes one ID per run, so loop over the 7.
- Build the index with `scripts/index_cleaned_otrf.py`, passing `--capture-id` for each of the 7. The script's embedder
  now accepts `--dev --device cuda:0 --platform kaggle`; no source edit is needed. The --dev
  option reads the frozen split and selects all seven development captures. D19/D20 require one T4.
- Note the build time and the part count.
- Save the index folder as a private Kaggle Dataset, so it is not rebuilt each session.

Fallback if the GPU build is too slow or costs too many GPU hours: upload the local index as a private Kaggle Dataset.
The manifest and the report must then mark it as built off-platform (D19, D20).

## Keep results across sessions

- Set `paths.storage_root` to `/kaggle/working`. Copy runs and caches out, or save them as a Dataset, before a session
  ends. Files there survive only if you save the notebook version.
