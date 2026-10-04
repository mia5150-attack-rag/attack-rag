# Project primer: what we are doing, why, and how

A plain-language explanation of the project for the team. The proposal is the formal version; this file is
for understanding it well enough to explain any part of it, which the Brief requires of every member.

Status: working draft, 2026-09-27. Where something is still undecided, it says so and points to `docs/DECISIONS.md`.

---

## 1. The short version

Security teams collect huge volumes of computer logs. When an attacker does something on a machine, traces of it
land in those logs, mixed in with thousands of ordinary events. An analyst's job is to find those traces and name
the attacker's behaviour using a shared catalogue called MITRE ATT&CK (for example, "T1003.001: dumping credentials
from the LSASS process").

Large language models (LLMs) can read logs and suggest ATT&CK labels. The question is whether they do this better
when we first **find the relevant log events and show them to the model** (retrieval-augmented generation, RAG)
than when we just give the model a random handful of events and ask.

We will test that on public logs from simulated attacks whose correct ATT&CK labels are already known, so we can
score every answer.

**Working version of the claim sentence** (the Brief's four blanks; the team still has to agree the final wording):

> We claim that **retrieving relevant log events improves ATT&CK technique attribution by a local LLM**, and we will
> show it by measuring **precision, recall and F1 of the predicted technique IDs** against **a keyword baseline and the
> same model without retrieval** on **Mordor/OTRF Security-Datasets captures with known ATT&CK labels**.

## 2. Terms you need

| Term | Plain meaning in this project |
| --- | --- |
| Event | One log record: "process X started", "process X opened process Y", "file Z was written". One line in our files. |
| Capture | One recording of a simulated attack: all the events logged on the lab machines while it ran, in one file. |
| ATT&CK technique | A named attacker behaviour with an ID, such as T1003 (credential dumping). Sub-techniques add a suffix, such as T1003.001 (from LSASS memory). |
| Label | The technique IDs the dataset authors say each capture contains. Our "correct answers". |
| Query | A question a analyst might ask about a capture, written without naming the technique. |
| Chunk | A piece of a capture (one event, or a small group of events) that can be searched and shown to the model. |
| Embedding | A list of numbers representing a chunk's meaning, so similar chunks can be found by comparing numbers. |
| Vector store (Chroma) | A database of chunk embeddings that returns the chunks closest to a query. |
| Retrieval | Using the vector store to pick the top-k chunks most relevant to a query. |
| RAG | Retrieval-augmented generation: retrieve chunks, put them in the prompt, then ask the model. |
| Baseline | The simplest reasonable method, used as a floor. Ours is keyword matching, no LLM. |
| Precision / recall / F1 | Precision: of the techniques we predicted, how many were right. Recall: of the true techniques, how many we found. F1 combines both. |
| Leakage | The answer reaching the system through a side door (a filename or metadata field that names the technique). Makes results look better than they are. |
| Contamination | The model having seen this public dataset, or ATT&CK write-ups about it, during its training. Cannot be ruled out; we state it as a limitation. |
| LoRA | A cheap way to fine-tune a model by training a small add-on. Only used in the conditional branch. |
| Use case | The situation an analyst is in when asking: advisory, proactive review, or incident (Section 6). |
| Anchor | The known starting point of an incident query: a host, user, time or process, never a behaviour. |
| Decoy | A technique named in an advisory query that is not in the capture. Tests whether a system confirms everything. |

## 3. What we compare, and why that makes it a fair test

We run the same questions over the same captures through three systems and score all three the same way.

| System | What the model is shown | Why it is there |
| --- | --- | --- |
| Keyword baseline | No model. Matches words in the logs to ATT&CK technique descriptions. | A floor. If the LLM cannot beat simple matching, the LLM adds nothing. Exact design still open (D18). |
| No-retrieval (unguided) | The query plus a **random sample** of the capture's events, same amount of text as RAG gets. | Isolates the effect of retrieval. Same model, same prompt, same budget; only "random events" versus "selected events" differs (D12). |
| RAG | The query plus the **top-k retrieved** chunks. | The thing we are testing. |

Everything else is held fixed: the same model (Qwen2.5-7B-Instruct, run locally, 4-bit), the same prompt, the same
settings. If RAG scores higher than no-retrieval, the only thing that changed is which events the model saw, so the
difference can be credited to retrieval. That control is what the "benchmark and empirical study" category is
marked on.

A fourth system, the same model fine-tuned with LoRA, is **conditional**: only if the instructor clears it and the
data has enough examples per technique (scope tiers in `docs/WORKPLAN.md`).

## 4. A worked example: the capture we downloaded today

Capture `SDWIN-201018195009`, "Lsass Memory Dump via Comsvcs.dll". Label: **T1003.001**.

What happened in the lab: an attacker with admin rights used PowerShell to run a built-in Windows DLL (`comsvcs.dll`)
through `rundll32.exe`, telling it to write a copy of the LSASS process's memory to a file. LSASS holds login
credentials, so that file can be mined for passwords and hashes.

What the logs look like: **184 events**, of which only **6 mention `comsvcs`**. Across those 6 you can see the
process being launched (Security 4688, Sysmon 1), the DLL loading (Sysmon 7), the process opening LSASS (Sysmon 10)
and the dump file being written (Sysmon 11). The other 178 events are ordinary background activity.

What each system faces on a query such as "Did anything on this host try to read credential material from memory?":

- **Keyword baseline:** searches the logs for words tied to technique descriptions. May find "lsass" and do well
  here; will struggle when the evidence is spread across fields or phrased differently.
- **No-retrieval:** gets a random sample of events. With 6 relevant events out of 184, a random sample will often
  miss all of them, and the model must guess.
- **RAG:** retrieves the chunks most similar to the query. If retrieval works, the LSASS access and dump events
  are in the prompt, and the model can name T1003.001 from evidence.

Scoring: suppose RAG answers {T1003.001, T1059.001} (the second is PowerShell execution). Against the label
{T1003.001}: precision 1/2, recall 1/1. Note that PowerShell really was used, but the dataset does not label it.
Labels can be incomplete, and our metric will count such answers as wrong. That is a known limitation to report.

This one example shows the core idea: **the attack is a small needle in a haystack of normal events**, and the
project measures whether finding the needle first makes the model's label more accurate.

## 5. How we will do it, step by step

### The pipeline (what the code does for one query)

1. **Ingest.** Read a capture's events from its JSON file.
2. **Chunk.** Split events into searchable pieces. Policy still open: one event, a time window, or a process tree (D9).
3. **Guard.** Check that no chunk contains label-derived text: technique IDs, titles, descriptions, tags, file
   paths (D4). The trial found more metadata fields that give the answer away and will be added.
4. **Embed and index.** Turn each chunk into an embedding and store it in Chroma.
5. **Retrieve.** For a query, fetch the top-k most similar chunks from that capture.
6. **Prompt.** Put the query and the chunks into a fixed prompt. Capture IDs and metadata never appear.
7. **Generate.** Qwen writes a short triage summary with the technique IDs it believes are present.
8. **Resolve.** Extract the IDs and check they are real ATT&CK IDs (D8).
9. **Score.** Compare the predicted set with the capture's label set: precision, recall, F1. Advisory queries are
   scored against their candidate set (Section 6).
10. **Record.** Every run writes a manifest: code commit, settings, seed, model, GPU, timing. Failed runs are kept.

The no-retrieval arm replaces step 5 with a seeded random sample of the same size. The baseline replaces steps 4 to 7
with keyword matching.

### The controls that make the numbers trustworthy

- **Queries never name the technique the system has to find** (D14), or the question would give away the answer.
  Advisory queries name candidate techniques on purpose and are scored as verification instead (Section 6).
- **Test split frozen first** (D5): the captures used for the final numbers are set aside before anyone tunes prompts,
  and whoever writes the evaluation queries does not tune prompts (D6).
- **Label-shuffle control** (D15): score each system against deliberately wrong labels. A good score there means
  something is broken.
- **Hand-read 10 outputs**: check that correct answers are correct for the right reasons.
- **Intervals** (D16): report bootstrap confidence intervals, so a small difference is not mistaken for a real one.

### The project timeline (from `docs/WORKPLAN.md`)

| When | What |
| --- | --- |
| Now to 2 Oct | Two-day trial, then the proposal with the trial number and compute arithmetic |
| Weeks 5 to 7 | Baseline working end to end, with a number |
| Weeks 8 to 9 | Dataset audit done, RAG and no-retrieval running, check-in on 6 Nov |
| Early to mid Nov | Fine-tuning decision |
| Weeks 9 to 11 | Main experiments, then stop |
| 27 Nov or 4 Dec | Presentation. Report due 4 Dec. |

### The two-day trial (what we are in the middle of)

The Brief asks for this before the proposal: download the data, open it, run the simplest baseline, print one
number. Its purpose is to find problems while they are cheap. Our checklist is in `notebooks/trial/README.md`:

1. Download one capture and record size, format, licence. **Done.**
2. Open it and read events by hand. **In progress.**
3. Confirm how labels are stored. **Done** at the schema level: one YAML per capture, `attack_mappings` lists technique,
   sub-technique and tactics.
4. Write queries for that capture. **Done:** 23 reviewed queries (Section 6).
5. Run a keyword baseline and print one number.
6. On Kaggle: load Qwen in 4-bit, time one answer, note peak GPU memory.
7. Put the number, or what went wrong, in the proposal.

## 6. How we write the queries

The queries are the questions every system answers, so they decide what the project measures. A query that hints at
the answer makes the test too easy; one no analyst would ask makes it unrealistic. The full method, with its sources
and how the trial applied it, is in `docs/QUERY_METHOD.md`. It is Michel's proposal, pending team agreement.

**Use cases.** We write queries for three situations an analyst faces. An **advisory** names a threat actor's
techniques. A **proactive review** looks at a host with no specific suspicion. An **incident** starts from something
already flagged, such as an account, a process or an alert time.

**Tasks.** Each use case tests something different, so each is scored and reported separately. Advisory queries are
**verification**: the query lists candidate techniques, the real ones plus decoys that did not happen, and the system
says which are present. Proactive queries are **open attribution**: they give only scope (host, time, log sources),
which makes them the purest and hardest test of retrieval. Incident queries are **chain attribution**: they give one
anchor, an identifier such as a user or process ID and never a behaviour, and the system reconstructs what happened
around it.

**Template.** Every query fills the same four slots, adapted from the ABLE structure used in threat hunting (Actor,
Behaviour, Location, Evidence); the use case decides which slots are filled. Each query also takes one of three
question types: identification, timeline or remediation. Every question must be answerable by naming ATT&CK
techniques, since that is what we score.

**An LLM with constraints.** An LLM drafts the queries from the templates, so we can write enough of them. It sees
only the template: never the labels, the metadata or the raw logs, because questions written from the logs tend to
borrow their words. It comes from a different model family than Qwen, its prompt is versioned in
`prompts/query_generation/`, and the query set is frozen before anyone tunes the systems. Decoys are drawn by code,
after a person has read the capture and excluded techniques that happened but are not labelled.

**Filters and human review.** Code rejects queries that contain technique names, words from the capture metadata, or
phrasing shared with the ATT&CK description of the answer. A person then reviews every query: does it hint at the
answer, assume something happened, fit its use case, allow scoring by technique, and read like an analyst's question?
Each is accepted, edited or rejected with a logged reason, and near-duplicates are dropped. In the trial, ChatGPT
drafted 30 queries and the review kept 23 (`notebooks/trial/queries.md`).

## 7. Why this dataset

### What we needed

1. **Labels by ATT&CK technique.** The whole project scores technique IDs, so a dataset that only says "malicious" or
   "benign" cannot be scored.
2. **Real host logs**, the kind a security operations centre actually reads (Windows event logs, Sysmon).
3. **Public and reproducible**, so the final report's main table can be rebuilt by anyone.
4. **Small enough** for the course limits: the Brief puts retrieval corpora at up to about 10 GB and total compute at
   about 20 GPU-hours.

### What we chose: OTRF Security-Datasets (formerly "Mordor")

It meets all four. Each capture is a recording of one simulated attack in a lab, published with a metadata file that
lists its ATT&CK techniques. The simulation scripts are published too, so the conditions are documented. It is free
to download and the captures are small (the one we downloaded is 18 KB zipped, 287 KB unzipped).

### What we rejected (proposal Section 5)

| Dataset | Why not |
| --- | --- |
| CICIDS, NSL-KDD, UNSW-NB15 | Network-traffic datasets labelled only malicious or benign, not by technique. Cannot be scored for attribution. |
| Splunk BOTS | Realistic and technique-rich, but about 16 GB, above the course's roughly 10 GB retrieval guidance. |

### Why this particular capture for the trial

Chosen for the trial only, not for the final results:

- **Small** (184 events), so it can be read by hand.
- **One technique** (T1003.001), so the "correct answer" is unambiguous.
- **Host logs only**, which is what the pipeline reads first.

Trade-off: credential dumping via comsvcs.dll is widely written about, so contamination risk is high. Acceptable for
a feasibility check; it is not evidence about the main claim.

### The dataset's known weaknesses

| Weakness | Consequence | What we do |
| --- | --- | --- |
| Labels are per capture, not per event | We cannot score "which event is the attack", only "which techniques are in this capture" | Set-valued scoring per (query, capture) (D1) |
| Labels may be incomplete (see the PowerShell example) | Some correct answers score as wrong | State as a limitation; check during hand review |
| Metadata and file paths name the technique | Leakage if they reach the index or prompt | Leakage guard (D4), to be extended with fields found in the trial |
| Public since 2019 to 2020 | The model may have seen it (contamination) | Strip identifiers, label-shuffle control, state as a limitation (D15) |
| Many atomic captures have a single technique | Set-valued F1 may behave like single-label accuracy | Audit how many captures have several techniques; backup plan in proposal Section 10 |
| Licence is stated inconsistently (MIT in the licence file, GPL-3.0 in a README section) | Must be reported accurately | Record both in the proposal; our use (research, no redistribution) is expected to be fine under either |
| Last updated 2023-09-20 | Stable, which helps reproducibility | Pin downloads to a specific commit |

## 8. What is still undecided

The main open decisions, all in `docs/DECISIONS.md`:

- **D2**: score at technique level (T1003), sub-technique level (T1003.001), or report both.
- **D3**: how to average scores across queries and captures.
- **D8**: whether the model emits IDs directly or a separate step maps its answer to IDs.
- **D9**: how to chunk events.
- **D10**: whether the published 82% and 19% figures are comparable to our metric at all.
- **D11b**: whether to pilot on a smaller Qwen, decided after trial timings.
- **D18**: exact design of the keyword baseline.
- The query method in Section 6, especially verification scoring for advisory queries, needs team agreement.
- Workstream owners for three people.
