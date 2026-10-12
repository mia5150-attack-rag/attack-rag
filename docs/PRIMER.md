# Project primer

_Exported 2026-10-12 from the Word master kept by Michel (Primer - attack-rag.docx). Edit the Word document, then re-export here; this file is the read-only copy for the repository._

## Description

A plain-language explanation of the project for the team. The proposal is the formal version; this file is for understanding it well enough to explain any part of it, which the Brief requires of every member.

Status: working draft, updated 2026-10-11 (proposal approved; data selected).

Where something is still undecided, it says so and points to docs/DECISIONS.md.

## 1. The short version

Security teams collect huge volumes of computer logs. When an attacker does something on a machine, traces of it land in those logs, mixed in with thousands of ordinary events. An analyst's job is to find those traces and name the attacker's behaviour using a shared catalogue called MITRE ATT&CK (for example, "T1003.001: dumping credentials from the LSASS process").

Large language models (LLMs) can read logs and suggest ATT&CK labels. The question is whether they do this better when we first find the relevant log events and show them to the model (retrieval-augmented generation, RAG) than when we just give the model a random handful of events and ask.

We will test that on public logs from simulated attacks whose correct ATT&CK labels are already known, so we can score every answer.

### Working version of the claim sentence

> We claim that **retrieving relevant log events improves ATT&CK technique attribution by a local LLM**, and we will show it by measuring **precision, recall and F1 of the predicted technique IDs** against **a keyword baseline and the same model without retrieval** on **Mordor/OTRF Security-Datasets captures with known ATT&CK labels**.

We test it on 66 captures from the dataset, chosen by a fixed rule (Appendix: Data Selection).

## 2. Terms you need

| **Term**                                      | **Plain meaning in this project**                                                                                                                    |
|-----------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------|
| Event                                         | One log record: "process X started", "process X opened process Y", "file Z was written". One line in our files.                                      |
| Capture                                       | One recording of a simulated attack: all the events logged on the lab machines while it ran, in one file.                                            |
| [ATT&CK technique](https://attack.mitre.org/) | A named attacker behaviour with an ID, such as T1003 (credential dumping). Sub-techniques add a suffix, such as T1003.001 (from LSASS memory).       |
| Label                                         | The technique IDs the dataset authors say each capture contains. Our "correct answers".                                                              |
| Query                                         | A question an analyst might ask about a capture, written without naming the technique.                                                               |
| Chunk                                         | A piece of a capture (one event, or a small group of events) that can be searched and shown to the model.                                            |
| Embedding                                     | A list of numbers representing a chunk's meaning, so similar chunks can be found by comparing numbers.                                               |
| Vector store (Chroma)                         | A database of chunk embeddings that returns the chunks closest to a query.                                                                           |
| Retrieval                                     | Using the vector store to pick the top-k chunks most relevant to a query.                                                                            |
| RAG                                           | Retrieval-augmented generation: retrieve chunks, put them in the prompt, then ask the model.                                                         |
| Baseline                                      | The simplest reasonable method, used as a floor. Ours is keyword matching, no LLM.                                                                   |
| Precision / recall / F1                       | Precision: of the techniques we predicted, how many were right. Recall: of the true techniques, how many we found. F1 combines both.                 |
| Leakage                                       | The answer reaching the system through a side door (a filename or metadata field that names the technique). Makes results look better than they are. |
| Contamination                                 | The model having seen this public dataset, or ATT&CK write-ups about it, during its training. Cannot be ruled out; we state it as a limitation.      |
| LoRA                                          | A cheap way to fine-tune a model by training a small add-on. Only used in the conditional branch.                                                    |

## 3. What we compare, and why that makes it a fair test

We run the same questions over the same captures through three systems and score all three the same way.

| **System**              | **What the model is shown**                                                                  | **Why it is there**                                                                                                                  |
|-------------------------|----------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------|
| Keyword baseline        | No model. Matches words in the logs to ATT&CK technique descriptions.                        | A floor. If the LLM cannot beat simple matching, the LLM adds nothing. Exact design still open (D18).                                |
| No-retrieval (unguided) | The query plus a **random sample** of the capture's events, same amount of text as RAG gets. | Isolates the effect of retrieval. Same model, same prompt, same budget; only "random events" versus "selected events" differs (D12). |
| RAG                     | The query plus the **top-k retrieved** chunks.                                               | The thing we are testing.                                                                                                            |

Everything else is held fixed: the same model (e.g., Qwen2.5-7B-Instruct, run locally, 4-bit), the same prompt, the same settings. If RAG scores higher than no-retrieval, the only thing that changed is which events the model saw, so the difference can be credited to retrieval. That control is what the "benchmark and empirical study" category is marked on.

A fourth system, the same model fine-tuned with LoRA, is **conditional**: only if the instructor clears it and the data has enough examples per technique (scope tiers in docs/WORKPLAN.md).

## 4. Worked example for the trial

Capture SDWIN-201018195009, "Lsass Memory Dump via Comsvcs.dll". Label: **T1003.001**.

### What happened in the lab:

An attacker with admin rights used PowerShell to run a built-in Windows DLL (comsvcs.dll) through rundll32.exe, telling it to write a copy of the LSASS process's memory to a file. LSASS holds login credentials, so that file can be mined for passwords and hashes.

**What the logs look like:**

**184 events**, of which only **6 mention comsvcs**. Across those 6 you can see:

- the process being launched (Security 4688, Sysmon 1),

- the DLL loading (Sysmon 7),

- the process opening LSASS (Sysmon 10) and the dump file being written (Sysmon 11).

The other 178 events are ordinary background activity.

### What each system faces on a query:

Take a sample query, such as "Did anything on this host try to read credential material from memory?" The system could take three approaches:

1.  **Keyword baseline:** searches the logs for words tied to technique descriptions. May find "lsass" and do well here; will struggle when the evidence is spread across fields or phrased differently.

2.  **No-retrieval:** gets a random sample of events. With 6 relevant events out of 184, a random sample will often miss all of them, and the model must guess.

3.  **RAG:** retrieves the chunks most similar to the query. If retrieval works, the LSASS access and dump events are in the prompt, and the model can name T1003.001 from evidence.

### Scoring:

Suppose RAG answers {T1003.001, T1059.001} (the second is PowerShell execution). Against the label {T1003.001}: precision 1/2, recall 1/1. Note that PowerShell really was used, but the dataset does not label it. Labels can be incomplete, and our metric will count such answers as wrong. That is a known limitation to report.

This one example shows the core idea: **the attack is a small needle in a haystack of normal events**, and the project measures whether finding the needle first makes the model's label more accurate.

## 5. How we will do it, step by step

### Pipeline

1.  **Ingest.** Read a capture's events from the copies stored in our repository.

2.  **Clean.** Tidy the raw events before anything else touches them: remove exact duplicates, make names and timestamps consistent, drop fields added by the data collection tools, and record what was changed. The raw files are never altered (Appendix: Data Cleaning).

3.  **Chunk.** Split events into searchable pieces. We could search against one event, a time window, or a process tree (D9).

4.  **Guard.** Check that no chunk contains label-derived text: technique IDs, titles, descriptions, tags, file paths (D4). The trial found more metadata fields that give the answer away and will be added. Cleaning also removes a field that names the dataset itself, which would tell the model where the logs come from.

5.  **Embed and index.** Turn each chunk into an embedding and store it in Chroma.

6.  **Retrieve.** For a query, fetch the top-k most similar chunks from that capture.

7.  **Prompt.** Put the query and the chunks into a fixed prompt. Capture IDs and metadata never appear.

8.  **Generate.** Qwen writes a short triage summary with the technique IDs it believes are present.

9.  **Resolve.** Extract the IDs and check they are real ATT&CK IDs (D8).

10. **Score.** Compare the predicted set with the capture's label set: precision, recall, F1.

11. **Record.** Every run writes a manifest: code commit, settings, seed, model, GPU, timing. Failed runs are kept.

The no-retrieval arm replaces step 6 with a seeded random sample of the same size. The baseline replaces steps 5 to 8 with keyword matching.

### Controls

4.  **Queries never name the technique** (D14), or the question would give away the answer.

5.  **Test split frozen first** (D5): the captures used for the final numbers are set aside before anyone tunes prompts, and whoever writes the evaluation queries does not tune prompts (D6).

6.  **Label-shuffle control** (D15): score each system against deliberately wrong labels. A good score there means something is broken.

7.  **Hand-read 10 outputs**: check that correct answers are correct for the right reasons.

8.  **Intervals** (D16): report bootstrap confidence intervals, so a small difference is not mistaken for a real one.

### The project timeline (from the approved proposal, Table 2)

| **When**          | **What**                                                        | **Who**         |
|-------------------|-----------------------------------------------------------------|-----------------|
| By 2 Oct          | Dataset audit, trial, proposal (approved)                       | Michel, Michael |
| 11 Oct            | Choose a manageable subset of techniques and log sources (done) | Michel          |
| Mid Oct           | Data cleaning and the core RAG pipeline                         | Xin, Michael    |
| Mid to late Oct   | Query interface, mapping logic, keyword baseline                | All             |
| By 6 Nov          | Progress check-in and fine-tuning decision                      | All             |
| Mid to late Nov   | Full evaluation: RAG, baseline, tuned                           | All             |
| Late Nov to 4 Dec | Report and presentation                                         | All             |

### The trial

The trial is complete; see Appendix: The Trial.

## 6. How we write the queries

The queries are the questions every system answers, so they decide what the project measures. A query that hints at the answer makes the test too easy; one no analyst would ask makes it unrealistic. The full method, with its sources and how the trial applied it, is in docs/QUERY_METHOD.md.

### Use Cases

We write queries for three situations an analyst faces. An advisory names a threat actor's techniques. A proactive review looks at a host with no specific suspicion. An incident starts from something already flagged, such as an account, a process or an alert time.

| **Use case**     | **What triggers it**                                                       | **What the analyst already knows**                                      | **Threat-hunting equivalent**              |
|------------------|----------------------------------------------------------------------------|-------------------------------------------------------------------------|--------------------------------------------|
| Advisory         | A threat advisory names an actor and the techniques it uses                | The candidate techniques. Real advisories list them by ATT&CK ID.       | Hypothesis-driven or intelligence-led hunt |
| Proactive review | A routine, standing review of a host or time period                        | Almost nothing                                                          | Baseline hunt                              |
| Incident         | Something already went wrong: an alert, a suspicious host, a known account | A starting point (a host, user, time or process), but not what happened | Incident-triggered hunt                    |

The three sit on a scale of specificity. Advisory queries are the most specific, proactive queries the most general, and incident queries sit in between.

### Task

Each use case tests something different, so each is scored and reported separately. Advisory queries are **verification**: the query lists candidate techniques, the real ones plus decoys that did not happen, and the system says which are present. Proactive queries are **open attribution**: they give only scope (host, time, log sources), which makes them the purest and hardest test of retrieval. Incident queries are **chain attribution**: they give one anchor, an identifier such as a user or process ID and never a behaviour, and the system reconstructs what happened around it.

### Template

Every query fills the same four slots, adapted from the ABLE structure used in threat hunting (Actor, Behaviour, Location, Evidence); the use case decides which slots are filled. Each query also takes one of three question types: identification, timeline or remediation. Every question must be answerable by naming ATT&CK techniques, since that is what we score.

| **Slot**  | **Advisory**                                                 | **Proactive**       | **Incident**          |
|-----------|--------------------------------------------------------------|---------------------|-----------------------|
| Actor     | Yes, from the advisory framing                               | No                  | No                    |
| Behaviour | The candidate set, built by code                             | No                  | No                    |
| Location  | Host or environment                                          | Host or time period | Host, plus the anchor |
| Evidence  | Log sources available (for example Sysmon, Windows Security) | Same                | Same                  |

Each template also takes one of three question types from Cadet et al. \[3\]:

1.  **Identification:** what happened, and which host, process, account or file is involved.

2.  **Timeline:** what came first and what came next.

3.  **Remediation:** what to contain, collect or check.

Every question type must still be answerable by naming techniques, because that is what we score.

### LLM use with constraints

An LLM drafts the queries from the templates, so we can write enough of them. It sees only the template: never the labels, the metadata or the raw logs, because questions written from the logs tend to borrow their words. It comes from a different model family than Qwen, its prompt is versioned in prompts/query_generation/, and the query set is frozen before anyone tunes the systems. Decoys are drawn by code. A team member who does not write queries reads the capture first and excludes techniques that happened but are not labelled.

### Filters and human review

Code rejects queries that contain technique names, words from the capture metadata, or phrasing shared with the ATT&CK description of the answer. A person then reviews every query: does it hint at the answer, assume something happened, fit its use case, allow scoring by technique, and read like an analyst's question? Each is accepted, edited or rejected with a logged reason, and near-duplicates are dropped. In the trial, ChatGPT drafted 30 queries and the review kept 23 (notebooks/trial/queries.md).

## 7. Why this dataset

### What we needed

1.  **Labels by ATT&CK technique.** The whole project scores technique IDs, so a dataset that only says "malicious" or "benign" cannot be scored.

2.  **Real host logs**, the kind a security operations centre actually reads (Windows event logs, Sysmon).

3.  **Public and reproducible**, so the final report's main table can be rebuilt by anyone.

4.  **Small enough** for the course limits: the Brief puts retrieval corpora at up to about 10 GB and total compute at about 20 GPU-hours.

### What we chose: OTRF Security-Datasets (formerly "Mordor")

It meets all four. Each capture is a recording of one simulated attack in a lab, published with a metadata file that lists its ATT&CK techniques. The simulation scripts are published too, so the conditions are documented. It is free to download, and the 66 captures we use take 55 MB zipped, well under the course limit. Most are far larger than the trial capture: a typical one has about 4,300 events, and the largest about 60,000.

### What we rejected (proposal Section 3)

| **Dataset**                | **Why not**                                                                                                     |
|----------------------------|-----------------------------------------------------------------------------------------------------------------|
| CICIDS, NSL-KDD, UNSW-NB15 | Network-traffic datasets labelled only malicious or benign, not by technique. Cannot be scored for attribution. |
| Splunk BOTS                | Realistic and technique-rich, but about 16 GB, above the course's roughly 10 GB retrieval guidance.             |

### Why this capture for the trial

Chosen for the trial only:

9.  **Small** (184 events), so it can be read by hand.

10. **One technique** (T1003.001), so the "correct answer" is unambiguous.

11. **Host logs only**, which is what the pipeline reads first.

Trade-off: credential dumping via comsvcs.dll is widely written about, so contamination risk is high. Acceptable for a feasibility check; it is not evidence about the main claim.

### The dataset's known weaknesses

| **Weakness**                                                                            | **Consequence**                                                                          | **What we do**                                                                                                                                                                       |
|-----------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Labels are per capture, not per event                                                   | We cannot score "which event is the attack", only "which techniques are in this capture" | Set-valued scoring per (query, capture) (D1)                                                                                                                                         |
| Labels may be incomplete (see the PowerShell example)                                   | Some correct answers score as wrong                                                      | State as a limitation; check during hand review                                                                                                                                      |
| Metadata and file paths name the technique                                              | Leakage if they reach the index or prompt                                                | Leakage guard (D4), to be extended with fields found in the trial                                                                                                                    |
| Public since 2019 to 2020                                                               | The model may have seen it (contamination)                                               | Strip identifiers, label-shuffle control, state as a limitation (D15)                                                                                                                |
| Many atomic captures have a single technique                                            | Set-valued F1 may behave like single-label accuracy                                      | Confirmed: 98 of 100 Windows atomic captures have one label. The 7 LSASS attack captures carry 7 to 10 labels each and give the multi-label test. Backup plan in proposal Section 5. |
| Licence is stated inconsistently (MIT in the licence file, GPL-3.0 in a README section) | Must be reported accurately                                                              | Copies are kept in our private repository with the dataset's licence notice; we report both licences.                                                                                |
| Last updated 2023-09-20                                                                 | Stable, which helps reproducibility                                                      | Pinned to dataset commit d9d40ef; every file is checked against a recorded fingerprint (checksum).                                                                                   |
| Some labels are wrong                                                                   | A system that reads the evidence correctly would be scored as wrong                      | Three captures whose label contradicts their own title and tool were dropped (D26)                                                                                                   |
| The logs contain a field naming the dataset ("mordorDataset")                           | The model could recognise where the logs come from                                       | Removed during cleaning                                                                                                                                                              |

## 8. What is still undecided

The main open decisions, all in docs/DECISIONS.md:

12. **D2**: score at technique level (T1003), sub-technique level (T1003.001), or report both.

13. **D3**: how to average scores across queries and captures.

14. **D8**: whether the model emits IDs directly or a separate step maps its answer to IDs.

15. **D9**: how to chunk events.

16. **D10**: whether the published 82% and 19% figures are comparable to our metric at all.

17. **D11b**: whether to pilot on a smaller Qwen, decided after trial timings.

18. **D18**: exact design of the keyword baseline.

19. **D22**: whether to replace the lab's user, machine and domain names with neutral stand-ins before indexing, so the model cannot recognise the public dataset. Decide before the first full index.

20. **D24**: how to score labels that cannot show up in the logs we use (for example "developed a tool", which happens before the attack).

21. **D28**: some captures come as several files; we propose treating them as one capture.

# Appendix: The Trial

## Why we ran a trial

Before building the full system, the course asks each team to run the whole idea end to end at small scale, over about two days. The point is to learn early what works, what breaks and how long things take, so the proposal rests on evidence rather than guesses. We used one capture, ran one query at a time and did everything by hand.

| **Step** | **Task**                                                                                                                   | **Status** |
|----------|----------------------------------------------------------------------------------------------------------------------------|------------|
| 1        | Download one capture and record its size, format and licence.                                                              | Done       |
| 2        | Open it and read events by hand.                                                                                           | Done       |
| 3        | Confirm how labels are stored: one YAML file per capture, whose attack mappings list technique, sub-technique and tactics. | Done       |
| 4        | Write about 10 queries for that capture, without technique names.                                                          | Done       |
| 5        | Run the keyword baseline and report one score.                                                                             | Done       |
| 6        | On Kaggle: load Qwen in 4-bit, time one answer, note peak GPU memory.                                                      | Done       |
| 7        | Put the number, or what went wrong, in the proposal.                                                                       | Done       |

## Pick one capture

We used capture SDWIN-201018195009 from OTRF Security-Datasets (Section 7). In it, an attacker steals login credentials by dumping the memory of LSASS, the Windows process that holds them. The capture has 184 events, logged over about 30 seconds on one lab machine. Its label is T1003.001 (LSASS Memory), the answer we score against.

## The attack, event by event

| **Order** | **Row** | **Time** | **Source / EventID** | **Where "comsvcs" appears** | **What it shows**                                                                                                                                                                                    |
|-----------|---------|----------|----------------------|-----------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1         | 17      | 05.910   | Security 4688        | CommandLine                 | Windows records a new process: rundll32.exe, started by powershell.exe under user wardog. The command line asks comsvcs.dll to run MiniDump on process 756 and save the result to lsass-comsvcs.dmp. |
| 2         | 107     | 05.917   | Sysmon 1             | CommandLine                 | Sysmon's record of the same launch, with the same command line and parent. It gives the new process's ID, 4824, which links the next four events to it.                                              |
| 3         | 83      | 05.998   | Sysmon 7             | ImageLoaded                 | Process 4824 (rundll32.exe) loads comsvcs.dll into memory.                                                                                                                                           |
| 4         | 76      | 06.001   | Sysmon 10            | CallTrace                   | Process 4824 opens lsass.exe (process 756) with access 0x1410, which allows reading its memory. The call trace passes through comsvcs.dll, so the DLL is the code doing it.                          |
| 5         | 75      | 06.001   | Sysmon 11            | TargetFilename              | Process 4824 creates the file C:\Users\wardog\AppData\Local\Temp\lsass-comsvcs.dmp, which is the dump file.                                                                                          |
| 6         | 74      | 06.025   | Sysmon 10            | CallTrace                   | Process 4824 opens lsass.exe again, with access 0x1fffff (full access). The call trace runs through dbgcore.dll, Windows' dump-writing library.                                                      |

PowerShell starts rundll32.exe. Rundll32 loads comsvcs.dll, opens LSASS and writes a copy of its memory to a file on disk. The whole sequence takes about 0.1 seconds. Process ID 4824 links every step after the launch, and process ID 756 identifies LSASS in both the command line and the access events.

Each event type records its evidence in a different field: command line, loaded DLL, call trace or file name.

## Read the events by hand

We read the capture by hand and found the six events above: about 3% of its 184. They sit apart in the file, out of time order, and a later check found a few more related events that the first search missed. This is the problem the project addresses: the evidence is there, but it is spread thin and hard to find.

## Check how the labels are stored

Each capture's label is in its metadata file, one YAML file per capture. The same file holds the attack's title and description, which give the answer away, so no system may ever see it. The trial confirmed this is a real risk, not only a theoretical one; it is what the leakage guard (D4) is for.

## Write the queries

We wrote queries of the kind an analyst asks, such as "What happened on this machine?" or "Which of these three suspected techniques actually occurred?", covering the three use cases (Section 6):

- **Advisory:** a threat advisory names suspected techniques.

- **Proactive review:** a routine review with no prior suspicion.

- **Incident:** the query starts from one anchor, such as a user name or process ID.

ChatGPT drafted 30 queries without seeing the capture. Michel reviewed each one, rejected any that hinted at the answer and kept 23 (notebooks/trial/queries.md).

## Run the keyword baseline

Before running the LLM, we ran the keyword baseline. It compares the words in the capture with each technique's ATT&CK description and returns the closest matches. It placed T1003.001 in its top three for every query. That gives an F1 of 0.50, the highest possible when it names three techniques and only one is correct.

Treat that number with caution. With one capture and one correct answer, the score depends mostly on how many techniques the baseline may name, and different reasonable settings give anything from 0 to 1. What the trial does show is that scoring works end to end, and that the baseline is a serious competitor: the ATT&CK description of this technique happens to mention comsvcs.dll, the very file the attacker used.

## Run the LLM on Kaggle

We ran the project's model, Qwen2.5-7B, on a free Kaggle GPU, quantized to 4-bit so it fits in memory.

| **Measure**                                          | **Result**                    |
|------------------------------------------------------|-------------------------------|
| Time per answer                                      | about 8.5 seconds             |
| Memory used                                          | about 6.5 of the card's 15 GB |
| Setup time per session, once the model is downloaded | under a minute                |

These figures let us estimate how many runs fit in Kaggle's weekly GPU allowance.

The model's one answer was wrong: it noticed a suspicious process accessing LSASS, then named the wrong techniques.

Events are also expensive in prompt space: only 5 of the 184 fit in a normal-sized prompt. A model given a random sample will usually never see the attack. Retrieving the relevant events first, which is what the project builds, should help.

## What the trial changed

- The plan works end to end: data, queries, keyword baseline, LLM and scoring.

- The keyword baseline is stronger than expected, which makes it a meaningful floor for RAG.

- Choosing which events to show the model matters more than we had assumed, which supports the case for retrieval.

- Several design questions came out of the trial and are recorded in docs/DECISIONS.md, to be settled before the full study.

# Appendix: Data Selection

## 1. The short version

We use 66 captures, not the whole dataset. All are Windows host logs rather than network traffic, picked by a fixed rule that anyone can check from the dataset's metadata files without opening the logs.

- **59 single-technique captures** from six technique families, each with enough captures to measure.

- **7 multi-step attack captures**, each a full attack from initial access to credential theft.

Together they support all three use cases: advisory, proactive review and incident.

## 2. What the dataset contains

| **Part of the dataset**           | **Captures** | **What a capture looks like**                                                                                                      |
|-----------------------------------|--------------|------------------------------------------------------------------------------------------------------------------------------------|
| Single-technique, Windows         | 100          | One technique run on its own in a lab. Usually a few thousand events.                                                              |
| Single-technique, Linux and cloud | 4            | Same idea, other platforms.                                                                                                        |
| Multi-step attacks                | 9            | A whole attack with several steps. 40,000 to 60,000 events. 7 of the 9 are variations of one attack (credential theft from LSASS). |

Almost every Windows single-technique capture has exactly one label (98 of 100). Most techniques appear in only one or two captures, too few to measure, and a handful of techniques have many captures.

## 3. Selection rules

1.  Take the Windows single-technique captures.

2.  Group them by technique family. ATT&CK techniques have sub-techniques: "credential dumping" (T1003) has "from LSASS memory" (T1003.001), "from the SAM registry" (T1003.002), and so on. We group by family.

3.  Keep every family with at least 6 captures. Six families qualify.

4.  Add the 7 multi-step LSASS attacks, the only data where an attack unfolds over several connected steps, which the incident use case needs.

5.  Drop captures whose label plainly contradicts their own title and tool (D26).

Step 3 is applied before step 5, so dropping a capture never changes which families are in.

## 4. What we selected

| **Group**                  | **What it is**                                                                                     | **Captures** | **Why it is useful**                                                                                                                                                                          |
|----------------------------|----------------------------------------------------------------------------------------------------|--------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Credential dumping (T1003) | Stealing passwords and hashes from LSASS memory, the SAM registry, the domain database, and others | 17           | Same goal, different traces. Telling them apart requires reading the evidence, not matching a name.                                                                                           |
| Remote services (T1021)    | Running commands on another machine over SMB, DCOM or WinRM                                        | 14           | Same goal, different mechanism, each visible differently in the logs.                                                                                                                         |
| WMI (T1047)                | Another way to run commands remotely                                                               | 6            | A close relative of remote services, so easy to confuse with it.                                                                                                                              |
| Process injection (T1055)  | Running code inside another program                                                                | 5            | Hides activity inside legitimate programs.                                                                                                                                                    |
| Proxy execution (T1218)    | Running code through trusted Windows programs such as mshta or regsvr32                            | 10           | A control: the program names appear both in the logs and in ATT&CK's descriptions, so the keyword baseline should do well. If RAG wins elsewhere but not here, the result is more believable. |
| Impairing defences (T1562) | Mostly turning off Windows event logging                                                           | 7            | Some of the evidence is logging that stops, a different kind of signal.                                                                                                                       |
| LSASS attacks              | Full attacks ending in credential theft, 7 to 10 labels each                                       | 7            | The only data for the incident use case.                                                                                                                                                      |

Total: 66 captures, 77 files, about 832,000 events.

## 5. How the groups serve the use cases

| **Use case**     | **What the data must provide**                                                     | **Where it comes from**                                                   |
|------------------|------------------------------------------------------------------------------------|---------------------------------------------------------------------------|
| Advisory         | Techniques with close relatives, so the decoys in a question are hard to rule out  | The look-alike families (credential dumping; remote services and WMI)     |
| Proactive review | Labels we can trust, since any real behaviour the label leaves out scores as wrong | All single-technique captures, after dropping the three with wrong labels |
| Incident         | Several connected attack steps in one capture, buried in ordinary activity         | The 7 LSASS attacks                                                       |

## 6. Left out, and why

| **Left out**                                                              | **Reason**                                                                       |
|---------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| Technique families with fewer than 6 captures (23 families)               | Too few to measure                                                               |
| Linux and cloud captures                                                  | Different platform and log format                                                |
| The other two multi-step attacks (Golden SAML, Log4Shell)                 | Depend on cloud, Linux or network logs                                           |
| The two Windows captures with several labels (PurpleSharp, Cobalt Strike) | Their labels fall mostly outside our families                                    |
| Network log files                                                         | We read host logs only                                                           |
| Two Rubeus captures                                                       | Labelled as stealing the domain database, but the tool requests Kerberos tickets |
| Windows Vault capture                                                     | Labelled as process injection, but it reads stored passwords                     |

## 7. Why the rule uses only the metadata files

Michel writes the evaluation queries. If the person writing the queries also picked captures after reading the logs, a reviewer could fairly ask whether captures were chosen because the system does well on them. Every step of the rule uses only what the dataset's metadata files say: platform, number of labels, family size, title and tool. Apart from the trial capture, which we read during the trial, nobody read the events in these captures before the rule was fixed.

## 8. What the selection showed us

- **The trial capture was unusually small.** It has 184 events; a typical selected capture has about 4,300, and the LSASS attacks 40,000 to 60,000. Finding the attack is a needle-in-a-haystack problem everywhere, which is exactly what the project tests. It also means nobody can check a whole capture by reading it.

- **Labels can be wrong or invisible.** Three were plainly wrong and dropped. The LSASS attacks also carry labels for steps that leave no trace in host logs, such as preparing tools before the attack (D24).

- **The LSASS attacks have nearly identical label sets.** A system that always gives the same answer would score well on them, so we need a "most common answer" comparison for that group. With only 7, they are reported as a case study; the single-technique captures carry the main comparison.

- **Our scoring checks which techniques were found, not their order.** Unless we add a measure of order, the incident use case should be described as identifying the techniques in an incident, not reconstructing the sequence. Still open.

## 9. Where the data is

The 77 files are stored in the repository exactly as published, in data/raw/otrf/, with a list of every file, where it came from and a fingerprint (checksum) that proves it has not changed. The labels are kept separately, in data/labels/otrf/, and only the scoring code reads them. Full details: docs/DATA_SELECTION.md.

# Appendix: Data Cleaning

## What cleaning is for

Raw logs are messy. Before we split them into chunks and search them, we tidy them so that all three systems work from the same consistent set of events. Cleaning must not make the test easier or harder for any one system, so it never reads the labels, and its rules come from how the logs are structured, not from knowing where the attack is. Michael leads this step. The full proposal is in docs/CLEANING_WORKFLOW.md.

## What we found in the raw data

| **Finding**                                                             | **Why it matters**                                                                            |
|-------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------|
| About 832,000 events in total                                           | The trial capture had 184. Everything must work at this bigger scale.                         |
| About 4% of events are exact copies of another event in the same file   | Copies crowd out other evidence when we search.                                               |
| Some files contain stray unreadable characters, and 14 lines are broken | The current code stops on the first one.                                                      |
| 237 kinds of event and 380 different field names                        | The trial capture had about 17 kinds of event; the code only knows those.                     |
| Four different timestamp fields, none present in every event            | We need one consistent time for each event.                                                   |
| One log name written in two ways ("Security" and "security")            | The same thing gets counted twice.                                                            |
| A field on 240,000 events that names the dataset ("mordorDataset")      | It could tell the model where the logs come from.                                             |
| Half of all events are one kind: a program opening another program      | It is the biggest source of noise, and also the main evidence of credential theft from LSASS. |

## The steps

1.  **Check** every file against its fingerprint.

2.  **Read** every log file, recording any unreadable characters or broken lines rather than stopping.

3.  **Label each event with its origin**: which capture, which file, which line. Every cleaned event can be traced back to the original.

4.  **Make names and times consistent.**

5.  **Remove fields added by the collection tools**, including the one that names the dataset.

6.  **Remove exact duplicates**, keeping the first copy and counting the rest.

7.  **List every kind of event and field** and decide which to keep. Xin's code uses this list to build chunks.

8.  **Optionally reduce volume** (see The one risky choice).

9.  **Optionally replace names** of lab users, machines and domains with neutral stand-ins (D22).

10. **Write the cleaned events and a report** of what each step changed, capture by capture.

11. **Check the result**: counts add up, and running it again gives exactly the same output.

## The one risky choice

The obvious way to cut noise is to drop the most common kind of event, a program opening another program. But that is exactly how stealing credentials from LSASS shows up in the logs. Filtering it could delete the evidence for our largest group, or keep it only because someone knew where to look. We propose starting with no volume filtering and revisiting only if retrieval quality or cost demands it.

## Who sees what

Michel writes the queries, so he sees only totals across all captures, never individual events or capture-by-capture breakdowns of event kinds. Michael and Xin work with the events freely.

## Still to decide

Michael decides the open points in each step. Two decisions affect everyone and should be settled before the first full index is built: whether to replace names (D22), and whether a capture made of several files counts as one capture (D28).

# Appendix: Queries

## Templates

To build the full query set, ChatGPT drafted 96 query templates with slots for the host, time window and log sources, plus a list of candidate techniques (advisory) or an anchor (incident). It saw nothing from the logs. Michel reviewed every template and kept 76. Code then filled the slots for each of the 66 captures.

## Why the decoys need checking

Advisory queries ask the system to confirm or rule out a list of candidate techniques: the real one plus decoys. That only works if no decoy are present in the capture, and the labels cannot guarantee it. Each capture is labelled with the technique it was built to show, but the attacker usually did other things along the way: the trial capture also used PowerShell, rundll32 and log clearing, none of them labelled. If one of those were offered as a decoy, a system that correctly said it happened would be scored as wrong, penalizing exactly the evidence-reading we want to measure. So before decoys were drawn, each capture had to be read and anything that happened struck from its decoy list.

## How the check was done

Michel writes the queries and must not read the logs, and checking 66 captures by hand would have taken 11 to 16 hours. An AI workflow did the reading instead, in two passes. It cited the log lines behind every judgement, treated anything uncertain as having happened, and reported only totals, never what it found. The same workflow picked the anchor for each of the 21 incident queries, using rules written in advance.

## What it found

The workflow found 133 decoy-list techniques that happened but are not labelled, plus 26 it could not settle. All 159 are now barred as decoys for their capture. Every capture still has 19 to 29 usable decoys (typically 26). In 7 captures every close relative of the real technique was struck out, so their decoys come from other families, which makes those queries somewhat easier.

## Still to check

Before the queries are used, Michael or Xin will check a sample of the workflow's judgements against the logs. The full method is in docs/DECOY_EXCLUSION.md.
