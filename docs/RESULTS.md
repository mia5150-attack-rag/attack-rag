# Development experiments: consolidated results

Updated 29 November 2026. Seven development captures only; exploratory
comparisons, not held-out evidence or a configuration freeze. Higher F1 is
better. Each RAG condition contains 48 answers.

## Experiment coverage matrix

| Prompt | Dense | Dense + dedup | Security-content ranking | Field-aware hybrid + dedup (`hybrid_field_dedup`) |
| --- | --- | --- | --- | --- |
| v1 | Complete and verified | Complete and verified | Complete and verified | Not tested |
| v2 | Complete and verified | Complete and verified | Not tested | Not tested |
| Corrected v3 | Complete and verified | Complete and verified | Not tested | Complete and verified (`90e3b2d`) |

Version 8 completed successfully; its 63 backup files were downloaded and
checksum-verified on the Mac as well as on Kaggle. Both new arms contain
48 answers with reproduced parses and no output-cap hits.
"Not tested" is not a score of zero. Security-content ranking is a separate
experimental condition, not combined with dedup. Keep its negative finding
in the final comparison; do not omit it when selecting a preferred method.

## Measured RAG scores

| Prompt / retrieval | Single advisory F1 | Single proactive F1 | LSASS advisory F1 | LSASS proactive F1 | LSASS incident F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1 dense | 0.378 | 0.000 | 0.231 | 0.061 | 0.000 |
| v2 dense | 0.235 | 0.000 | 0.231 | 0.000 | 0.000 |
| v2 dense_dedup | 0.159 | 0.037 | 0.296 | 0.000 | 0.000 |
| corrected v3 dense | 0.291 | 0.000 | 0.341 | 0.000 | 0.033 |
| v1 dense_security | 0.322 | 0.000 | 0.231 | 0.061 | 0.000 |
| v1 dense_dedup | 0.248 | 0.037 | 0.167 | 0.056 | 0.000 |
| corrected v3 dense_dedup | 0.300 | 0.056 | 0.365 | 0.000 | 0.086 |
| **corrected v3 hybrid_field_dedup** | **0.602** | **0.250** | **0.570** | **0.162** | 0.000 |

## Completed dedup matrix findings

- v1 dedup versus v1 dense: 3 query-level F1 gains, 8 losses, 37 ties.
  Single advisory F1 falls 0.378 → 0.248; LSASS advisory falls 0.231 →
  0.167. Empty parses: 2; ID/name mismatch items: 19; cap hits: 0.
- v2 dedup versus v2 dense: 3 gains, 4 losses, 41 ties (previously reported).
- Corrected v3 dedup versus corrected v3 dense: 6 gains, 1 loss, 41 ties.
  Single advisory F1 rises slightly 0.291 → 0.300; LSASS advisory rises
  0.341 → 0.365; LSASS incident rises 0.033 → 0.086. Single proactive
  rises 0.000 → 0.056; LSASS proactive stays zero. Empty parses fall
  13 → 8; ID/name mismatch items remain zero; no cap hits.
- Thus dedup's effect depends on prompt version. Corrected v3 + dedup is
  promising relative to corrected v3 dense, but not an overall winner:
  original v1 dense remains higher on single advisory (0.378 versus 0.300).
  These are exploratory development measurements, not proof of significance,
  grounding, campaign generalization or a final configuration choice.

Private matrix Dataset: `xindmia/attack-rag-dev-matrix-46db9292/1`.
Execution commit `bfa768d8f1bfb33ca26263c3e885eacccbbfd8f7`, saved version 8,
script `375783550`, runtime 1,565.3 seconds (about 26 minutes 5 seconds).
Original backup download: `~/Downloads/archive-6`; all 63 files verified.

## Remaining issues: corrected v3 + dedup (Michael review)

AI-assisted output/scoring inspection, not human grounding sign-off. Across
48 answers: **3 perfect F1, 11 partial F1, 34 zero F1**. These are query-level
capture-label scores, not an independent event-level detection rate; questions
within a capture are correlated. Naming accuracy alone does not solve detection.

| Issue | Observed development example | Review needed |
| --- | --- | --- |
| Empty technique lists | 8/48 answers have empty parses, including NONE responses. | Check whether each is justified by insufficient selected evidence or a missed technique despite sufficient evidence. |
| Extra incorrect techniques | SDWIN-190518213907:a01 lists WMI, Thread Execution Hijacking and Disable or Modify System Firewall; precision 1/3, recall 1, F1 0.5. | Distinguish candidate guessing from genuinely supported additional behavior; do not equate capture labels with exhaustive event truth. |
| Incomplete campaign coverage | a9a5e353-d77c-4b07-b449-a3f08271d899:a01 matches 2 of 7 expected techniques; precision 1, recall 2/7, F1 0.444. | Were the other operations absent from packed context, or overlooked by Qwen? |
| Summary/list inconsistency | SDWIN-190518221344:a02 says no clear evidence of process injection, then lists two injection sub-techniques. | Review both the summary and list against the same selected chunks. This is stronger evidence of inconsistency than a benign-activity statement alone: legitimate activity can share an ATT&CK behavior. |
| Weak open-ended identification | Single proactive F1 is 0.056; LSASS proactive is 0.000. Outputs repeatedly select PowerShell or Process Discovery instead of matching expected labels. | Check actual operations and actor-target relationships, not executable names alone. A zero label score does not prove every observed behavior was fabricated. |
| Format not universally complete | a9a5e353-d77c-4b07-b449-a3f08271d899:i11 emits a bare T1047 without its name. | Zero scored ID/name mismatches does not mean every answer meets the requested ID-plus-name layout. Preserve raw output and record separately. |

### Michael's priority checklist

Completed pooled evidence and bottleneck review: [V0003_DEDUP_GROUNDING_REVIEW.md](V0003_DEDUP_GROUNDING_REVIEW.md) (2026-11-29, Michael).

1. Review all eight empty parses, the examples above, and the one F1
   regression against corrected-v3 dense; include gains and unchanged
   controls so the review is not selected only for failures. *(Done: see `docs/V0003_DEDUP_GROUNDING_REVIEW.md` Sections 2–3; full raw `v3-rag-dedup` output inspection will be appended once private Dataset `xindmia/attack-rag-dev-matrix-46db9292/1` is shared on Kaggle.)*
2. Open original outputs.jsonl, scored_rows.jsonl and manifest.json under
   evaluation/v3-rag-dedup in private Dataset
   `xindmia/attack-rag-dev-matrix-46db9292/1`. Match by (set, query_id).
3. Resolve evidence_chunk_ids against the accepted development index.
   Judge only the chunks Qwen actually received first; use the full capture
   separately to investigate what retrieval missed, not as if it were input.
4. Record independently: label agreement; evidence sufficiency; whether the
   predicted behavior is supported; summary/list consistency; format. Mark
   uncertain cases explicitly. Do not manually change answers or scoring.
5. Classify likely bottleneck as retrieval omission, incomplete event context,
   interpretation/mapping, evaluation-label coverage, or unresolved. This
   classification guides our next experiment; it is not established by F1 alone.

Raw answers and event text remain private. This Git push does not grant
Dataset access; request a separately approved private handoff if needed.
No prompt adoption, final freeze or held-out evaluation is implied.

## Security-content ranking: completed, not recommended for adoption

The v1 `dense_security` heuristic promotes structured command/script payloads
and actor–target operations within the same dense top-50 pool. It does not
classify maliciousness, use technique labels, expand retrieval or re-index.

- 48 answers completed; all 40 backup files verified on Kaggle and on the Mac.
- Compared with v1 dense: **0 F1 gains, 1 loss, 47 ties**.
- Single advisory F1 falls 0.378 → 0.322. Other category F1 scores tie.
- Packed evidence order/selection changes for 10/48 questions. Preflight
  finds 3 added and 3 lost chunk occurrences; other changes are order only.
- ID/name mismatch items rise 15 → 16; empty parses stay 3; mixed NONE
  stays 1. No answers hit the output cap.
- The loss is `SDWIN-191027223020:a03`, F1 1.000 → 0.000: v1 dense predicts
  InstallUtil; security ranking predicts Portable Executable Injection even
  while its summary describes InstallUtil. This demonstrates a wrong output
  label, not proof that all relevant evidence disappeared.
- Single advisory F1 difference: -0.056, 95% capture-bootstrap interval
  [-0.167, 0.000]. Do not claim a statistically established general decline.

Conclusion: preserve the negative result and original dense baseline. This
specific heuristic did not help on development; it does not establish that
every security-aware reranker would fail. Do not silently tune its constants
on this loss or combine it with dedup and claim an isolated improvement.

## Prompt findings

Corrected v3 eliminates scored ID/name mismatches, but has mixed detection
accuracy and more empty RAG lists. No-RAG also improves with v3: prompt gains
are not evidence of a retrieval gain. Human evidence support remains a
separate review requirement. LSASS represents one capture; its degenerate
bootstrap intervals do not establish significance or generalization.

## Recommended next steps (proposed, not yet executed)

1. **Close the current matrix — completed.** Version 8 and both new arms are
   verified, scores and paired gains/losses are recorded above. Preserve all
   runs; do not repeat completed generation unnecessarily.
2. **Review grounding with Michael.** Prioritize regressions and empty
   answers, with gains and unchanged controls included. Distinguish missing
   evidence, interpretation failure and ATT&CK mapping errors. Define a small
   development-only reference-evidence checklist before new tuning; it is not
   exhaustive retrieval gold or a new held-out benchmark.
3. **Audit previous retrieval experiments before implementing more.** Hybrid
   keyword/vector and parent/sibling approaches were already explored. Reuse
   their code, configurations and findings; specify exactly what a new
   variant changes so it is not presented as a first attempt or duplicate run.
4. **Test broader, field-aware hybrid candidates without Qwen first.** Combine
   dense candidates with lexical matches on command/script and actor–target
   fields, using a documented deterministic fusion method. Keep capture scope
   and the final 3,000-token budget fixed. Record the larger candidate-pool
   size as an intentional change. Measure reference evidence added AND lost,
   runtime and context size on all 48 questions. No gold technique IDs,
   per-question hardcoding or held-out evidence may drive ranking.
5. **Test evidence-unit expansion separately if justified.** If hits contain
   only continuation parts, retrieve command-bearing parent/sibling context
   with stable event references. Compare against the prior expansion work;
   measure evidence displaced by the same token budget. Do not automatically
   combine expansion, hybrid retrieval and another prompt in one experiment.
6. **Run Qwen only for a justified retrieval candidate.** Predeclare a fixed
   prompt/reference condition and keep model, budget, answer cap and scoring
   unchanged. Use all development questions, paired gains/losses, precision,
   recall, F1, format errors, human grounding and verified private backups.
   No evidence gain means reconsider the candidate before paying for a full
   generation experiment; proxy gains alone do not establish answer gains.
7. **Optional separate prompt experiment.** If mapping/interpretation remains
   the bottleneck, test behavior-and-evidence identification followed by
   ATT&CK mapping. Treat this as a new method; record any extra calls, tokens
   and latency rather than presenting it as compute-matched by default.
8. **Review and freeze with the team.** Set a stopping point to limit repeated
   development tuning, document all negative results and compute use, choose
   the final settings, then perform the held-out evaluation without further
   test-driven adjustments. These recommendations do not authorize that run.

Immediate priority: review the now-completed matrix with Michael. The recommended
next retrieval experiment is a clearly differentiated field-aware hybrid
candidate variant, after checking what earlier hybrid experiments already
established. No new experiment was launched by this documentation update.

## Detailed reports and pending work

- v2 and dedup: private diagnostic report available from Xin
- [Corrected v3](V0003_CORRECTED_RESULTS.md)
- Security-content ranking: pooled findings above; private diagnostic report available from Xin
- Prior evidence/answer review: private review packet available from Xin
- [Completed six-cell run](https://www.kaggle.com/code/xindmia/attack-rag-dev-v0002-dedup?scriptVersionId=375783550)

Version 8 completed the missing v1/v3 dedup arms; results above are verified.
Security ranking remains a separate
comparison, not a third prompt or a dedup combination.

## Step 4 & Step 6 execution: `v0003_corrected` + `hybrid_field_dedup` on Kaggle T4 (2026-11-29, Michael)

Following Steps 2, 4, 5, and 6 above (and the 48-question CPU preflight documented in Section 5 of [V0003_DEDUP_GROUNDING_REVIEW.md](V0003_DEDUP_GROUNDING_REVIEW.md)), `retrieval.method=hybrid_field_dedup` was executed on Kaggle T4 (`CUDA_VISIBLE_DEVICES=0`, `torch==2.10.0+cu128`, `torchcodec==0.10.0`) at clean commit `90e3b2d5645f590db92c1b497872746f9d392e50` (`git_dirty: false`) against the accepted D36 development index (`34e71f6f168516b1`, `2,174` verified files) alongside a paired `v0003_corrected` no-retrieval (`unguided`) run:

- **Runs & Runtime:**
  - `20261129-213625_rag-dev` (`v0003_corrected` + `hybrid_field_dedup`): `48/48` answers, `434.3 s` (`9.0 s/answer`), `192,560` tokens in (`4,012/answer`), `3,077` tokens out (`64/answer`), longest answer `117` tokens, `0` answers at the `512` cap.
  - `20261129-214602_unguided-dev` (`v0003_corrected`): `48/48` answers, `441.5 s` (`9.2 s/answer`), `194,680` tokens in (`4,056/answer`), `2,613` tokens out (`54/answer`), longest answer `124` tokens, `0` answers at the `512` cap.
- **Headline & Secondary Scores (`20261129-213625_rag-dev` vs. `20261129-214602_unguided-dev`):**
  - **Single `advisory` (6 captures, 18 queries):**
    - Sub-technique F1: **`0.602` `[0.426, 0.796]`** (Precision `0.528`, Recall `0.778`, vs. `0.281` in `v3 unguided`, `0.300` in `v3 dense_dedup`, `0.378` in `v1 dense`, and `0.470` in the `D18` Keyword Baseline).
    - Paired difference (`RAG minus Unguided`): **`+0.320` `[+0.111, +0.561]`** — **RAG higher on 5 of 6 captures, equal on 1, lower on 0** (95% capture-bootstrap interval excludes zero).
    - Parent-technique F1 (`D2`): **`0.722` `[0.546, 0.889]`** vs. `0.346` in `v3 unguided` — paired difference **`+0.376` `[+0.204, +0.583]`**, **RAG higher on all 6 of 6 captures (`6 higher, 0 equal, 0 lower`)**.
    - By candidate position (`D30`): **`0.817`** when true candidate listed first (`7` queries), **`0.546`** when listed later (`11` queries).
    - Label-shuffle control (`D15`, 200 permutations): observed `0.602` vs. shuffled mean `0.135` (**$p = 0.005$**).
    - Without name-specific captures (`D22`, 5 captures): rises to **`0.633` `[0.422, 0.844]`**.
  - **Single `proactive` (6 captures, 18 queries):**
    - Sub-technique F1: **`0.250` `[0.028, 0.500]`** (Precision `0.241`, Recall `0.278`, vs. `0.167` in `v3 unguided`, `0.056` in `v3 dense_dedup`, `0.000` in `v1/v2/v3 dense`, and `0.170` in the `D18` Keyword Baseline).
    - Paired difference (`RAG minus Unguided`): **`+0.083` `[-0.139, +0.333]`** (`2 higher, 3 equal, 1 lower`).
    - Label-shuffle control (`D15`): observed `0.250` vs. shuffled mean `0.090` ($p = 0.055$).
    - Without name-specific captures (`D22`, 5 captures): rises to **`0.300` `[0.033, 0.567]`**.
  - **LSASS campaign (1 capture, 12 queries — descriptive):**
    - `LSASS advisory`: **`0.570`** (Precision **`0.933`**, Recall `0.429`, up from `0.365` in `v3 dense_dedup` and `0.341` in `v3 dense`).
    - `LSASS proactive`: **`0.162`** sub-technique / **`0.210`** parent-technique / **`0.181`** expanded key (up from `0.000` in `v3 dense_dedup`, `v3 dense`, and `v2 dense`).
    - `LSASS incident`: `0.000` (see Section 5 of `docs/V0003_DEDUP_GROUNDING_REVIEW.md`: the model's `Summary:` on `i07..i12` accurately describes `pedro.gustavo` / PID `1988` executing a payload from a download directory and running WMI/PowerShell commands, but maps user execution of a downloaded binary to `T1218.001`/`T1218.005` from the `v0003_corrected.md` example list because `T1204.002` is not in the 30-example table).
- **Query-Level Hit Distribution & Format Hygiene Across All 48 Queries:**
  - **`10 / 48` perfect F1 (`= 1.000`), `14 / 48` partial F1 (`0 < F1 < 1`), `24 / 48` zero F1 (`24 / 48 = 50.0%` non-zero F1**, up from `14 / 48` in `v3 dense_dedup` and `10 / 48` in `v3 dense`).
  - Empty `NONE` parses reduced to **`2 / 48`** (`0/18` Single `advisory`, `2/18` Single `proactive`, `0/12` LSASS); D8 ID/name mismatches: **`0`** on all `advisory` and `LSASS proactive` queries (`2` total across 48 answers: `1` in Single `proactive`, `1` in LSASS `incident`).
