# Workplan

Status of this document: proposed for discussion between the two team members. Owners are blank until agreed.
Timeline dates come from the proposal appendix. Nothing here overrides the assignment instructions on Brightspace.

## Workstreams

| Stream | Scope | Modules | Owner |
| --- | --- | --- | --- |
| A. Data and labels | Dataset audit, log parsing, chunking policy, label loading | `ingest/`, `eval/labels.py` | TBD |
| B. Retrieval and generation | Embeddings, vector store, LLM clients, prompt, technique resolution, RAG orchestration | `retrieval/`, `llm/`, `pipeline/` | TBD |
| C. Baseline and evaluation | Evaluation query set, metrics, baseline, evaluation runner, comparison to published figures | `baseline/`, `eval/` | TBD |
| D. Conditional tuning | Same-base-model frozen vs PEFT arms. Starts only if the instructor clears it and the Week 9 decision goes that way | `llm/local_client.py`, new tuning module | TBD |
| Shared | Team registration, proposal revision, report, presentation (all members present) | docs | Both |

Suggested default split: one person takes A and C, the other takes B. This keeps the person who builds the
evaluation query set separate from the person who iterates on prompts, which reduces the risk of tuning to the test.
Adjust to each person's strengths.

## Interfaces to agree first (about one hour)

Read `schemas.py` together and settle: the shape of `LogChunk`, `EvalQuery`, and `TriageResult`; the
`LLMClient` signature; the technique ID format (`T1078.004`). After that, A and B can work in parallel against stubs.

## Sequence

| Week | Date | Work | Gate |
| --- | --- | --- | --- |
| 2 | Sep 22 | Register team on Brightspace. Dataset audit (see below). Agree interfaces. | Team registered |
| 3 | Sep 29 | Audit results written up. Decide evaluation unit and label granularity. Draft proposal revision naming both authors and the division of work. | Audit numbers exist before the proposal is finalized |
| 4 | Oct 6 | Proposal due. First-pass parser on one capture. | Proposal submitted |
| 5-6 | Oct 13, 20 | Core pipeline: ingest, embed, index. Draft evaluation queries and freeze the dev/test split. | Index builds reproducibly from config |
| 7 | Oct 27 | Buffer (reading week). | None |
| 8 | Nov 3 | Query interface, technique resolution. Assignment 1 due. | End-to-end run on dev queries |
| 9 | Nov 10 | Decision: RAG-only, or start tuning arm (requires instructor clearance). | Recorded in DECISIONS.md |
| 10 | Nov 17 | Finish build. Assignment 2 due. | All systems runnable through one eval command |
| 11 | Nov 24 | Evaluation: RAG, baseline, published-figure comparison, and tuning arms if pursued. | Test split run once per frozen configuration |
| 12-13 | Dec 1, 8 | Presentation (10 min plus 5 min Q&A, all members). Final report due Dec 8. | Submitted |

## First task: dataset audit (Week 2)

Answer these from the actual data, in a notebook that does not feed anything into the index or prompts:

1. How many captures, by platform, and how many carry at least one ATT&CK mapping?
2. Distribution of techniques and sub-techniques. How many techniques appear in only one capture?
3. Labels per capture: how many techniques does a typical capture map to?
4. Log volume per capture (events, size) and which event types and fields dominate.
5. How much of a capture is the attack itself versus surrounding activity, and can that be told apart without labels?
6. Which captures are compound (multiple techniques) and which are atomic?

The answers decide chunking, the evaluation unit, whether the tuning arm has enough labelled examples to be
meaningful, and what the proposal can honestly promise.

## Risks to watch

| Risk | Why it matters | Mitigation |
| --- | --- | --- |
| Label leakage into index or prompt | Inflates results; invalidates the benchmark | `LogChunk.validate()`, separate label loader, leakage tests |
| Labels are per capture, not per event | Evaluation unit must be set-valued per (query, capture) | Decision D1 |
| Too few captures per technique for a tuning arm | A train/test split by capture may leave thin coverage | Audit item 2 before committing to Week 9 fork |
| Comparing a tuned local model with a prompted commercial model | Confounds model family with tuning | Decision D7 |
| API cost from repeated evaluation runs | Budget overrun | Estimate before full runs; cache responses keyed by prompt hash |
| Two authors, one proposal | Proposal currently names one author | Revise before Oct 6 |
