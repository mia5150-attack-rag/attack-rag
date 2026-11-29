# Corrected v0003: Michael's review handoff

Status: development experiment complete, **not an adopted prompt**.
Start with [pooled results](V0003_CORRECTED_RESULTS.md) and the
[experiment definition](V0003_CORRECTED_EXPERIMENT.md).

## What changed

Michael's original [v0003](../prompts/v0003.md) is preserved. The separate
[v0003_corrected](../prompts/v0003_corrected.md) changes exactly one example:
revoked T1070.001 becomes T1685.005, with the canonical parent/sub-technique
name in the pinned ATT&CK catalogue (8543c5b). All 30 example IDs were checked
as active, with matching names. All other prompt instructions are identical.

The run tests the combined example-guided prompt, not the benefit of that
single ID correction on its own.

## Run and artifacts

- Execution commit: `d1adc1a80d05b88852934fb6b0eb3c1c09f4e216`.
- [Kaggle saved version 5](https://www.kaggle.com/code/xindmia/attack-rag-dev-v0002-dedup?scriptVersionId=375534682).
  The notebook title still contains v0002; use the exact version above.
- 48 no-retrieval + 48 dense RAG answers, seven development captures only.
- Same pinned Qwen revision, seed, quantization, efficient SDPA, 3,000-token
  evidence budget, 512-token output cap, index and scoring. No dedup/reranker.
- Runtime 1,633.2 seconds, about 27 minutes 13 seconds; not a GPU quota receipt.
- Private Dataset: `xindmia/attack-rag-dev-v3-adeacfab/1`, 61 files downloaded
  and checksum-verified on Kaggle and again on Xin's Mac. No credentials or
  raw outputs are committed in this handoff.
- Dense v0001 baseline: `smichelhebert/attack-rag-dev-results-005e6056/1`.
  Dense v0002 comparison: `xindmia/attack-rag-dev-v2-c03d3625/1`.
- Dataset access for Michael has **not** been granted by this Git push.
  If access is missing, ask Xin for a separately approved private handoff.

## Findings to discuss

- RAG ID/name mismatch items: v1 15, v2 4, corrected v3 0. No-retrieval
  corrected v3 also has 0. This is a naming improvement, not proof of grounding.
- Single advisory RAG F1: v1 0.378, v2 0.235, corrected v3 0.291.
- LSASS advisory RAG F1: v1/v2 0.231, corrected v3 0.341.
- Corrected v3 no-retrieval LSASS advisory F1 is 0.586, higher than RAG 0.341;
  do not frame the prompt gains as evidence that retrieval improved.
- Corrected v3 RAG empty parses: 13 (v1 3, v2 8). They may be appropriate
  abstentions or missed techniques; review rather than assume.
- RAG versus v1: 6 query-level F1 gains, 11 losses, 31 ties. Versus v2:
  8 gains, 6 losses, 34 ties. Same ordered dense evidence in all 48 questions
  across prompts; recorded packages/LLM settings/seed and input hashes match.
- No cap hits. One mixed techniques+NONE remains in corrected v3 no-RAG;
  none occur in corrected v3 RAG. Formatting is not universally solved.

## Requested review (Michael)

Completed pooled evidence & bottleneck review: [V0003_DEDUP_GROUNDING_REVIEW.md](V0003_DEDUP_GROUNDING_REVIEW.md).

- [x] Confirm the one-line catalogue correction and the separate prompt name (`T1070.001` -> `T1685.005 | Disable or Modify Tools: Clear Windows Event Logs` in `prompts/v0003_corrected.md`; all 30 example pairs verified active in `mitre/cti 8543c5b`).
- [x] Compare v3/v1/v2 output and scored_rows files by (set, query_id), not
  file order. Prioritize RAG losses and all 13 empty RAG answers, but include
  gains and unchanged controls to avoid a regression-only assessment.
- [x] Inspect the actual selected evidence using evidence_chunk_ids and the
  accepted seven-capture index, not the whole capture as if Qwen had seen it (`20/48` complete top-50 dense omissions, `26/48` continuation/partial context, `2/48` strong command/target evidence packed under `dense_dedup`).
- [x] Distinguish supported technique, unsupported candidate guessing,
  ID/name mapping failure, insufficient retrieved evidence, and justified
  abstention. Preserve raw answers; record judgement in a separate review file (`docs/V0003_DEDUP_GROUNDING_REVIEW.md`).
- [x] Assess whether the example list biases outputs toward listed techniques (documented in `docs/V0003_DEDUP_GROUNDING_REVIEW.md` Sections 3 & 4).
- [x] Recommend whether to retain v1 or adopt a candidate, with rationale;
  record the team decision before final held-out evaluation. No automatic
  freeze or main-config change is part of this handoff.

LSASS represents one development capture; identical bootstrap endpoints do
not establish statistical significance. Broader development intervals include
zero for several comparisons. This is exploratory tuning, not held-out proof.
The separate v1 security-ranking retry is outside these completed results.
