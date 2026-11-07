# Move the Attack-RAG Pipeline to Kaggle

Instructions for moving the pipeline and index onto Kaggle, the reference platform (D19, D20). Setup details are in
`docs/KAGGLE.md`. Schedule and owners are tracked in the team spreadsheet.

## One-time setup (each person, on their own Kaggle account)

1. Create a free Kaggle account and verify your phone number in settings. Notebooks need this for internet access.
2. Send Michel your Kaggle username. He adds you as an editor on `attack-rag-trial`. The notebook stays Private.
3. Open the notebook and check that you can see it.
4. On GitHub, create a fine-grained personal access token. Limit it to the `attack-rag` repository, read-only, with an
   expiry date.
5. In the notebook, choose Add-ons, then Secrets, and save the token as `GITHUB_TOKEN`. Never paste it into a cell, the
   repo or chat.
6. In notebook settings, turn Internet on and choose the T4 GPU. Use one GPU per job.

## First cell of every session

Kaggle wipes its files when a session ends, so each session clones the repo again. Use the first-cell code in
`docs/KAGGLE.md` and set `EXPECTED_COMMIT` to the commit you want. Then run `bash scripts/setup_gpu_host.sh`. Do not
edit code inside the notebook. Change it in the repo and re-clone.

## Check the setup

Run the tests in a CPU session first, so problems with install or token access show up before any GPU time is used.

## Move the index

1. Regenerate the cleaned data for each of the 7 development captures with
   `scripts/clean_otrf_data.py --capture-id <ID>`. The script takes one ID per run, so loop over the 7.
2. Build the index with `scripts/index_cleaned_otrf.py`, passing `--capture-id` for each of the 7. The script sets the
   embedder to CPU, so switch it to GPU first (covered by the D19 and D20 amendments of 2026-11-06).
3. Note the build time and the part count.
4. Save the index folder as a private Kaggle Dataset, so it is not rebuilt each session.

Fallback if the GPU build is too slow or costs too many GPU hours: upload the local index as a private Kaggle Dataset.
The manifest and the report must then mark it as built off-platform (D19, D20).

## Keep results across sessions

Set `paths.storage_root` to `/kaggle/working`. Copy runs and caches out, or save them as a Dataset, before a session
ends. Files there survive only if the notebook version is saved.
