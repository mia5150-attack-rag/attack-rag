# Corrected v0003 development results

Pooled development results for team review; raw artifacts remain private and unchanged. All model execution was on Kaggle.
96 new answers, seven development captures. No held-out evaluation or human sign-off.
Backup: xindmia/attack-rag-dev-v3-adeacfab/1; 61 files checksum-verified on Kaggle and the Mac.

## Scores

| Run | Group/use | Precision | Recall | F1 |
| --- | --- | ---: | ---: | ---: |
| v1-unguided | single advisory | 0.139 | 0.389 | 0.199 |
| v1-unguided | single proactive | 0.000 | 0.000 | 0.000 |
| v1-unguided | LSASS advisory | 0.833 | 0.190 | 0.306 |
| v1-unguided | LSASS proactive | 0.000 | 0.000 | 0.000 |
| v1-unguided | LSASS incident | 0.000 | 0.000 | 0.000 |
| v1-rag | single advisory | 0.296 | 0.611 | 0.378 |
| v1-rag | single proactive | 0.000 | 0.000 | 0.000 |
| v1-rag | LSASS advisory | 0.667 | 0.143 | 0.231 |
| v1-rag | LSASS proactive | 0.167 | 0.037 | 0.061 |
| v1-rag | LSASS incident | 0.000 | 0.000 | 0.000 |
| v2-rag | single advisory | 0.181 | 0.389 | 0.235 |
| v2-rag | single proactive | 0.000 | 0.000 | 0.000 |
| v2-rag | LSASS advisory | 0.667 | 0.143 | 0.231 |
| v2-rag | LSASS proactive | 0.000 | 0.000 | 0.000 |
| v2-rag | LSASS incident | 0.000 | 0.000 | 0.000 |
| v2-unguided | single advisory | 0.130 | 0.444 | 0.199 |
| v2-unguided | single proactive | 0.000 | 0.000 | 0.000 |
| v2-unguided | LSASS advisory | 1.000 | 0.143 | 0.250 |
| v2-unguided | LSASS proactive | 0.083 | 0.037 | 0.051 |
| v2-unguided | LSASS incident | 0.000 | 0.000 | 0.000 |
| v3-unguided | single advisory | 0.227 | 0.444 | 0.281 |
| v3-unguided | single proactive | 0.167 | 0.167 | 0.167 |
| v3-unguided | LSASS advisory | 0.905 | 0.476 | 0.586 |
| v3-unguided | LSASS proactive | 0.222 | 0.074 | 0.111 |
| v3-unguided | LSASS incident | 0.000 | 0.000 | 0.000 |
| v3-rag | single advisory | 0.236 | 0.444 | 0.291 |
| v3-rag | single proactive | 0.000 | 0.000 | 0.000 |
| v3-rag | LSASS advisory | 0.611 | 0.238 | 0.341 |
| v3-rag | LSASS proactive | 0.000 | 0.000 | 0.000 |
| v3-rag | LSASS incident | 0.167 | 0.019 | 0.033 |

## Format and mapping

| Run | Empty parses | Mixed NONE | Mismatched items | Cap hits |
| --- | ---: | ---: | ---: | ---: |
| v1-unguided | 4 | 1 | 6 | 0 |
| v1-rag | 3 | 1 | 15 | 0 |
| v2-rag | 8 | 2 | 4 | 0 |
| v2-unguided | 3 | 1 | 5 | 0 |
| v3-unguided | 3 | 1 | 0 | 0 |
| v3-rag | 13 | 0 | 0 | 0 |

## v3 vs v1 unguided

Same ordered evidence selections: 48/48. Same LLM configuration, seed and question/split hashes.
Recorded package differences: {}. Execution commits differ.

| Group/use | F1 difference [95% capture bootstrap] | Captures higher/equal/lower |
| --- | --- | --- |
| single advisory | +0.082 [-0.085, +0.263] | 3/1/2 |
| single proactive | +0.167 [+0.000, +0.500] | 1/5/0 |
| LSASS advisory | +0.281 [+0.281, +0.281] | 1/0/0 |
| LSASS proactive | +0.111 [+0.111, +0.111] | 1/0/0 |
| LSASS incident | +0.000 [+0.000, +0.000] | 0/1/0 |

Query gains/losses/ties: 14/5/29.

## v3 vs v2 unguided

Same ordered evidence selections: 48/48. Same LLM configuration, seed and question/split hashes.
Recorded package differences: {}. Execution commits differ.

| Group/use | F1 difference [95% capture bootstrap] | Captures higher/equal/lower |
| --- | --- | --- |
| single advisory | +0.082 [-0.006, +0.191] | 3/2/1 |
| single proactive | +0.167 [+0.000, +0.500] | 1/5/0 |
| LSASS advisory | +0.336 [+0.336, +0.336] | 1/0/0 |
| LSASS proactive | +0.060 [+0.060, +0.060] | 1/0/0 |
| LSASS incident | +0.000 [+0.000, +0.000] | 0/1/0 |

Query gains/losses/ties: 13/4/31.

## v3 vs v1 rag

Same ordered evidence selections: 48/48. Same LLM configuration, seed and question/split hashes.
Recorded package differences: {}. Execution commits differ.

| Group/use | F1 difference [95% capture bootstrap] | Captures higher/equal/lower |
| --- | --- | --- |
| single advisory | -0.087 [-0.257, +0.107] | 2/0/4 |
| single proactive | +0.000 [+0.000, +0.000] | 0/6/0 |
| LSASS advisory | +0.109 [+0.109, +0.109] | 1/0/0 |
| LSASS proactive | -0.061 [-0.061, -0.061] | 0/0/1 |
| LSASS incident | +0.033 [+0.033, +0.033] | 1/0/0 |

Query gains/losses/ties: 6/11/31.

## v3 vs v2 rag

Same ordered evidence selections: 48/48. Same LLM configuration, seed and question/split hashes.
Recorded package differences: {}. Execution commits differ.

| Group/use | F1 difference [95% capture bootstrap] | Captures higher/equal/lower |
| --- | --- | --- |
| single advisory | +0.056 [-0.194, +0.289] | 4/0/2 |
| single proactive | +0.000 [+0.000, +0.000] | 0/6/0 |
| LSASS advisory | +0.109 [+0.109, +0.109] | 1/0/0 |
| LSASS proactive | +0.000 [+0.000, +0.000] | 0/1/0 |
| LSASS incident | +0.033 [+0.033, +0.033] | 1/0/0 |

Query gains/losses/ties: 8/6/34.

## Interpretation limits

- LSASS has one development capture. Degenerate bootstrap intervals are not evidence of statistical certainty.
- F1 is label agreement, not a human grounding score. Empty parses may be appropriate abstentions or misses.
- Corrected v0003 adds task-specific examples, which can bias predictions toward listed labels.
- Same 3,000-token evidence budget; the longer prompt raises total input tokens. This is not a total-prompt-token-matched comparison.
- Exploratory development tuning; preserve all baselines and inspect gains AND regressions before adoption.
