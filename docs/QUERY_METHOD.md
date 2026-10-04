# Attack-RAG: Query Drafting Method

**Description.** How evaluation queries are designed, generated, checked and reported, how the method was applied in
the two-day trial, and the sources behind it.

**Status.** Working draft, 2026-09-28. Michel's method, pending team agreement. Open decisions D22 to D25 are in
`docs/DECISIONS.md`. The trial record is in `notebooks/trial/`.

## 1. Understand why the queries matter

The queries are the questions every system answers, so they decide what the project measures. They can fail in two
ways: too easy, when the question gives away the answer, or unrealistic, when no analyst would ask it.

## 2. Start from the use cases

| Use case | What triggers it | What the analyst already knows | Threat-hunting equivalent |
| --- | --- | --- | --- |
| Advisory | An advisory names an actor and its techniques | The candidate techniques (advisories list ATT&CK IDs) | Hypothesis-driven or intelligence-led hunt |
| Proactive review | A routine, standing review | Almost nothing | Baseline hunt |
| Incident | An alert, a suspect host, a known account | A starting point, but not what happened | Incident-triggered hunt |

Specificity runs from advisory (most specific) through incident to proactive review (most general).

## 3. Score each use case as its own task

- **Advisory: verification.** The query names a candidate set: the true techniques plus decoys. The system says which
  candidates are present. Precision catches a system that confirms everything; recall catches one that misses real
  techniques. The candidate set is built by code, never by the LLM.
- **Proactive review: open attribution.** Scope only (host, time, log sources), with no behaviour. The purest test of
  the claim, and the hardest for retrieval.
- **Incident: chain attribution.** One anchor; the system reconstructs what happened around it.
- Results are reported per use case and never pooled.

## 4. Build each query from a template

Each query fills slots adapted from the ABLE structure (Actor, Behaviour, Location, Evidence) used in threat hunting.

| Slot | Advisory | Proactive review | Incident |
| --- | --- | --- | --- |
| Actor | Generic actor from the advisory framing | No | No |
| Behaviour | The candidate set, built by code | No | No |
| Location | Host or environment | Host or time period | Host, plus the anchor |
| Evidence | Available log sources | Same | Same |

Each template also takes one question type from Cadet et al.: **identification** (what happened, which host, process,
account or file), **timeline** (what came first and next) or **remediation** (what to contain, collect or check).
Every question must be answerable by naming techniques, because that is what is scored.

## 5. Generate with an LLM, under constraints

1. **Limit its inputs.** The generator sees only the use case, the filled slots and the question type. It never sees
   labels, metadata or raw events, because questions written while looking at a text tend to reuse its words, which
   would favour the keyword baseline.
2. **Use a different model family from Qwen.** One study found that systems built on the same LLM that produced a
   synthetic test set scored higher on it, most clearly when that LLM wrote the relevance judgments and less
   consistently when it wrote the questions (Rahmani et al., CIKM 2025). An earlier study found no such bias
   (Rahmani et al., SIGIR 2024). The evidence is mixed; avoiding the overlap costs nothing.
3. **Version the prompt.** Generation prompts live in `prompts/query_generation/`, append-only. The query set is
   frozen before anyone works on the systems' prompts (D5, D6).

## 6. Build advisory candidate sets

- The set is the true label plus 2 to 5 decoys, drawn by code with a fixed seed from Windows techniques in MITRE
  ATT&CK.
- Before decoys are drawn, a person reads the capture and excludes techniques that happened but are not labelled, and
  the label's parent technique. Otherwise a correct answer is scored as wrong.
- For the full study, near-miss decoys (sibling sub-techniques) are drawn alongside random ones, which are easy to
  rule out.
- Map revoked technique IDs to their replacements (ATT&CK `revoked-by` relationships) before building exclusions,
  labels and candidate sets. In the trial, T1070.001 was excluded but the pinned ATT&CK version replaces it with
  T1685.005, which was therefore still eligible as a decoy (not drawn).

## 7. Choose incident anchors

- Allowed: identifiers (host, user, time window, process ID). Not allowed: anything that describes behaviour.
- Anchor type is recorded with every query and results are split by it, because anchor choice sets difficulty (D25).
- Anchors are chosen by a rule that does not depend on anyone who has read the answer: drawn from the capture's
  identifiers by code, or chosen by a team member who has not seen the events (D25, open).

## 8. Check every query

**Automatic filters**, run first, with advisory candidate lists exempt:

- forbidden terms: technique IDs and names, sub-technique names, capture metadata words, tool names;
- two-word overlap with the ATT&CK names and descriptions of the true techniques;
- word overlap with the capture's events.

**Human review**, second. Each query is checked against five questions:

1. Does it hint at the answer?
2. Does it assume something happened?
3. Does it fit its use case and question type?
4. Can it be scored by technique IDs?
5. Would an analyst ask it?

Each query is accepted, accepted with edits, or rejected, with a one-line reason. Near-duplicates (same intent at the
same length) are rejected. Edited wording goes back through the filters. A second team member reviews a sample.

## 9. Vary the wording

Analysts write short, direct questions; LLMs write longer, formal ones. Within each use case and question type, keep a
short, medium and long version of an intent, and check that results are stable across phrasings.

## 10. Compare with a hand-written check set

A small human-written set is run alongside the generated set, and system rankings are compared. If RAG beats
no-retrieval on generated queries but not on human ones, the generated queries are the problem. Deferred to the full
study: the trial has no independent hand-written set.

## 11. Report what the method can and cannot show

- Generated test sets make evaluation easier, so absolute scores are likely optimistic.
- They largely preserve the ranking of systems, which suits a comparative claim.
- The Brief requires any LLM used in the method, including to write queries, to be described in the Method section.

## 12. Record how the trial applied the method (2026-09-27)

**Superseded first draft.** Claude drafted 30 queries, but it had read the capture's events (breaking step 5.1). Kept
for comparison only in `notebooks/trial/queries_generated.md`.

**Generation.**

| Item | Value |
| --- | --- |
| Capture | SDWIN-201018195009 (OTRF Security-Datasets commit d9d40ef), label {T1003.001} |
| Prompt | `prompts/query_generation/v0001.md`, SHA-256 `4b3f6a0e7099b4f61dd9b9aaf384e1ada355880dcc41ab9e098586be34fc9ad4` (as stored in the repository; Windows line endings change it locally) |
| Generator inputs | Host, date, log sources, six identifier anchors. No events, labels or metadata. |
| Generator | ChatGPT, model GPT-5.6 Sol, run by Michel, 2026-09-27 |
| Output | 30 queries, 10 per use case, raw in `notebooks/trial/queries_chatgpt_raw.md` |
| Decoys | Seed 42, mitre/cti commit 8543c5b (Enterprise ATT&CK, modified 2026-07-31) |
| Decoy exclusions | T1003 (parent); T1059, T1059.001 (PowerShell); T1218, T1218.011 (rundll32); T1070, T1070.001 (the capture's Security 1102 log-cleared event) |

**Filters.** No forbidden terms. ATT&CK overlap only "windows security", the log-source name supplied in the prompt.
Event overlap only scope and anchor words.

**Review by Michel.**

| Decision | Count | Queries |
| --- | --- | --- |
| Accepted as generated | 15 | A1, A4, A6, A7, P1, P2, P3, P4, P7, P8, I1, I2, I3, I4, I7 |
| Accepted with edits | 8 | A2, A3, A9, P5, P6, P9, I5, I6 |
| Rejected | 7 | A5, A8, A10, P10, I8, I9, I10 |

Final trial set: 23 queries (advisory 7, proactive review 9, incident 7), in `notebooks/trial/queries.md` and
`queries.json`. Every decision, reason and original wording is in `queries_chatgpt_review.json`.

## 13. Carry lessons into prompt v0002

- Remove the line asking for questions answerable by naming techniques. It made 24 of 30 questions say "techniques"
  and crowded out style variety; answer format is the pipeline's job.
- Stop choosing anchors from knowledge of the events. In v0001, process 4824 and 07:50:06 point almost straight at the
  attack (D25).
- Watch for advisory wording that assumes every candidate happened ("In what order did {candidates}..."), the most
  common fixable fault.
- Give incident questions incident framing. Whole-capture anchors (the host, the full time window) otherwise read as
  proactive questions.

## 14. Track the open decisions

| ID | Question | Decide by |
| --- | --- | --- |
| D22 | Replace user, host and domain names consistently before chunking, since they are tied to the public dataset | Ingest design, Weeks 5 to 7, before the first full index |
| D23 | Score advisory answers outside the candidate set: ignore, or count as false positives | Before the evaluation runner, Weeks 5 to 7 |
| D24 | Score proactive and incident answers against the label only, or the label plus techniques a person verified in the events | Dataset audit, before the test split is frozen |
| D25 | Anchor selection rule; record anchor type with every query | Before generating full-study queries, Weeks 5 to 7 |

## 15. Sources

Web sources were read through a fetch tool that summarises pages. Section numbers should be checked against the
papers before citing. Nothing is quoted verbatim.

| Source | Used for | Strength | Status |
| --- | --- | --- | --- |
| X. Cadet et al., "Retrieval-Augmented LLMs for Security Incident Analysis," Proc. CAIS, 2026 | Question types; precedent of questions taken from expert-written challenge solutions; contrast: its retrieval uses queries pre-mapped to ATT&CK | Direct precedent | Read (arXiv HTML); appendices not read |
| L. Deason et al., "CyberSOCEval," arXiv:2509.20166, 2025 | LLM-generated questions validated and refined by experts | Moderate | Read (arXiv HTML) |
| H. A. Rahmani, N. Craswell, E. Yilmaz, B. Mitra, D. Campos, "Synthetic Test Collections for Retrieval Evaluation," Proc. SIGIR, 2024 | Synthetic queries preserve system rankings (Kendall's tau about 0.82); all systems score higher on them; about a third survived expert review; no systematic GPT bias | Moderate to strong; web search, not logs | Read (PDF text) |
| H. A. Rahmani, V. Ramineni, E. Yilmaz, N. Craswell, B. Mitra, "Towards Understanding Bias in Synthetic Data for Evaluation," Proc. CIKM, 2025 | Absolute scores distorted, rankings mostly preserved; human queries shorter and more direct; same-model advantage, clearest via LLM judgments | Moderate; weak for the query-specific bias | Read (PDF text); Sections 5 and 6.1.2 to confirm |
| N. Thakur et al., "BEIR," NeurIPS Datasets and Benchmarks, 2021, Section 6 | Lexical bias from how relevance pools were built; extension to query wording is our inference | Moderate, partly inference | Read (ar5iv) |
| Splunk, "Introducing the PEAK Threat Hunting Framework" and "Hypothesis-Driven Hunting with PEAK" | Hunt types; ABLE template | Practitioner framework | Read |
| TaHiTI Threat Hunting Methodology (Dutch financial sector) | Hunt triggers (threat intelligence, ATT&CK, alerts, incidents) | Practitioner framework | Read |
| CISA, advisory AA25-266A | Advisories list techniques by ATT&CK ID alongside prose | Strong; one advisory checked | Read |
| CISA, "Best Practices for MITRE ATT&CK Mapping" | Map from explicit evidence; compare mappings with peers | Guidance | Read |
| Ragas, "Testset Generation for RAG" (documentation) | Query typing by specificity, hop count and scenario | Low; vendor documentation | Read |
| MITRE ATT&CK, mitre/cti commit 8543c5b | Technique names and descriptions for filters and decoys | Primary data | Downloaded |
| OTRF Security-Datasets, commit d9d40ef | Capture and metadata | Primary data | Downloaded, hashes verified |

**Reviewed, not used for the method.** Panickssery et al., NeurIPS 2024 (LLM evaluators favouring their own outputs;
about judging, not question writing). Oniagbi et al., LogTinyLLM and Habibzadeh et al. (no query-construction method).
Chen et al. (not accessible; the 82% and 19% figures remain unverified, D10).

**Links.** [Cadet et al.](https://arxiv.org/abs/2603.18196) · [CyberSOCEval](https://arxiv.org/abs/2509.20166) ·
[Rahmani et al., SIGIR 2024](https://arxiv.org/abs/2405.07767) ·
[Rahmani et al., CIKM 2025](https://arxiv.org/abs/2506.10301) · [BEIR](https://arxiv.org/abs/2104.08663) ·
[PEAK](https://www.splunk.com/en_us/blog/security/peak-threat-hunting-framework.html) ·
[PEAK and ABLE](https://www.splunk.com/en_us/blog/security/peak-hypothesis-driven-threat-hunting.html) ·
[TaHiTI](https://www.betaalvereniging.nl/wp-content/uploads/2026/03/TaHiTI-Threat-Hunting-Methodology-whitepaper.pdf) ·
[CISA AA25-266A](https://www.cisa.gov/news-events/cybersecurity-advisories/aa25-266a) ·
[CISA ATT&CK mapping guide](https://www.cisa.gov/sites/default/files/publications/Best%20Practices%20for%20MITRE%20ATTCK%20Mapping.pdf) ·
[Ragas](https://docs.ragas.io/en/stable/concepts/test_data_generation/rag/)
