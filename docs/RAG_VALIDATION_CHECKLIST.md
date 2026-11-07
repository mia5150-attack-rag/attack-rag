# RAG validation checklist

This checklist separates prerequisites from the validation of retrieval itself. The
goal is to ensure that a poor answer is not caused by an incomplete index or by
evidence being lost before retrieval.

Live execution record: [PIPELINE_STATUS](PIPELINE_STATUS.md). The local preliminary runner
is `scripts/validate_dev_retrieval.py`; generated evidence stays in ignored `runs/`.
D5/D19/D20 require dev-only validation now and Kaggle reference runs. Historical full local
index completion does not authorize held-out searches or replace the staged Kaggle rebuild.
Experiment rationale and adoption/regression review:
[RETRIEVAL_IMPROVEMENT_LOG](RETRIEVAL_IMPROVEMENT_LOG.md). Always report per-query losses and
mixed changes alongside gains; passing code tests is not a generality or relevance guarantee.

## What counts as RAG validation?

Most items below validate the RAG pipeline, but they are not all the same kind of
test:

1. **Index completeness** is an ingestion prerequisite. Chroma cannot retrieve
   parts that have not been indexed.
2. **Evidence preservation** validates the cleaning, formatting and splitting
   boundary before retrieval.
3. **Retrieval quality** validates whether the search returns useful evidence for
   the questions.
4. **Qwen evaluation** validates the end-to-end system after the first three
   areas are complete.

Do not report retrieval or Qwen results from a full-selection index while its
status is still `building`.

## 1. Verify authorized-index completeness

- [ ] Confirm the indexing process has exited normally.
- [ ] Confirm the checkpoint status is complete, not `building`.
- [ ] Reconcile retained events with the report for the authorized scope: seven
      development captures now. The 66-capture local build is historical engineering
      evidence, not a requirement to open held-out evidence during development.
- [ ] Reconcile generated parts and committed Chroma records with the indexing
      checkpoint.
- [ ] Verify every selected capture has cleaned input, generated parts and
      indexed records.
- [ ] Verify resumable indexing did not skip or duplicate parts.
- [ ] Record the final index identifier, model revision, embedding dimension,
      chunking policy and configuration hash.

## 2. Audit evidence preservation

For representative questions, trace each expected evidence item through the
complete pipeline:

```text
source archive/member/line
  -> retained envelope
  -> formatted event text
  -> token-safe part(s)
  -> provenance record
  -> Chroma record
  -> retrieved result
```

Check that the following categories survive when present:

| Category | Example fields |
| --- | --- |
| Time and scope | `TimeCreated`, `UtcTime`, `Hostname`, `Channel`, `EventID` |
| Process identity | `Image`, `ProcessName`, `ProcessId`, `ProcessGuid` |
| Process relationships | `ParentImage`, `ParentProcessId`, `ParentProcessGuid` |
| Commands and scripts | `CommandLine`, `Application`, `ScriptBlockText`, `Payload` |
| Process access | `TargetImage`, `TargetProcessId`, `GrantedAccess`, `CallTrace`, `AccessMask` |
| Files | `TargetFilename`, `ObjectName`, `Path`, `CreationUtcTime` |
| Accounts | `UserName`, `AccountName`, `SubjectUserName`, `TargetUserName`, `Domain` |
| Network | `SourceAddress`, `SourcePort`, `DestinationIp`, `DestinationPort`, `Protocol` |
| Services and registry | `Service`, `TargetObject`, `Details`, `ObjectName` |

Use the trial LSASS case as the first focused audit. Include the process-access
event, relevant process identifier, `comsvcs` or related command evidence, dump-file
creation, and nearby process/timeline events. For long events, verify that field
boundaries and repeated context remain understandable across continuation parts.

Structural checks already exist for envelope validation, field-policy coverage,
token limits and exact formatted-text reconstruction. Those checks do not by
themselves prove that the selected fields are sufficient security evidence.

For the broader review, `scripts/audit_reference_fields.py` consumes a private,
explicit source-reference catalog only AFTER retrieval. Distinguish three stages:

- Source fields omitted from formatted evidence: a field-policy issue, not a search miss.
- Formatted/indexed evidence absent from candidates: a candidate-retrieval issue.
- Candidate evidence missing from budgeted context: a selection/packing issue.

Measure original body spans, not repetitions in context prefixes. Record partial and
complete field identities as well as reference-event hits. Capture-wide diagnostic
references are non-exhaustive and not automatically necessary for every question;
Michael must review relevance, applicability and contradictory timestamp bases. Do not
feed evaluator catalogs back into ranking or share their evidence with Michel (D6).
Smaller local vector-copy indexes can help preflight checks, but change the ANN graph
and do not replace the shared Kaggle build or final query-specific relevance review.

## 3. Validate retrieval quality

- [ ] Create a small query-to-evidence set for representative advisory,
      proactive and incident questions.
- [ ] For every expected evidence item, record its capture, source event,
      event key and one or more part IDs.
- [ ] Run each query with several retrieval sizes, such as `top_k` 5, 10, 20
      and 50.
- [ ] Measure evidence recall at each `top_k`, not only whether Chroma returned
      results.
      With a non-exhaustive reference set, call this **reference-event coverage**, not
      exhaustive recall. Distinguish one sibling-part hit from complete decisive evidence.
      Record which captures/questions have no reviewed relevance annotations.
- [ ] Inspect false positives and whether retrieved parts support the question.
- [ ] Test decimal and hexadecimal process identifiers and other exact anchors.
- [ ] Compare vector-only, exact-match and hybrid retrieval.
- [ ] Test expansion to nearby events from the same process, host or time window.
- [ ] Record the retrieval protocol and freeze it before Qwen evaluation.

The existing P1 and I3 trial results are development findings: retrieval returned
technically valid rows but missed clear LSASS/dump evidence. They are not a final
retrieval-quality score.

## 4. Run end-to-end Qwen evaluation

Only after the previous sections pass:

- [ ] Format retrieved evidence for Qwen without labels, capture IDs or source
      paths that would leak the answer.
- [ ] Verify the evidence budget and ordering.
- [ ] Run Qwen on the frozen query set with the frozen retrieval configuration.
- [ ] Compare RAG with no-retrieval and baseline systems.
- [ ] Preserve manifests, failures and retrieval outputs for every run.
- [ ] Report retrieval failures separately from answer-generation failures.

## Completion criteria

The full RAG pipeline is ready for study results only when:

1. the index for the authorized phase/scope is complete and reconciled (seven dev captures
   first; held-out test stage only after the configuration freeze);
2. representative evidence survives cleaning, formatting and splitting;
3. retrieval quality is measured against an explicit evidence set; and
4. the retrieval protocol and Qwen evaluation are reproducible.

