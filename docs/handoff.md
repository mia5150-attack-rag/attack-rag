# Handoff

Updated at the end of each working session, newest entry first. Two levels:

- **Team:** where the three of us are against `docs/WORKPLAN.md`, team-level next steps with owners, status per member.
- **Individual working logs:** where each person's own sessions stopped and what is open for them. Add your own
  section if useful. Michel's log includes work done with an AI assistant, as recorded in `docs/AI_USE.md`.

Decisions go in `docs/DECISIONS.md`. Dates and scope live in `docs/WORKPLAN.md`.

Team: Michel Hebert, Michael James Russell Fowler, Xin Deng.

---

## Team

### Where we are (2026-09-27 evening, end of Week 3)

| Workplan item | Due | Status |
| --- | --- | --- |
| Team registration on Brightspace | Fri 18 Sep | Done. All three members registered. |
| Shortlist, office hours | Fri 25 Sep | Not recorded (update) |
| Two-day trial | Weeks 3 to 4 | Steps 1 to 4 done (capture, events, labels, 23 queries); baseline and Kaggle timing next. Findings: `notebooks/trial/NOTES.md` |
| Proposal (15%) | **Fri 2 Oct** | Draft exists outside the repo. Missing: trial number, compute arithmetic, Xin on author list, no-retrieval arm in Section 5, query method in Section 7, verified source for the 82%/19% figures (D10). |
| Workstream owners (WORKPLAN A to D) | Before build starts | Not assigned. WORKPLAN still written for two people. |

Repository: scaffold complete at `d2da637`, nothing in `src/` implemented, tests 32 passed and 5 expected-fail.
Kaggle: only GPU accelerator offered is T4 x2 (see D19). Clone, install and tests passed on a CPU session. No GPU session yet.

### Next steps

| # | Item | Owner |
| --- | --- | --- |
| 1 | ~~Check Brightspace registration~~ Done 2026-09-27: all three registered | Michel |
| 2 | Accept the GitHub org invite (Owner), set up own Kaggle account and token, send OS and tool info | Michael |
| 3 | Set up own Kaggle account and read-only token, clone and run the tests locally, send OS and tool info | Xin |
| 4 | Finish the trial: keyword baseline number (step 5), Qwen 4-bit timing and peak memory on one T4 (step 6) | Michel (others join as onboarded) |
| 5 | Agree workstreams for three people. D6 constraint: whoever builds evaluation queries does not tune prompts. | All |
| 6 | Review and confirm the adopted decisions (D12, D19, D20, D21); read the open ones raised in the trial (D22 to D25) | Michael, Xin |
| 7 | Proposal: trial number (Section 6), compute arithmetic (Section 8), claim sentence, contamination limitation (Section 7), author list of three, NeurIPS LaTeX PDF of 2 to 3 pages | All |
| 8 | After the trial: trial notebook by branch and PR, write `requirements-gpu.lock.txt` with `scripts/pin_env.py` | Michel |

### Member status

- **Michel:** Registration confirmed. Trial steps 1 to 4 done. Next: keyword baseline, Kaggle timing, proposal edits.
- **Michael:** Invited to the org as Owner, not yet accepted. No pre-flight info yet. No workstream.
- **Xin:** Joined 2026-09-27. Owner in the GitHub org. Kaggle setup and workstream not started.

---

## Michel's working log

### Where we stopped (2026-09-27, evening)

- Trial steps 1 to 4 done on branch `trial/two-day-trial`: capture downloaded and verified, six attack events traced,
  label schema confirmed, 23 reviewed queries. Recorded in `notebooks/trial/NOTES.md` and `notebooks/trial/queries.*`.
- Query method written (primer Section 6; the Word copy on OneDrive is the working version). Queries generated with
  ChatGPT from `prompts/query_generation/v0001.md`, then reviewed one by one.
- Open decisions D22 to D25 recorded. Proposal changes listed in the team table above.
- Editor: VS Code, with `C:\dev\attack-rag` in its own window and this repo's `.venv` as the interpreter.

### Open for Michel

| # | Item |
| --- | --- |
| 1 | Push `trial/two-day-trial` and open a PR for team review |
| 2 | Trial step 5: keyword baseline, print one number |
| 3 | Trial step 6: Kaggle T4 session, Qwen 4-bit timing and peak memory; then pin GPU packages |
| 4 | Proposal edits (team table, row "Proposal") |
| 5 | Decide which primer is the master: `docs/PRIMER.md` (committed, older) or the Word copy on OneDrive (current) |
| 6 | Install the Claude GitHub App on the org, limited to `attack-rag` |
| 7 | Update WORKPLAN, README and working agreements from two people to three |
| 8 | Fix `docs/KAGGLE.md`: accelerator wording (T4 x2 only), OWNER/REPO placeholders |
| 9 | Parked: `.gitattributes`, pin pytest helper packages, GitHub Actions, PR template with an AI-use line |
