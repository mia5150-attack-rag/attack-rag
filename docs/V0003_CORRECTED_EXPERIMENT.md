# v0003 corrected development experiment

Completed results: [pooled comparison](V0003_CORRECTED_RESULTS.md).
Review tasks and private artifact references: [Michael handoff](V0003_MICHAEL_REVIEW.md).

Preserve Michael\u2019s original `v0003.md`. The separate `v0003_corrected.md`
changes only its revoked T1070.001 example to T1685.005 with the canonical
parent/sub-technique name in the study-pinned ATT&CK catalogue (8543c5b).
No other prompt instructions change. This is not an adopted default.

Run 48 development questions under each of no-retrieval and dense RAG.
Keep Qwen revision, index, 3,000 evidence tokens, 512 output tokens, seed,
quantization, attention backend and scoring unchanged. No dense_dedup,
reranker, training, test captures or final freeze is included.

Compare with preserved v0001 and v0002 results, including precision/recall,
format errors, ID/name mismatches, gains AND regressions. The reference list
is task-specific guidance and may bias outputs toward its listed labels;
record this limitation. Verify private backups immediately after each arm.
