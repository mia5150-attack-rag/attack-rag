# Security-evidence richness experiment (exploratory)

Method `dense_security`, prompt `v0001`. Default stays dense/v0001.
Only reorder the same capture-scoped dense top-50 pool before the existing
3,000 Qwen-token packer. Index and text are unchanged. No dedup or expansion.

Generic structured-field features: non-placeholder command/script payload
(3 points), process actor+target+access detail (2), registry object+operation
(2), file target+actor (2), network endpoint+port+actor (1). Effective rank is
original rank minus min(8, twice total points), stable dense-order ties.
This is a bounded *credit*, not a maximum actual displacement guarantee.

Rationale: favor chunks carrying concrete operations and entity relations
over header-only/context-only chunks while retaining semantic rank influence.
Not an attack detector: legitimate commands and access also score. No bonus
for suspicious process names, capture IDs, gold technique IDs or candidate
names. No training. Constants selected before this experiment, not tuned per
question. Long payloads and benign process-access chunks can still dominate.

First compare all 48 development contexts with dense, recording added/lost
parts, feature scores and token budgets; verify candidate identity/scope and
determinism. Then run 48 RAG answers on Kaggle with v0001, Qwen revision,
seed, quantization, SDPA, 512 answer cap and scoring unchanged. Preserve dense
v0001 baseline, compare F1 gains AND regressions, mapping errors, abstentions
and human grounding. No need to regenerate no-RAG: ranking cannot affect it.

Private verified backup after generation/scoring, then combined comparisons.
No test capture inspection, automatic default change or Stage 2 freeze.
Cannot recover evidence absent from top-50; diversity and feature richness
are proxies, not proof of useful or malicious evidence.
