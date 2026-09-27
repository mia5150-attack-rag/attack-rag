# Handoff

Updated at the end of each working session, newest entry first. Two levels:

- **Team:** where the three of us are against `docs/WORKPLAN.md`, team-level next steps with owners, status per member.
- **Individual working logs:** where each person's own sessions stopped and what is open for them. Add your own
  section if useful. Michel's log includes work done with an AI assistant, as recorded in `docs/AI_USE.md`.

Decisions go in `docs/DECISIONS.md`. Dates and scope live in `docs/WORKPLAN.md`.

Team: Michel Hebert, Michael James Russell Fowler, Xin Deng.

---

## Team

### Where we are (2026-09-27, end of Week 3)

| Workplan item | Due | Status |
| --- | --- | --- |
| Team registration on Brightspace | Fri 18 Sep | Not confirmed. Past due. Must include all three members. |
| Shortlist, office hours | Fri 25 Sep | Not recorded (update) |
| Two-day trial | Weeks 3 to 4 | Not started. Critical path for the proposal. Checklist: `notebooks/trial/README.md` |
| Proposal (15%) | **Fri 2 Oct** | Draft exists outside the repo. Missing trial number, compute arithmetic, final author list. |
| Workstream owners (WORKPLAN A to D) | Before build starts | Not assigned. WORKPLAN still written for two people. |

Repository: scaffold complete at `d2da637`, nothing in `src/` implemented, tests 32 passed and 5 expected-fail.
Kaggle: only GPU accelerator offered is T4 x2 (see D19). Clone, install and tests passed on a CPU session. No GPU session yet.

### Next steps

| # | Item | Owner |
| --- | --- | --- |
| 1 | Check Brightspace registration and confirm all three names are on it. If closed, email the instructor. | Michel |
| 2 | Accept the GitHub org invite (Owner), set up own Kaggle account and token, send OS and tool info | Michael |
| 3 | Set up own Kaggle account and read-only token, clone and run the tests locally, send OS and tool info | Xin |
| 4 | Run the two-day trial: one capture, label schema, about 10 queries, keyword baseline number, Qwen 4-bit timing and peak memory on one T4 | Michel (others join as onboarded) |
| 5 | Agree workstreams for three people. D6 constraint: whoever builds evaluation queries does not tune prompts. | All |
| 6 | Review and confirm the adopted decisions (D12, D19, D20, D21) | Michael, Xin |
| 7 | Proposal: trial number (Section 6), compute arithmetic (Section 8), claim sentence, contamination limitation (Section 7), author list of three, NeurIPS LaTeX PDF of 2 to 3 pages | All |
| 8 | After the trial: trial notebook by branch and PR, write `requirements-gpu.lock.txt` with `scripts/pin_env.py` | Michel |

### Member status

- **Michel:** Scaffold, docs and Kaggle CPU path done. Next: registration check, then the trial.
- **Michael:** Invited to the org as Owner, not yet accepted. No pre-flight info yet. No workstream.
- **Xin:** Joined 2026-09-27. Owner in the GitHub org. Kaggle setup and workstream not started.

---

## Michel's working log

### Where we stopped (2026-09-27)

- Created this file and D21. Added the Kaggle accelerator finding to D19.
- Editor: VS Code, with `C:\dev\attack-rag` in its own window (separate from other projects) and this repo's `.venv` as the interpreter.
- Working tree read through a local link. The AI assistant's GitHub App is not yet installed on the org, so it cannot
  open the repository directly.

### Open for Michel

| # | Item |
| --- | --- |
| 1 | Install the Claude GitHub App (publisher Anthropic) on the org, limited to `attack-rag` |
| 2 | Update WORKPLAN, README and working agreements from two people to three, by PR for team review |
| 3 | Fix `docs/KAGGLE.md`: accelerator wording (T4 x2 only), OWNER/REPO placeholders to the org URL. Good first review for Michael or Xin. |
| 4 | Add `docs/AI_USE.md` rows for the Kaggle setup work and this session |
| 5 | Prepare the trial notebook, one step at a time |
| 6 | Parked: `.gitattributes`, pin pytest helper packages, GitHub Actions, PR template with an AI-use line |
