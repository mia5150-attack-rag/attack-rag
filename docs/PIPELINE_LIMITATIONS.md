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
| Scale | Original raw trial: 184 events / 418 chunks. The 2026-11-01 cleaned runner uses bounded embedding/index batches and restart checkpoints; 798,782 cleaned events pass formatting. The full index is being measured, not yet established as complete. No concurrency or production latency/resource guarantees. |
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
  only. A cleaned-envelope formatter now implements the expanded field policy and validates
  all 798,782 retained records. Full-index completion and useful retrieval are separate checks;
  results must not be generalized to arbitrary live enterprise logs.
- **Labels have limits.** Published labels are capture-level, not an exhaustive event-level
  annotation. Some activity can be real but unlabelled or not visible in the selected sources.
  Apply the agreed scoring decisions rather than interpreting every extra prediction as false.
- **Public-data and background cues remain concerns.** Model memorization, lab identifiers and
  shared family-specific background text can affect results. Follow D15/D22 and the planned
  sensitivity/control analyses; this prototype has not ruled out those effects.
- **Reproducibility is still being completed.** Source archives are pinned/checksummed, but
  the original pilot model revision is unresolved and local RAG dependencies are unpinned.
  The cleaned runner now resolves/pins its cached snapshot and records package/code versions. Collection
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

## Review of the supplied RAG video transcripts

Reviewed 2026-10-25 using the four user-supplied Tactiq text transcripts, not independently
verified video playback. These are educational discussion sources, not experimental evidence
for our system. Transcript wording and numerical examples may include transcription errors.
The original playlist/video pages were inaccessible earlier; the supplied texts now let us
compare their themes with the implementation.

| Transcript / relevant segment | Implication for our project | Scope/status |
| --- | --- | --- |
| [RAG foundations](https://www.youtube.com/watch?v=UurHstgIbLw), 04:36–05:20 and 05:32–06:44: evidence selection and chunk boundaries | Retrieval can omit the answer; preserving every character across parts does not establish that any retrieved part is sufficient. | Current limitation; inspect sibling-part and related-event coverage. |
| Foundations, 06:46–08:00: embedding/domain fit and limits | A general embedding model may rank security-log evidence poorly. Use compatible document/query encoders and preprocessing; enforce the actual model limit. | MiniLM is a pilot choice, not a validated best model for logs. |
| [Scaling RAG](https://www.youtube.com/watch?v=iycEuUhYMgo), 01:39–03:23 and 08:22–10:14: exact strings, hybrid search and reranking | Dense similarity is not exact process-ID, path or code matching. Candidate generation can be compared with lexical search and optional reranking. | Development experiments to consider, not implemented or guaranteed improvements. |
| Scaling RAG, 03:25–06:24: ingestion, updates and cost | Batch size, embedding time, peak memory and restart behavior need measurement on the selected data. | Bounded batching/checkpoints may help our study; distributed production services and live freshness remain outside scope. |
| Scaling RAG, 10:14–10:44: context position | Even relevant evidence can be overlooked during generation. Record context ordering and final prompt token budget. | Generation-stage check pending; changing ordering must be versioned and evaluated. |
| [Agentic RAG](https://www.youtube.com/watch?v=hwxmYqh_ykY), 00:15–04:34 and 05:45–10:49: iterative search and relationships | Our current single-pass retriever has no query decomposition, automatic retry, process-tree traversal or graph search. Multi-event incident questions may need related evidence. | Limitation/future work. Agentic or graph retrieval is not required to complete the agreed comparison. |
| [Advanced RAG and memory](https://www.youtube.com/watch?v=h19mC2ekWj8), 10:28–13:14: evidence support and separate evaluation | Evaluate evidence selection separately from the generated answer, retain source references, and permit insufficient-evidence answers when generation is added. | Research-critical evaluation work; no claim-level verifier or calibrated abstention policy is implemented. |
| Advanced RAG, 08:46–10:23: separate corpus and agent memory | Do not feed model-generated answers, evaluator labels or conversation notes back into the experimental evidence index. | Corpus stays read-only during answering; persistent conversational/agent memory is outside current scope. |

### Qualifications: what we should not copy as guarantees

- RAG supplies retrieved evidence, not guaranteed truth. Better retrieval can still miss facts;
  rerankers, agent self-checks and entailment classifiers can also be wrong. A citation can point
  to a real event without supporting the generated claim. Check support, not just source existence.
- Hybrid search is an option to test, not universally superior or the only reliable architecture.
  Reranking cannot recover evidence absent from its candidate list. Exact vector-neighbor search
  finds nearest vectors; it does not guarantee relevance to an analyst's question.
- The foundation video's illustrative 1,000-token chunk/200-token overlap does not fit our
  256-token MiniLM configuration. Retain measured token bounds and evaluate any overlap/context
  expansion under the same final Qwen budget. Prefix repetition currently consumes part of that budget.
- Metadata filters can implement research scope without providing authorization. Our capture
  filter is not a user-permission system. Likewise, a graph traversal can be deterministic while
  its extracted nodes, edges or underlying source evidence are incomplete or incorrect.
- Do not apply a generic 0.8 metric threshold, quoted hallucination rate, or benchmark percentage
  as a validated pass/fail rule here. Those figures require their original task, denominator and
  evaluation method. Retrieval relevance, answer support and ATT&CK attribution are different measures.
- The video's 67% retrieval-failure reduction corresponds to a particular contextual-retrieval
  experiment, not an expected gain for our logs. Its primary report defines the combination and
  metric: [Anthropic contextual retrieval](https://www.anthropic.com/engineering/contextual-retrieval).
- Matryoshka dimension reduction requires a suitably trained model; do not simply discard dimensions
  from our 384-dimensional MiniLM vectors and assume preserved quality. See
  [Sentence Transformers documentation](https://sbert.net/examples/sentence_transformer/training/matryoshka/README.html).
- Version manifests aid reproducibility but do not by themselves guarantee deterministic output
  across hardware, library versions or approximate-index construction.

### Priorities for this research prototype

1. Agree the cleaned-event handoff and preserve provenance without label-derived evidence.
2. Measure embedding/index costs on a small agreed development subset before full-data indexing.
3. Diagnose retrieval using unchanged development questions. Consider identifier normalization,
   lexical/dense combinations and sibling expansion as separate, recorded experiments.
4. If hybrid retrieval is added, distinguish its lexical candidate-retrieval component from the
   standalone keyword ATT&CK-attribution baseline. Keep the study's comparison conditions explicit.
5. Connect Qwen with evidence references and a fixed context/output budget shared with no-retrieval.
   Report attribution metrics separately from evidence coverage and unsupported-answer checks.
   Without exhaustive event relevance annotations, do not claim measured full retrieval recall;
   curated inspections should be labelled as such. Automated judging is supplementary, not gold truth.

Do not expand the project into agents, knowledge graphs, memory services or distributed deployment
solely because a tutorial presents them as the next stage. They would change scope, compute cost
and experimental controls and require a separate team decision.

Basis: repository implementation, recorded pilot outputs and the supplied transcript excerpts.
No quoted deployment thresholds or tutorial performance numbers are adopted as project targets.

## Answer parsing (added 2026-11-08)

The parser that turns model text into (ID, name) pairs is untested on real model output. It reads an ID only at the start of a line (or in JSON), keeps an explanation after a name as part of the name, and cannot tell a finding from a ruled-out item. Details and the freeze rule are in [ANSWER_PARSING](ANSWER_PARSING.md).
