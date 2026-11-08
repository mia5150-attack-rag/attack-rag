# Proposed answer prompt (starting point for v0001)

Written 2026-11-08 by Michel, drafted with an AI assistant. Status: a proposal. It is not in `prompts/`, so it has not
claimed the append-only `v0001` slot, and no run has used it.

## D6 handling

D6 says whoever builds the evaluation queries does not iterate on prompts. Michel wrote both query sets (D30, D33), so
the terms for this draft are:

- It was written once, before any development run, from the query types in `docs/QUERY_METHOD.md` and the output
  syntax in `docs/ANSWER_PARSING.md`. It was not shaped by any model output, label or result.
- Michel does not revise it. Xin and Michael own every change from here, including whether to adopt it at all.
- It contains no technique, tactic, dataset name or capture identifier (D4), and no worked example, so nothing
  label-derived can enter through it. Michel has not opened `data/labels/` or `data/processed/`.

Xin and Michael can discard it and write their own. The parser accepts JSON as well as the line layout below.

## Template

Two slots, `{query}` and `{evidence}`. The same text serves every arm (D7, D12): `{evidence}` holds numbered retrieved
chunks for RAG and a seeded sample of raw events for the no-retrieval arm, formatted alike (`format_context`).

```text
You are helping a security analyst review recorded Windows log events.

Question:
{query}

Log events:
{evidence}

Task:
Decide which MITRE ATT&CK Enterprise techniques the log events support, using only what is in the events above.
If the question lists candidate techniques, consider only those candidates, and leave out any candidate the events
do not support. Do not assume that every candidate happened.

Answer in exactly this layout:

Summary: one to three sentences on what the events show. Do not write technique IDs in the summary.
Techniques:
T#### | Technique Name
T####.### | Parent Technique Name: Sub-technique Name

Rules for the Techniques list:
- One technique per line. Put nothing after the name.
- Use the official ATT&CK ID and the official ATT&CK name. For a sub-technique, write the parent name, a colon, then
  the sub-technique name.
- Use the sub-technique when the events support it, otherwise the parent technique.
- List only techniques the events support. Do not list techniques you ruled out or only considered.
- If the events support no technique, write the single line NONE under Techniques:.
```

## Choices and what each assumes

| Choice | Reason | Risk |
| --- | --- | --- |
| Line layout, not JSON | A 7B model in 4-bit usually keeps a line layout intact more reliably than JSON. | Unmeasured for Qwen2.5-7B. |
| Nothing after the name | The parser reads the name to the end of the line (ANSWER_PARSING limit 3). | The model may add a reason anyway. |
| No example technique | Any example ID could bias the answer or overlap a labelled technique (D4), and the blinding rule keeps Michel out of the labels. | The model may misread the placeholder form `T####.###`. A worked example is the first thing to test. |
| "Official name, Parent: Sub" | The scorer's name fallback needs an exact match (D8). | The model's memory of ATT&CK may predate the 8543c5b renumbering. The ID may be stale and the name right, which the fallback is for. |
| "List only techniques the events support" | Keeps precision from collapsing when the model lists everything it can think of. | It may cost recall, especially on proactive and incident questions where retrieval returns few events. This is the main knob to test on the development captures. |
| Candidate sentence | Matches advisory verification and D23. | The query text, not the prompt, supplies the candidates. |
| No citation of evidence numbers | The retrieved chunk IDs are already stored in `TriageResult.evidence_chunk_ids`. | None for scoring. |
| One summary line | Fills `TriageResult.summary` for hand review. | A summary can drift into naming techniques. The parser ignores IDs inside sentences. |

## Not done

- `pipeline/prompt.py` (`load_prompt`, `format_context`) is still a stub. Nothing loads this text yet.
- Token cost is unmeasured. The template is short, about 250 tokens before the question and evidence, but the trial
  prompt was 2,106 tokens in total and the evidence dominates.
- How the text is split between system and user messages is open. It works as one user message.
- No run has used it. The checks in ANSWER_PARSING (read parser output against raw text, count empty answers) apply to
  the first outputs.
