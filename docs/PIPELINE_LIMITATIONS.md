# Pipeline scope and limitations

Recorded 2026-10-25. This document describes the current implementation, not a deployment
certification or a finding about what MiniLM or Chroma could support in another system.

## Intended use

This is a course research prototype for reproducible, offline experiments on selected,
recorded OTRF Windows security captures. The study compares keyword, same-model no-retrieval
and RAG attribution, with optional tuning if feasible. Its goal is to measure whether retrieval
improves technique attribution under the agreed protocol, not to assume that it does.

The current working pilot ends at retrieved evidence:

```text
Recorded logs -> parse/format -> token-bounded chunks -> MiniLM -> local Chroma -> top-k text
```

Qwen generation, final prompt construction and full experimental evaluation are not yet
connected end to end in this pilot. Successful indexing is not evidence of detection accuracy.

## Engineering scope

| Area | Current capability and boundary |
| --- | --- |
| Data ingestion | Manual batch scripts over saved trial files. No live endpoint, message queue, file watcher or continuous log collection. |
| Updates | Stable IDs and upsert avoid duplicate records when replaying the same input. This is not a complete incremental-update system: no ingestion checkpoints, late-event policy, deletion propagation or stale-record reconciliation. |
| Rebuilding | The trial runner recomputes embeddings each time. Its input/settings hash selects a collection; changed inputs can create a new collection. Automated collection migration, retirement and cleanup are absent. |
| Scale | Verified on 184 events / 418 final chunks. No measured throughput, concurrency, latency or resource guarantee for the roughly 832,000 selected source events. Scripts materialize chunks/vectors in memory; full-data batching and embedding cost need measurement. |
| Storage | Chroma PersistentClient stores files locally and survives reopening. We have not implemented a distributed service, high availability, backup/restore workflow or disaster-recovery testing. |
| Serving | No deployed multi-user API, authentication/authorization layer, tenant isolation, rate limiting or service-level objectives. Capture filtering scopes research queries; it is not an access-control mechanism. |
| Operations | Tests and local JSON reports exist. No production metrics/alerting, scheduled jobs, automatic retries/checkpoints or managed deployment lifecycle. |
| Automated response | No live alert generation, containment or remediation execution. A generated suggestion, when generation is added, will not constitute an authorized response action. |

These exclusions keep the research project focused. A production service would need separate
requirements, implementation and validation; adding all of them is not a prerequisite for
answering the study's research question. Chroma or CPU use alone does not establish a scale limit.

## Scientific and current implementation limitations

- **Retrieval quality is not established.** Trial P1 and I3 top-5 results were partly related
  to host/process scope but missed the clear LSASS dump evidence. Similarity is not a threat
  probability or proof that the evidence answers the question.
- **Evidence can be incomplete.** Splitting preserves formatted text across all parts, but
  retrieval can return only some parts or events. Fields omitted by formatting remain absent.
- **Dataset coverage is bounded.** The study selection is 66 lab captures, Windows host logs
  only. The current formatter is still trial-specific. Full-selection cleaning/schema support
  is unfinished; results must not be generalized to arbitrary live enterprise logs.
- **Labels have limits.** Published labels are capture-level, not an exhaustive event-level
  annotation. Some activity can be real but unlabelled or not visible in the selected sources.
  Apply the agreed scoring decisions rather than interpreting every extra prediction as false.
- **Public-data and background cues remain concerns.** Model memorization, lab identifiers and
  shared family-specific background text can affect results. Follow D15/D22 and the planned
  sensitivity/control analyses; this prototype has not ruled out those effects.
- **Reproducibility is still being completed.** Source archives are pinned/checksummed, but
  the pilot model revision is unresolved and local RAG dependencies are unpinned. Collection
  hashing is not a substitute for a fully pinned model/tokenizer/environment and run manifests.
- **Security behavior is not validated for deployment.** Arbitrary log text may contain
  adversarial instructions. No deployed-system prompt-injection or data-isolation assessment
  has been completed. Retrieved log text must be treated as evidence, not instructions.

Unlike production features outside scope, the research-critical items—data integrity,
evidence selection, provenance, leakage controls, comparable budgets and reproducible
evaluation—still need work before making claims in the final report.

## Wording for the report or demonstration

> This pipeline is an offline research prototype for ATT&CK technique-attribution experiments
> on selected recorded security captures. It has not been validated for production monitoring,
> continuous ingestion, operational alerting or large-scale concurrent use. Current pilot
> checks demonstrate ingestion and retrieval mechanics, not attribution accuracy or real-world
> detection effectiveness. Engineering and scientific limitations are reported separately.

## Related records

- [Setup and current reproduction path](PIPELINE_SETUP.md)
- [Pilot findings, including poor top-k results](../notebooks/rag_pipeline/NOTES.md)
- [Chunking policy and token limits](CHUNKING_POLICY.md)
- [Dataset selection](DATA_SELECTION.md) and [proposed cleaning workflow](CLEANING_WORKFLOW.md)

Basis: repository implementation and recorded pilot outputs. The YouTube playlist supplied
during discussion could not be retrieved; this document does not attribute claims to it.
