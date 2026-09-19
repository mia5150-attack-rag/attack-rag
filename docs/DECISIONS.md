# Decision log

Status values: **settled** (in the proposal), **proposed** (raised during scaffolding, needs a team decision), **open**.
Record the date and the decision once made. Do not delete superseded entries; mark them.

| ID | Decision | Status | Notes |
| --- | --- | --- | --- |
| D0 | Dataset: Mordor/OTRF primary, BOTS alternative | settled | Proposal Section 6 |
| D0b | Vector store: Chroma. Embeddings local. | settled | Proposal appendix; embedding model still open |
| D0c | Model-agnostic interface behind one call | settled | Proposal appendix; implemented as `llm/base.py` |
| D1 | Evaluation unit: set of technique IDs per (query, capture) against that capture's `attack_mappings` | proposed | Mordor labels sit in per-capture metadata, not on events (verified on the OTRF metadata schema; confirm on the actual files during the audit) |
| D2 | Match at technique level, sub-technique level, or report both | open | Affects scores and comparability with published figures |
| D3 | Aggregation: micro vs macro across queries | open | Test targets in `tests/test_metrics.py` cover the single-query case only |
| D4 | Leakage rule: no label-derived field in the index or any prompt, including dataset title, description, tags, and path (folder names contain tactics) | proposed | Enforced for metadata by `LogChunk.validate()`. The proposal's mention of filtering on technique ID applies to evaluation scoring only |
| D5 | Freeze a dev/test split of evaluation queries before prompt iteration; run test once per frozen configuration | proposed | Split by capture where possible so queries about one capture do not sit in both splits |
| D6 | Separate who builds the evaluation query set from who iterates on prompts | proposed | See WORKPLAN suggested split |
| D7 | In the tuning comparison, both arms use the same local base model (frozen vs adapter) | proposed | The proposal pairs Claude with RAG-only and a local model with tuning; that pairing confounds model family with tuning. Report Claude results separately |
| D8 | Technique resolution: model emits IDs (validate against ATT&CK list) or separate lookup step | open | Proposal open decision |
| D9 | Chunking policy (event, time window, process tree) | open | Decide after audit |
| D10 | External comparison: the 82% accuracy and 19% improvement figures come from a survey [2]; check what metric and dataset the underlying studies used before treating them as a comparable target | open | Set-based F1 and "accuracy" are different quantities; the proposal's replication framing depends on this |
| D11 | Local model and compute environment | open | Only if the tuning arm proceeds |
