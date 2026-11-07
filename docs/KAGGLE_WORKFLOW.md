# Move the Attack-RAG Pipeline to Kaggle

Status: the Kaggle index path is adopted in D19 and D20 (2026-11-06, confirmed by Michel). Owners and dates below are
working targets derived backwards from the earlier date in each conflict (D35). They are not yet agreed.

**Goal:** All reported results come from Kaggle (D19). Retrieval and generation both run there, so any of us can
rerun them.

## Ground rules

- Code lives in GitHub. The notebook only runs it. Every run starts by cloning the repo at a named commit.
- Retrieval checks and prompt work use the 7 development captures only (D5). The 59 test captures stay untouched
  until the freeze.
- Michel stays out of raw log output and prompt tuning (D6).
- Every run records its commit hash, the GPU used and the run time. Each of us logs our own GPU hours in one shared
  sheet, so we can watch the 20-hour ceiling.

## Steps

1. **Get everyone onto Kaggle (all, by Mon 9 Nov).**
   - Xin and Michael each create a free Kaggle account if needed, verify their phone number in settings, and send
     Michel their Kaggle username. Phone verification is needed for internet access, which the GitHub clone requires.
   - Michel adds both as editors on the `attack-rag-trial` notebook (Share, then Save) and keeps it Private.
   - Each person opens the notebook once to confirm access.
   - Each person creates their own read-only GitHub token for the `attack-rag` repo and saves it in their own Kaggle
     Secrets. Secrets do not carry over between accounts. Nobody pastes a token into chat, the repo or the notebook.
   - In the notebook settings, switch Internet on.
   - Check: each person runs the clone and the tests in a CPU session, so setup problems show up before any GPU work.
2. **Build the development index on Kaggle (Xin, by Wed 11 Nov).**
   - Regenerate the cleaned data for the 7 development captures with `scripts/clean_otrf_data.py`.
   - Run `scripts/index_cleaned_otrf.py` with `--capture-id` for each of the 7.
   - Switch the embedder from CPU to GPU (a small code change; the script currently sets the device to CPU). Log the
     amendment on D19 and D20.
   - Record how long it takes. Save the index as a private Kaggle Dataset so it is not rebuilt each session.
3. **Check retrieval (Xin, verdict Wed 11 Nov).** Run `docs/RAG_VALIDATION_CHECKLIST.md` on the Kaggle index. Recheck
   the LSASS misses on P1 and I3 (`notebooks/rag_pipeline/NOTES.md`).
4. **Write and run generation on the development captures (by Fri 13 Nov).**
   - Xin: `pipeline/prompt.py`, `pipeline/attribute.py`, `pipeline/rag.py`.
   - Michael: `llm/local_client.py`, `llm/cache.py`, `pipeline/unguided.py`, and the label-shuffle control
     (`eval/controls.py`).
   - Michel: the shared evaluation runner (`eval/run.py`, `scripts/run_eval.py`).
   - Run the no-retrieval and RAG conditions. This gives the first Qwen RAG number by Sat 14 Nov.
5. **Freeze (Sun 15 Nov).** Fix the commit and settings, and make the D13 fine-tuning go or no-go call.
6. **Run the test set (16 to 19 Nov).** Build the test index on Kaggle with the resumable script, saving progress
   between sessions. Run from a clean tree at the frozen commit. Save the run manifest with the results.
7. **Score (Fri 20 Nov).** Scoring and the label-shuffle control run on CPU.

## Fallback

If the GPU rebuild takes too long or counts too heavily against the GPU-hour ceiling, Xin zips his local index and
uploads it as a private Kaggle Dataset. This needs a D20 amendment so the manifest records an off-platform build, and
the report must say so.

## Open questions

- Was Xin's local index built on CPU or GPU? (The script sets the device to CPU; the 27,800 s build time suggests CPU.
  Unverified.)
- Do index builds count toward the 20 GPU-hours? Ask Imran.
- How long does the GPU embedding take? Step 2 will tell us, and the test index plan depends on it.
- The syllabus and `docs/WORKPLAN.md` disagree on several dates (see the 2026-11-04 planning rehearsal in
  `docs/handoff.md`). Confirm them before locking this schedule.
