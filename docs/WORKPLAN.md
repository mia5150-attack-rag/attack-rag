# Workplan

Status: proposed for discussion between the two team members. Owners stay blank until agreed.

Date sources: the Project Brief and the online Project Handbook, which agree with each other. The syllabus
calendar lists different dates for some items (for example a proposal date of 6 Oct and presentations on 1 and 8 Dec).
The Brief and Handbook are the assignment instructions, so they take precedence. Confirm with the instructor if in doubt.

## Scope tiers

| Tier | Contents |
| --- | --- |
| Must | Keyword baseline, same-model no-retrieval, same-model RAG, set-valued evaluation against Mordor labels |
| Conditional | Frozen vs tuned attribution, same base model and quantization. Needs instructor clearance and enough labelled captures per technique. **Cut on 2026-11-21 (D13): not run** |
| Cut first | Claude reference point (API cost, extra scope). Published-figure comparison stays, with the metric-comparability caveat |

The Handbook warns against several ideas stapled together and rewards depth over breadth.

## Workstreams

| Stream | Scope | Modules | Owner |
| --- | --- | --- | --- |
| A. Data and labels | Trial, dataset audit, parsing, chunking, label loading, capture download | `ingest/`, `eval/labels.py`, `scripts/download_captures.py` | TBD |
| B. Retrieval and generation | Embeddings, Chroma, local client, cache, prompt and context, technique resolution, RAG and unguided systems | `retrieval/`, `llm/`, `pipeline/` | TBD |
| C. Baseline and evaluation | Evaluation query set, keyword baseline, metrics with intervals, controls, runner | `baseline/`, `eval/` | TBD |
| D. Conditional tuning | Same-base-model frozen vs adapter arms | `llm/local_client.py`, new tuning module | TBD |
| Shared | Registration, proposal in NeurIPS LaTeX, check-in, report, presentation, contributions appendix, AI-use paragraph | docs | Both |

Suggested split: one person takes A and C, the other takes B, so whoever builds the evaluation queries is not the one
tuning prompts against them (proposal Section 9). Both review each other's pull requests, since either of you can be asked about any part.

## Dates (Brief and Handbook)

| When | Item | Notes |
| --- | --- | --- |
| Fri 18 Sep (Week 2) | Team registration on Brightspace | Check status now. If closed, email the instructor. |
| Week 3 to 4 | Two-day trial | Checklist in `notebooks/trial/README.md` |
| Fri 25 Sep (Week 3) | Shortlist, office hours | Bring the plan and the trial findings |
| Fri 2 Oct (Week 4) | Proposal, 15% | 2 to 3 pages, NeurIPS LaTeX PDF. Feasibility is 30% of the mark. |
| Weeks 5 to 7 | Baseline working end to end | Handbook: no baseline number by Week 7 means the project is too big |
| Fri 30 Oct (Week 8) | Reading week | Good time for related work and drafting the method section |
| Fri 6 Nov (Week 9) | Progress check-in, no marks | Working number, blockers, changes, original plan or backup |
| Early to mid Nov | Fine-tuning decision | Needs per-technique coverage from the audit and instructor clearance. Decided 2026-11-21: tuned arm cut (D13) |
| Weeks 9 to 11 | Main experiments, then stop | Anything still running in Week 12 will not make the report |
| Tue 8 Dec | Presentation, 20% | 10 minutes plus 5 for questions. Everyone speaks. Date posted on Brightspace, recorded 2026-11-23 (was Fri 27 Nov or Fri 4 Dec; D35). |
| Thu 10 Dec | Final report, 25% | 6 pages, code link, README, seeds, contributions appendix, AI-use paragraph. Date posted on Brightspace, recorded 2026-11-23 (was Fri 4 Dec; D35). |

Late penalty: 5% immediately, then 5% per day, zero after three days. The presentation cannot be rescheduled.

## Development run and test run: the difference

Written 2026-11-23, after a team meeting at which the run planned for 25 Nov was called a "test run" and was also
expected to be adjusted and repeated. Those two things cannot both hold. The split is D5; the terms are in
`docs/GLOSSARY.md`.

| | Development run (practice) | Test run |
| --- | --- | --- |
| Captures | 7, one per family | 59 |
| Queries | 48 (main set) | 466 (390 main set, 76 check set) |
| Answers, two model conditions | 96 | 932 |
| Purpose | Check that the pipeline works; choose settings | Produce the numbers the report claims |
| Look at the results, adjust, run again | Yes, as often as needed | No. Once, under the frozen configuration (D5) |
| Reported as | Development numbers, labelled as such | The result |
| Command | `scripts/run_eval.py --split dev` | `--split test --allow-test` (refused without the flag) |

Why the rules differ: a setting chosen because it scores well on a set of captures makes the score on that set
optimistic, since part of the gain is a fit to those captures. The 7 development captures are there to absorb
this. The 59 test captures are held back so that one measurement remains that no choice was fitted to. That holds
only if nothing is adjusted in response to test results: not the prompt, the retrieval settings, the evidence
budget, the answer-length cap, the scoring rules or the code. Once test scores have been seen, this cannot be
restored.

Sequence:

1. Development run on the 7 captures (Wed 25 Nov, Michel).
2. Xin and Michael adjust the set-up and rerun, still on the 7 captures (weekend of 28 to 29 Nov). Each change is
   a new commit or a recorded override, in new run folders.
3. Stage 2 freeze: every query-time setting is recorded (`docs/CONFIGURATION_FREEZE_REVIEW.md`).
4. Test run on the 59 captures, once. If it fails for a technical reason (a lost session, a crash), it is resumed
   or repeated with the same configuration, and the failure is recorded. A bug fix made after test scores have
   been seen is recorded with its reason and the scores before and after.

The same rule already applied to the keyword baseline (D18: one development check, then test once) and to the
test index (engineering checks only before the Stage 2 freeze, D19 amendment).

## First tasks

1. **Confirm registration** (above).
2. **Run the two-day trial** in `notebooks/trial/`. It produces the number the proposal needs and, on Kaggle, tests whether the model fits in memory, how long a generation takes, and whether installs work (`docs/KAGGLE.md`). Pin the working package versions afterward.
3. **Dataset audit**, in a notebook that feeds nothing into the index or prompts:
   1. How many captures, by platform, and how many have at least one ATT&CK mapping?
   2. Distribution of techniques and sub-techniques. How many appear in only one capture?
   3. Labels per capture. How many techniques does a typical capture map to?
   4. Log volume per capture and dominant event types and fields.
   5. How much of a capture is the attack versus surrounding activity, and can that be told apart without labels?
   6. Which captures are compound and which atomic?
   7. Licence and download size.
4. **Draft the compute arithmetic** from trial timings: queries x systems x seconds per query, multiplied by three, against about 20 GPU-hours.

## Risks

| Risk | Why it matters | Mitigation |
| --- | --- | --- |
| Label leakage into index or prompt | Inflates results, invalidates the benchmark | `validate_chunks`, `format_context`, separate label loader, tests |
| Contamination of the base model | Qwen may have seen public Mordor or ATT&CK material. Cannot be ruled out. | State as a limitation, strip identifiers from prompts, label-shuffle control, read the no-retrieval arm as the model's own contribution |
| Labels are per capture, not per event | Evaluation is set-valued per (query, capture) | Decision D1 |
| Too few captures per technique for tuning | A capture-level split may leave thin coverage | Audit item 2 before the fine-tuning decision. No longer applies: tuned arm cut 2026-11-21 (D13) |
| GPU-hour overrun | Ceiling is about 20 GPU-hours in total | Timings from the trial, times three, response cache, subsample while building |
| Lost sessions | Kaggle sessions end and the filesystem is wiped | Resumable eval runs, `paths.storage_root`, copy outputs out before the session ends |
| Environment drift between two people | Different package versions or GPU models change numbers | Kaggle as the only source of reported results, lock file after the trial, manifest records packages, commit, GPU and `git_dirty` |
| Kaggle quota | Handbook cites a weekly quota of around 30 hours per account (verify) | Timings from the trial, response cache, subsample while building, split runs across both accounts on the same accelerator type |
| Kaggle setup friction | Verification, internet access and token handling (verify) | Do the one-time setup this week, before the trial |
| Scope creep | Handbook names it as a common failure | Scope tiers above, fix scope at the proposal |
| Uneven contribution | Individual marks can be adjusted, and either of you may be asked about any part | Cross-review, contributions log, commits under each person's own identity |
| A pipeline that was wrong all along | Results look good and are not | Label-shuffle control, hand-read 10 outputs, run on a subsample first |
