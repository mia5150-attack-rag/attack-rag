# Handoff

Updated at the end of each working session, newest entry first. Two levels:

- **Team:** where the three of us are against `docs/WORKPLAN.md`, team-level next steps with owners, status per member.
- **Individual working logs:** where each person's own sessions stopped and what is open for them. Add your own
  section if useful. Michel's log includes work done with an AI assistant, as recorded in `docs/AI_USE.md`.

Decisions go in `docs/DECISIONS.md`. Dates and scope live in `docs/WORKPLAN.md`.

Team: Michel Hebert, Michael James Russell Fowler, Xin Deng.

---

## Team

### Final report version and repository tag (2026-12-11, Michel, with an AI assistant)

The team met on 11 Dec to finalize. This entry closes the project record; the tag `final-report`, which report
Appendix C cites, is on the commit that adds this entry.

- **Comment reviews by the authors, done.** Michael recorded how the keyword-search weights in `pipeline/rag.py`
  were chosen: in one pass, as ordered priority tiers, with no per-weight search or ablation (`2e0e8e4`). Xin
  resolved her two "Author to confirm:" notes and corrected the openings of her Kaggle scripts (`550ca47`). Both
  commits change comments and docstrings only (`scripts/check_comments_only.py`: 0 code differences; 313 tests
  pass, 8 skipped). This completes item 30. Two leftovers were tidied in the commit of this entry: a sentence in
  the opening of `scripts/validate_test_index_integrity.py` and a stale line in `docs/GLOSSARY.md` section 6.
- **Report.** The LaTeX version of 6 Dec was rebuilt on 11 Dec with two changes and no others, confirmed by a
  text comparison of the two PDFs: the opening of Section 4.2 now reads "Combined retrieval improves on
  no-retrieval in both single-technique use cases, while vector search alone does not (Table 1; Section 4.3)",
  and Appendix B now names Gemini as the AI assistant Michael used. The body still ends on page 6. The report
  files are kept outside the repository.
- **Decided at the meeting (reported by Michel).** The AI-tools paragraph and the page count are final. One
  question raised on 10 Dec is left as it is: the cue terms of the keyword search are matched as substrings, so an
  event-ID cue such as `eventid: 8` could also match a longer event ID. This was not checked against the data.
  The code was frozen before the test run (D5) and stays unchanged, and the report does not discuss it.
- **Code is as frozen.** `python scripts/check_comments_only.py --base 4751495` compares every Python file with the
  Stage 2 freeze commit: 25 files changed, 0 with code differences. Everything committed since the test run is
  comments, docstrings or documentation.
- **Submitted.** Michel submitted the final report on Fri 11 Dec 2026. The tag `final-report` is on `b23173f`; this
  line was added afterwards, in a later commit that changes nothing else.

#### Member status at close

- **Michel:** comment passes of 19 Nov and 10 Dec, report drafting and the LaTeX version, this entry and the tag.
- **Michael:** test run of 30 Nov, Stage 2 scores and hand review, weights rationale (11 Dec).
- **Xin:** index builds, Chroma shortfall diagnosis (1 Dec), author review of comments and script openings (11 Dec).

### Code comments aligned with the final report (2026-12-10, Michel, with an AI assistant)

- Comments and docstrings only; `scripts/check_comments_only.py` reports 0 code differences, 313 tests pass
  (8 skipped), as before. Commits `3e505c1` and `5945b5d`.
- Code written after the 19 Nov pass now has the treatment: `pipeline/rag.py`, `llm/efficient_attention.py`,
  `scripts/run_eval.py`; openings added to seven scripts and seven test files. Report section and table numbers
  updated to the final report. Details: `docs/GLOSSARY.md` section 6.
- Not touched: the six index-identity files and `ingest/clean.py` (hashed in `configs/index_freeze.json`).
- Report submission moved to Fri 11 Dec (reported by Michel). Team meets 11 Dec to finalize.
- Open at the time (all closed on 11 Dec, see the entry above): tag `final-report` (cited in Appendix C, not yet created); Xin's two "Author to confirm" notes and her
  script headers; Michael to confirm or note the rationale for the keyword-search weights.

### Search diagnostic status for report limitations (2026-12-01 — Xin, AI-assisted)

- **Development shortfall confirmed:** five of 48 development questions returned
  only 36 raw Chroma candidates at requested k=50, although their capture held
  388 parts. This was measured before deduplication/token-budget packing and
  reproduced on Kaggle (version `375804985`, Chroma 1.5.9). Raising search effort
  to ef_search 10,000 did not remove it. Root cause remains unresolved; do not
  attribute it to embeddings, corruption or a specific Chroma bug as established.
- **Rebuild experiment finished:** after preserving failed attempts and fixing
  the diagnostic's byte-exact vector-copy check and unbounded database reads,
  CPU-only Kaggle version `375935284` at `d519528` completed. All 276,228 parts
  across seven development captures passed exact ID/text/metadata and bounded
  vector checks; all 48 questions returned k=5/10/20/50 as requested. Exact-top-50
  ID overlap improved on 28 questions, worsened on 12 and tied on eight (mean
  18.1 -> 28.1/50). Duplicate-vector ties can affect ID overlap. Thus a fresh
  graph removed the count shortfall but was not established as a consistently
  better retriever or adopted. No Qwen rerun or accepted-index replacement.
  Private backup `xindmia/attack-rag-dev-diag-b3c65a05/1`: all 25 file hashes
  independently verified after download. Full experiment history/code remains
  on `experiment/security-evidence-ranking`.

### Stage 2 held-out test evaluation completed (2026-11-30 — Michael)

- **Stage 2 freeze & single held-out test run (`D5`, `D6`, `D12`, `D16`, `D20`, `D38`, `D40`):**
  - Frozen configuration at clean commit `4751495136999cd63e40886cfe316c3dbf63d7c8` (`git_dirty: false`): `prompt.version=v0003_corrected`, `retrieval.context_token_budget=3000`, `llm.max_tokens=512`, `llm.attention_backend=efficient_sdpa`, `PyTorch 2.10.0+cu128` + CPU `torchcodec==0.10.0`, against the verified 59-capture Stage 1 test index (`fa10450efb3ce959`, `1,889,365` parts across `59` captures / `698,692` events; all `14,898` SHA-256 hashes verified).
  - Executed all **466 held-out test questions** (`390` `v0002` main set + `76` `check_v1` hand-written check set) across all three conditions (**`1,398` answers total**, `3h 58m` total T4 generation time):
    1. `20261130-195430_rag-test` (`retrieval.method=hybrid_field_dedup` — primary RAG): `5,072.8 s` (`10.9 s/ans`), `0 / 466` at `512` cap (max `441`).
    2. `20261130-212140_rag-test` (`retrieval.method=dense_dedup` — `D16` pure-vector ablation): `4,376.5 s` (`9.4 s/ans`), `0 / 466` at `512` cap (max `479`).
    3. `20261130-223620_unguided-test` (`unguided` — `D12` no-retrieval baseline): `4,864.6 s` (`10.4 s/ans`), `1 / 466` at `512` cap.
- **Headline Held-Out Test Results (`v0002`, 59 test captures — full tables in `docs/RESULTS.md`):**
  - **Single `advisory` (`53` captures):** `unguided` `0.269 [0.203, 0.340]`, `dense_dedup` `0.305 [0.233, 0.376]`, **`hybrid_field_dedup` `0.438 [0.351, 0.523]`** (Parent-level **`0.522 [0.441, 0.594]`**; `D18` Keyword `0.450 [0.42, 0.47]`). Paired `hybrid_field_dedup - unguided` = **`+0.168 [+0.091, +0.244]`** (`33H/8E/12L`; Parent **`+0.179 [+0.098, +0.257]`**). `D16` ablation `hybrid_field_dedup - dense_dedup` = **`+0.132 [+0.051, +0.210]`** (`32H/8E/13L`).
  - **Single `proactive` (`53` captures):** `unguided` `0.044 [0.006, 0.088]` (label-shuffle $p=0.134$, n.s.), `dense_dedup` `0.080 [0.031, 0.136]`, **`hybrid_field_dedup` `0.174 [0.092, 0.266]`** (Parent-level **`0.190`**, label-shuffle **$p=0.005$**, surpassing `D18` Keyword `0.100` [$p=0.075$, n.s.] by `+74%`, and by `+113%` [`0.149` vs. `0.070`] without name-specific captures under `D22`). Paired `hybrid_field_dedup - unguided` = **`+0.130 [+0.048, +0.221]`** (`13H/37E/3L`; Expanded-key **`+0.114 [+0.057, +0.177]`**, `24H/25E/4L`).
  - **LSASS campaigns (`6` captures):** `hybrid_field_dedup` scores `0.351` (`P=0.667`, beating `dense_dedup` `0.205` by **`+0.146 [+0.080, +0.214]`** on **all `6/6` campaigns**) / `0.048` (`+0.030 [+0.009, +0.052]` over `dense_dedup`) / **`0.049`** (`+0.034 [+0.020, +0.044]` over `unguided`, `5H/1E/0L`, and `+0.039 [+0.018, +0.059]` over `dense_dedup`, `5H/1E/0L`).
  - **Check set (`check_v1`, `D33`, 76 human queries):** Preserves the exact system ordering (`unguided` `0.213` -> `dense_dedup` `0.242` -> **`hybrid_field_dedup` `0.351`**, Parent `0.435`, on Single `advisory`; open-ended `0.000/0.000/0.000` in `unguided` vs. `0.051 [0.079 exp] / 0.112 / 0.066` in `hybrid_field_dedup`).
  - **Paired 10-question held-out test hand review (`D15`, `seed=5150`, `30` answers across `9` test captures: `5` `check_v1` + `5` `v0002`, `2` `advisory` / `6` `proactive` / `2` `incident`):** Completed by Michael (pooled table in `docs/RESULTS.md`; raw CSVs kept private outside Git). Zero answers (`0 / 30`) show pretraining capture memorization without prompt evidence; primary attack-action packing in the `3,000`-token window rises from `0 / 10` (`unguided`) and `0 / 10` (`dense_dedup`) to **`10 / 10` (`100%`)** in `hybrid_field_dedup`; positive attack grounding (`yes` + `partial` excluding `NONE`) rises from **`0 / 10`** in `unguided` (`1 yes [NONE] / 0 partial / 9 no`) and **`0 / 10`** in `dense_dedup` (`3 yes [all NONE] / 0 partial / 7 no`) to **`4 / 10`** in `hybrid_field_dedup` (`1 yes / 3 partial / 6 no`), with the remaining `6 / 10` errors traced to 4-bit 7B misclassifying subtle LOLBin/WMI/`IPC$` telemetry as routine admin activity when no candidate descriptions are provided.
- **Next (Report & Presentation):** With the single frozen test run and `D15` test hand review complete, the `D6` pre-test blinding gate is lifted; pooled `scores.json`, `manifest.json`, `comparison_*.json`, the 20 generated NeurIPS `.tex` report tables (`report_test_hybrid_field_dedup/` and `report_test_dense_dedup/`), and the 1-page summary PDF (`MIA5150_Stage2_Test_Results_Nov30.pdf`) are committed under `docs/stage2_test_pooled/` for Michel (`make_report_assets.py` figure + report drafting).

### Update (2026-11-29, Grounding & retrieval-bottleneck review of completed `v1`/`v2`/`v0003_corrected` + `dense_dedup` dev matrix — Michael)

- Merged `origin/experiment/v3-catalogue-correction` (`0272286`, containing Xin's completed 7-arm RAG + 3-arm no-retrieval development matrix in `docs/RESULTS.md`, `docs/V0003_CORRECTED_RESULTS.md`, `docs/V0003_MICHAEL_REVIEW.md`, and `prompts/v0003_corrected.md`) and completed the pooled 48-question evidence and bottleneck review in `docs/V0003_DEDUP_GROUNDING_REVIEW.md` (D6-safe):
  - **Catalogue correction confirmed:** Verified `prompts/v0003_corrected.md` (`T1070.001` -> active `T1685.005 | Disable or Modify Tools: Clear Windows Event Logs` in `mitre/cti 8543c5b`). Across all three `v0003_corrected` runs (`v3-unguided`, `v3-rag-dense`, `v3-rag-dense_dedup`), scored ID/name mismatches dropped from `15–19` (`v1`) and `4–5` (`v2`) to **`0`**.
  - **48-question retrieval-context audit (`dense` vs. `dense_dedup` vs. full top-50 dense pool):**
    - **`20 of 48` queries (`41.7%`) are complete top-50 dense retrieval omissions** (`0/50` hits in Chroma's top-50 pool contain any indicator of the capture's attack activity; 100% routine background noise). Under `v0002` and `v0003_corrected`, outputting `NONE` on these routine contexts is a justified abstention (`13` empty parses in `v3-rag-dense`, reduced to `8` in `v3-rag-dense_dedup` as `dense_dedup` promoted unique chunks from Ranks 13–50 and produced **6 query-level F1 gains against 1 loss** over `v3-rag-dense`).
    - **`26 of 48` queries (`54.2%`) provide partial/continuation-only context** (`:part:002`–`:part:006` or secondary handle/DLL events naming an entity/process without `:part:001` command/script payloads).
    - **`2 of 48` queries (`4.2%`) pack explicit command/target attack chunks** under `dense_dedup` (up from `1/48` under `dense`, after `dense_dedup` promoted `Sysmon:1` command-line execution from Rank 39 to Position 8).
  - **Case-by-case bottleneck classifications for the examples flagged in `docs/RESULTS.md`:**
    - `a9a5e353:a01` (`2 of 7` campaign techniques matched): **100% retrieval candidate omission** (all 50 top-50 hits are `Sysmon:10` `svchost.exe :part:003` chunks with only 4 distinct bodies; none of the 7 attack operations is in the top-50 pool).
    - `SDWIN-190518213907:a01` (extra candidates) & `SDWIN-190518221344:a02` (summary-vs-list inconsistency): **Retrieval omission of primary launch/injection event + candidate-guessing fallback**.
    - `a9a5e353:i11` (alert on `process ID 1988`): **Dense embedding miss on exact numeric PID `1988`** (all 50 top hits are `Security:4656` `CompatTelRunner.exe` events).
  - **Recommendations recorded in `docs/V0003_DEDUP_GROUNDING_REVIEW.md`:** Supports Xin's proposed Step 4 (field-aware hybrid lexical + dense candidate generation over command/script/PID/actor-target fields, tested without Qwen first) and Step 5 (`:part:001` parent-context inclusion when only continuation parts are retrieved) before freezing Stage 2.
  - **Step 4 & Step 5 local CPU evaluation + opt-in `retrieval.method=hybrid_field_dedup` implementation (`src/attack_rag/pipeline/rag.py`, `scripts/run_eval.py`, `tests/test_rag_pipeline.py`):**
    - Tested Step 5 (`:part:001` parent attachment on Chroma's existing top-50 pool) across all 48 development questions: `96.6%` (`727/752`) of the `:part:002+` continuation chunks in Chroma's top-50 pool belong to routine background `Sysmon:10` (`svchost.exe`), `PowerShell:4103`, or `Security:4656` (`CompatTelRunner.exe`) events, so attaching `:part:001` to existing top-50 hits leaves primary attack command/target packing at `9/48` (`18.8%`, vs. `7/48` [`14.6%`] in `dense`).
    - Implemented opt-in `retrieval.method=hybrid_field_dedup` (`_CaptureFieldIndex` and `_hybrid_field_dedup` in `src/attack_rag/pipeline/rag.py`, wired in `scripts/run_eval.py`, touching zero held index files under D39 and requiring no re-indexing). It ranks up to `14` distinct-action whole cleaned events from the capture (`extract_action_summary` over 17 Windows action fields) using field-weighted lexical IDF, within-capture structural rarity on state-changing EventIDs (`8, 25, 7045, 4697, 1102`, `1, 4688, 5145`, and rare `10, 7`), public ATT&CK Windows telemetry clues (`TECHNIQUE_CLUES`, triggered only when a query names `T####` candidates), and exact PID/hex (`1988 -> 0x7c4`), account (`pedro.gustavo -> pgustavo`), and `:MM:SS` timestamp anchor matching, then fuses those candidates ahead of `dedup_retrieved_chunks` before `pack_to_budget`.
    - Across all 48 development questions (`100,090` events), `hybrid_field_dedup` raises primary attack command/target evidence packed into the `3,000`-token window from **`7/48` (`14.6%`, `dense`) and `9/48` (`18.8%`, `dense_dedup`) to `33/48` (`68.8%`, lexical + rarity + dedup) and `47/48` (`97.9%`, with public ATT&CK technique-clue expansion & exact anchor matching: `21/21 = 100%` `advisory`, `20/21 = 95.2%` `proactive`, `6/6 = 100%` `incident`)**.
  - **Kaggle T4 GPU execution of `v0003_corrected` + `hybrid_field_dedup` (`20261129-213625_rag-dev` vs. `20261129-214602_unguided-dev` at commit `90e3b2d`, `git_dirty: false`):**
    - Executed all 48 development questions in both arms (`96` answers total) against the restored D36 development index (`34e71f6f168516b1`, `2,174` verified files) with `torch==2.10.0+cu128` and `torchcodec==0.10.0`. Runtime: `434.3 s` (`9.0 s/answer`, max `117` output tokens, `0` at `512` cap) for `rag-dev` and `441.5 s` (`9.2 s/answer`, max `124` output tokens, `0` at `512` cap) for `unguided-dev`.
    - **Single `advisory` (6 captures, 18 queries):** Sub-technique F1 jumped from `0.300` (`v3 dense_dedup`) and `0.378` (`v1 dense`) to **`0.602` `[0.426, 0.796]`** (Precision `0.528`, Recall `0.778`), surpassing both No-Retrieval (`0.281`) and the `D18` Keyword Baseline (`0.470`). Paired difference `RAG minus Unguided` = **`+0.320` `[+0.111, +0.561]`** (**RAG higher on 5 of 6 captures, equal on 1, lower on 0**; 95% bootstrap CI excludes zero). Parent-technique F1 (`D2`) = **`0.722` `[0.546, 0.889]`** vs. `0.346` in `unguided` (paired difference **`+0.376` `[+0.204, +0.583]`**, **RAG higher on all 6 of 6 captures**). Label-shuffle control (`D15`): observed `0.602` vs. shuffled `0.135` (**$p = 0.005$**). Without name-specific captures (`D22`): **`0.633` `[0.422, 0.844]`**.
    - **Single `proactive` (6 captures, 18 queries):** Sub-technique F1 jumped from `0.056` (`v3 dense_dedup`) and `0.000` (`v1/v2/v3 dense`) to **`0.250` `[0.028, 0.500]`** (Precision `0.241`, Recall `0.278`), surpassing both No-Retrieval (`0.167`, paired difference **`+0.083`**) and the `D18` Keyword Baseline (`0.170`). Without name-specific captures (`D22`): **`0.300` `[0.033, 0.567]`**; label-shuffle $p = 0.055$.
    - **LSASS campaign (1 capture, 12 queries):** `LSASS advisory` jumped from `0.365` (`v3 dense_dedup`) to **`0.570`** (Precision **`0.933`**, Recall `0.429`); `LSASS proactive` jumped from `0.000` (`v3 dense_dedup`) to **`0.162`** sub-technique / **`0.210`** parent-technique / **`0.181`** expanded key; `LSASS incident` = `0.000`.
    - **Query-level hit rate & format hygiene:** **`10 / 48` perfect F1 (`= 1.000`), `14 / 48` partial F1, `24 / 48` (`50.0%`) non-zero F1** (up from `14 / 48` in `v3 dense_dedup` and `10 / 48` in `v3 dense`); empty `NONE` parses dropped from `13 -> 8 -> 2`; D8 ID/name mismatches: `0` on `advisory` (`2` total across 48 queries).
  - **Pre-freeze `TECHNIQUE_CLUES` alignment to pre-split `docs/technique_search_patterns.csv` (`01f6567`):** Following the `90e3b2d` Kaggle run above, aligned `TECHNIQUE_CLUES` and `_STRUCTURAL_TOOL_TOKENS` in `src/attack_rag/pipeline/rag.py` directly to all 29 exact sub-technique/technique rows of the pre-split `docs/technique_search_patterns.csv` table (plus `T1059.001` and `T1685.005`, matching exact sub-technique ID `T####.###` before parent `T####` fallback, enforced by unit test `test_technique_clues_cover_all_committed_search_patterns_and_distinguish_subtechniques` in `tests/test_rag_pipeline.py`) so unseen test-split sub-techniques (`T1686`, `T1105`, `T1041`, `T1003.002/.003/.006`, `T1021.003`, `T1218.001/.002/.003/.005/.010`) have uniform pre-split telemetry coverage; 48-question dev evidence recall remains `47/48` (`97.9%`). (Per `D20`, if `hybrid_field_dedup` is frozen for Stage 2, run a 6-minute dev check at the frozen commit SHA before `--split test`.)

### Update (2026-11-26, 96-answer development format review & paired 10-per-condition hand review — Michael)

- **Full 96-answer format review (`20261125-100540_unguided-dev` and `20261125-100840_rag-dev`, 48 `v0002` development questions per arm, `3,000` token budget, `512` token cap, `efficient_sdpa`):**
  - **Layout and parser consistency:** **96 of 96 answers (48 of 48 per arm)** follow the `prompts/v0001.md` `Summary:` + `Techniques:` layout without technique IDs in `Summary:`, and **96 of 96** re-parse identically via `parse_answer_items`. **0 of 96** hit the `512`-token output cap (longest: `124` tokens in no-retrieval, `102` in RAG).
  - **Standalone `NONE` vs. mixed `Techniques + NONE`:** Standalone `NONE` appears in **4 of 48** no-retrieval answers and **3 of 48** RAG answers (all on `advisory` queries). Mixed `T#### | Name` plus a trailing `NONE` occurs in only **2 of 96 answers (2.1%)** — **1 of 48** in no-retrieval (`proactive`) and **1 of 48** in RAG (`advisory`). In both cases, `parse_answer_items` keeps the technique pairs and ignores the trailing `NONE`.
  - **Summary vs. list tension:** In **10 of 96 answers** (**7 of 48** no-retrieval, **3 of 48** RAG), the `Summary:` line states that there is no clear evidence or indication of malicious activity in the provided log chunks, yet the model still lists one or more `T#### | Name` lines under `Techniques:` instead of `NONE`.
  - **Root causes of `0.00` on open-ended (`proactive` and `incident`) queries:**
    1. *Open-ended ID/name generation without a candidate list:* On `advisory` queries, the prompt supplies valid `(ID, Name)` pairs and Qwen copies them with `0` ID/name mismatches. On open-ended queries (`proactive` and `incident`), 4-bit Qwen2.5-7B frequently invents non-ATT&CK names (e.g., `"Process Creation"`, `"Registry Transplantation"`, `"Privilege Escalation"`, `"Lateral Movement"`) paired with a small set of recurring valid IDs (`T1030`, `T1071`, `T1078`, `T1210`) or mismatches valid names with wrong IDs (`13 of 39` kept items in RAG single proactive).
    2. *Generic query retrieval packing:* On broad `proactive` queries, dense MiniLM search frequently packs repetitive continuation parts (`:part:002`–`:part:006` of `Sysmon:10` or `:part:005` footers of `PowerShell:4103`) or header-only `PowerShell:800` chunks that omit the primary command payload.
- **Paired 10-per-condition hand review (`hand_review_sample.csv`, `seed=5150`, Decision D15 & Report Section 4.1):**
  - Because `sample_for_review(outputs, 10, seed=5150)` (`eval/controls.py`) sorts the 48 `v0002` development outputs by `(set, query_id)` before drawing with fixed seed `5150`, running `--review-sample` on both `unguided-dev` and `rag-dev` selects the **exact same 10 questions across the same 5 development captures** (`3 advisory`, `6 proactive`, `1 incident`), providing a paired 20-answer (10-per-condition) side-by-side hand review matching Report Section 4.1.
  - **Pooled hand-review findings (20 answers reviewed by Michael):**
    - In **20 of 20 answers (`10/10` no-retrieval, `10/10` RAG)**, Qwen's `Summary:` sentence faithfully describes the literal log chunks packed into its prompt.
    - **`answer_supported_by_evidence = yes`:** **1 of 10** in no-retrieval and **1 of 10** in RAG (**2 of 20 overall**); both are `advisory` queries where the packed chunks contained only routine events and the model faithfully output `NONE`.
    - **`answer_supported_by_evidence = partial`:** **1 of 10** in no-retrieval and **3 of 10** in RAG (**4 of 20 overall**), where the model's `Summary:` accurately identified attack-relevant entities/events in the packed chunks (or selected the true `advisory` candidate) while the open-ended technique IDs were hallucinated or the summary noted no explicit indicator in the chunks.
    - **`answer_supported_by_evidence = no`:** **8 of 10** in no-retrieval and **6 of 10** in RAG (**14 of 20 overall**), driven by open-ended ID/name hallucination or guessing from the `advisory` candidate list when the sampled/retrieved chunks contained only background activity.
- **Candidate development prompt versions prepared for 28–29 Nov testing (`prompts/v0002.md` and `prompts/v0003.md`):**
  - Default `configs/default.yaml` remains at `prompt.version: v0001`. Added two candidate prompt files for development comparison via `--override prompt.version=v0002` or `--override prompt.version=v0003`:
    - `prompts/v0002.md` (clean instructions-only): adds explicit rules against guessing from the candidate list on routine background events, inventing event-type/tactic names (`"Process Creation"`, `"Registry Transplantation"`, `"Privilege Escalation"`), listing techniques when `Summary:` finds no clear evidence, or mixing `NONE` with listed techniques.
    - `prompts/v0003.md` (format-guided): includes the `v0002.md` rules plus a reference list of official ATT&CK Enterprise `T####(.###) | Name` pairs so open-ended (`proactive` and `incident`) generation has canonical ID-to-name examples.
- **Candidate development retrieval deduplication option (`retrieval.method=dense_dedup` in `pipeline/rag.py` and `scripts/run_eval.py`):**
  - Across the 48 development RAG queries in the 25 Nov run (`923` packed chunks total), **468 packed chunks (`50.7%`)** carried duplicate structural event bodies (differing only in per-instance timestamps, PIDs, GUIDs or sequence numbers), and in **30 of 48 queries (`62.5%`)** a single `(log_source, event_id)` type consumed `>= 75%` of the packed context, crowding out lower-ranked distinct events in the top-50 pool.
  - Added opt-in `retrieval.method=dense_dedup` (`dedup_retrieved_chunks` in `src/attack_rag/pipeline/rag.py`, wired in `scripts/run_eval.py`; default `configs/default.yaml` remains `retrieval.method: dense`). It queries the unchanged frozen Chroma index, promotes the highest-ranked chunk of each distinct parent event (`event:<key>`) and distinct normalized body (`normalized_chunk_body`) to the primary pass before `pack_to_budget`, and appends any duplicate parts to the fallback tail so the `3,000`-token budget is still filled when unique chunks are scarce. On the saved 25 Nov development top-50 rankings, `dense_dedup` promotes **154 unique lower-ranked chunks** into the `3,000`-token context window without rebuilding or modifying any index.

### Update (2026-11-25, D24 expanded-key counts for Report Section 3.4 & 8-answer pilot format review — Michael)

- **D24 pooled counts for Report Section 3.4 (main set `v0002` and check set `check_v1`, D6):**
  - On `advisory` (multiple-choice) questions, techniques in `labels_expanded` were already excluded from the decoy pool when the candidate list was built (D32), so both answer-key views score against the same `candidates_true` list (`eval/score.py`). Only open-ended questions (`proactive` and `incident`) change their scored answer key under `labels_expanded`.
  - **Main set (`v0002`, 240 open-ended questions):** the expanded key changes the answer key on **162 of 240 questions (67.5%)** — **144 of 198 `proactive`** (135 of 177 single-technique, 9 of 21 LSASS) and **18 of 42 `incident`** (all LSASS). By split: **24 of 27 on development** (18 of 21 `proactive`, 6 of 6 `incident`) and **138 of 213 on test** (126 of 177 `proactive`, 12 of 36 `incident`). The earlier 306 of 438 count on D24 included the 144 of 198 `advisory` questions from the 48 captures (45 of 59 single-technique, 3 of 7 LSASS) where `labels_expanded != labels`. Recorded on D24 in `docs/DECISIONS.md`.
  - **Check set (`check_v1`):** the expanded key changes **29 of 51** `proactive` and `incident` questions overall (20 of 30 `proactive`, 9 of 21 `incident`), and **25 of 47** on the scored test split (19 of 29 `proactive`, 6 of 18 `incident`).
- **Private review of the 22 Nov 8-answer pilot format conflict:**
  - Unpacked and inspected all 8 pilot answers from `xindmia/attack-rag-dev-efficient-pilot-6866109e/1`. The single techniques-plus-`NONE` conflict occurred in the dropped 6,000-token no-retrieval run (0 of 4 answers at the frozen 3,000-token budget had this conflict). In that answer, Qwen listed 5 matched candidates and appended a trailing `NONE` for the remaining candidates; `parse_answer_items` kept the 5 technique lines and ignored `NONE`, matching what the model extracted.
- **Code, comment & environment reviews (items 18, 23, 29, 30 & 25 Nov PyTorch alignment — Michael, 2026-11-26):**
  - **Item 23 (`scripts/score_run.py` gold-file read, D6):** Reviewed and confirmed. `score_run.py` checks `split_v1.csv` and `<set>_queries.jsonl` SHA-256 hashes against `manifest.json`, loads `data/labels/otrf/<set>_query_gold.jsonl` filtered strictly to `split_of[g["capture_id"]] == split`, prints only pooled tables to stdout, and writes pooled `scores.json` separately from `scored_rows.jsonl`.
  - **Item 30 & Item 29 (`llm/cache.py`, module comments & 19 Nov interface changes, D37–D39):** Resolved the `"Author to confirm:"` note in `src/attack_rag/llm/cache.py` (confirming one JSON file per key written atomically via a temporary file), updated `docs/GLOSSARY.md`, and reviewed the rewritten comments in Michael's modules (`ingest/clean.py`, `llm/cache.py`, `llm/local_client.py`, `pipeline/prompt.py`, `pipeline/unguided.py`, `eval/labels.py`) as well as the 19 Nov interface changes.
  - **Item 18 (`tests/test_clean.py`):** Checked and confirmed; the AppleDouble test uses `tempfile.TemporaryDirectory()` with no hardcoded `/tmp` paths.
  - **25 Nov PyTorch environment alignment:** Confirmed Michel's notebook `Cell 1b` alignment (`torch==2.10.0+cu128`, `torchvision==0.25.0+cu128`, `torchaudio==2.10.0+cu128`, CPU `torchcodec==0.10.0`) so Kaggle's updated base image matches the index manifests.

### Development run completed (2026-11-25, Michel)

Recorded by Michel with an AI assistant, from the console output of the run. Pooled numbers only; no answer text
or evidence IDs (D6). Development numbers on 7 captures: they check the pipeline and are not the study's result.

- **Run:** execution pin `6669f58`, clean tree, Kaggle T4 (one GPU visible), notebook
  `smichelhebert/attack-rag-development-run` v2, with the environment deviation recorded in the next entry.
  Prompt v0001, parser unchanged, evidence budget 3,000, answer cap 512, `llm.attention_backend=efficient_sdpa`.
  Both conditions completed: 48 of 48 questions each, 96 answers. Scoring, comparison and report tables ran.
- **Two-question pilot before the full run:** both conditions generated 2 answers; no answer at the cap (longest
  53 and 50 tokens); about 3,440 and 3,370 tokens in per answer. Format checked on the four answers (Michel,
  with an AI assistant): all four follow the v0001 layout (a summary without technique IDs, then `ID | name`
  lines or the single line NONE); the parsed items match the technique lines in each; one answer is NONE alone
  and parses to no items; no answer mixes technique lines with NONE. All four records list evidence IDs; the
  RAG records list index parts. In three of the four, the summary reports no clear evidence of the activity
  asked about while the list still names techniques: an observation for the format review under Next, on four
  answers from one capture.
- **Headline F1 (sub-technique, published labels, mean by capture [95% bootstrap]):**

  | Column | No-retrieval | RAG | RAG minus no-retrieval, paired by capture |
  | --- | --- | --- | --- |
  | Single advisory (6 captures) | 0.20 [0.13, 0.26] | 0.38 [0.18, 0.56] | +0.18 [-0.03, +0.37]; RAG higher on 4 captures, lower on 2 |
  | Single proactive (6 captures) | 0.00 | 0.00 | 0.00 |
  | LSASS advisory / proactive / incident (1 capture) | 0.31 / 0.00 / 0.00 | 0.23 / 0.06 / 0.00 | descriptive only |

  Random answer of the same size, single advisory: 0.27 (no-retrieval), 0.29 (RAG). Technique level, single
  advisory: 0.36 and 0.48. Label shuffle, single advisory: p 0.005 in both conditions; proactive not informative
  (observed score is zero). For reference, the keyword baseline on the same captures: advisory 0.47, proactive
  0.17 (D18).
- **Reading, limited to what six captures support:** the pipeline runs end to end. RAG is ahead of no-retrieval on
  advisory, with an interval that includes zero. No-retrieval advisory is below its random line. Both conditions
  score zero on proactive queries. Neither condition is above the keyword baseline on these captures.
- **Observations for Xin and Michael (pooled counts; interpretation is theirs, D6):**
  - Answer items whose valid ID and written name point to different techniques ("mismatched", D8 keeps the ID):
    RAG single proactive 13 of 39 kept items; no-retrieval 1 of 35. LSASS incident, no-retrieval: 4 of 12.
  - Empty answers: single advisory 4 of 18 (no-retrieval) and 3 of 18 (RAG); RAG LSASS advisory 1 of 3 and
    incident 1 of 6.
  - Single advisory F1 by answer position (D30), RAG: 0.55 with the true technique listed first (7 queries), 0.25
    listed later (11 queries). No-retrieval: 0.17 and 0.21.
  - The scorer still prints "do not open scored_rows.jsonl (D6)"; that text predates the 24 Nov amendment.
- **Measured, replacing the estimates (runbook section 9):**

  | | No-retrieval | RAG |
  | --- | --- | --- |
  | Generation time | 439.3 s (9.2 s per answer) | 380.8 s (7.9 s per answer) |
  | Tokens in | 159,496 (3,323 per answer) | 156,712 (3,265 per answer) |
  | Tokens out | 2,865 (60 per answer) | 3,027 (63 per answer) |
  | Longest answer | 124 tokens | 102 tokens |
  | Answers at the 512 cap | 0 | 0 |

  Peak GPU memory during the full run: 5,383 MiB of 15,360 MiB, sampled every 5 s with `nvidia-smi` (a shorter
  spike could be missed; the two-question pilot was not sampled). Notebook wall time from Cell 1 to the end of
  Cell 12, attempt 2: 3,444 s. GPU allocation time, both sessions: about 2 h 20 min,
  estimated from session times (attempt 1 about 1 h, attempt 2 about 1 h 20 min); the Kaggle quota page is the
  authority for the team sheet.
- **Private backup, verified:** `smichelhebert/attack-rag-dev-results-005e6056/1`, 37 files, commit `6669f58`.
  Uploaded, downloaded by exact version and every packaged file hash checked on Kaggle. It holds both run
  folders, scores, the comparison, the report tables, the validation summary, logs and receipts, and the two
  dry-run folders from the plumbing check. Owner-private; sharing with Xin and Michael is done by Michel in
  Kaggle and is not recorded here.
- **Next:**
  - Xin and Michael: confirm or replace the environment alignment (next entry) before the Stage 2 freeze.
  - ~~Michael or Xin: fill in `hand_review_sample.csv` (10 RAG answers, seed 5150; D15), and review the
    techniques-plus-NONE frequency and raw against parsed consistency across the 96 answers (entry of 24 Nov).~~ Done 2026-11-26 by Michael (recorded in the 26 Nov update above).
  - ~~Michael and Xin, to decide (D15): the hand review covers ten outputs per model condition, or ten from the
    retrieval run only. The report draft (Section 4.1) says per condition; the 25 Nov run wrote one sample, from
    the retrieval run. If per condition, run `scripts/score_run.py --review-sample` on the no-retrieval run too.~~ Done 2026-11-26 by Michael: completed the paired 10-per-condition review (`seed=5150` draws the same 10 questions in both arms, matching Report Section 4.1).
  - ~~Michael or Xin, for the report (Section 3.4): the pooled count of proactive and incident main-set questions
    (of 240) whose answer key changes under the expanded key. D24 records 306 of 438, which includes advisory
    questions. It needs the gold files, so it is not Michel's to run (D6).~~ Done 2026-11-25 by Michael: **162 of 240**
    main-set questions (`144 of 198` proactive, `18 of 42` incident; `24 of 27` dev, `138 of 213` test), and **25 of 47**
    on the scored check-set test split (`29 of 51` overall); recorded on D24 and in the 25 Nov update above.
  - Xin and Michael: adjust the set-up on the development captures and rerun, 28 to 29 Nov; each change is a new
    recorded configuration in new run folders. Then the Stage 2 freeze.
  - Proposed by Michel, not confirmed: Michael runs the test run on the 59 captures, once, under the frozen
    configuration (D5). Extrapolated from today's pace, assuming similar prompt sizes: 932 answers at 8 to 9 s is
    about 2.1 to 2.4 hours of generation, plus setup and model loads.
- **Status per member:** Michel: development run done and backed up; now on report work (methods, the
  environment deviation, limitations, development tables); does not adjust prompts or retrieval, and does not
  open test artifacts (D6). Michael: hand review, format review, test run if he accepts it. Xin:
  confirmation of the alignment, development adjustments with Michael, access for Michael to the test index
  Dataset.

### Deviation: PyTorch family aligned to the index manifest (2026-11-25, Michel)

Recorded by Michel with an AI assistant while the development run was in progress. Provisional: decided by
Michel on 25 Nov with Xin unreachable; Xin and Michael to confirm. Documentation only; the execution pin
(`6669f58`) is unchanged. Run results are recorded separately when the run is complete.

- **Cause:** the Kaggle image now ships torch 2.11.0+cu130 (torchvision 0.26.0+cu130, torchaudio 2.11.0+cu130,
  torchcodec 0.11.0+cu130). The development index manifest records torch 2.10.0+cu128, and
  `scripts/validate_dev_retrieval.py` refuses any package mismatch. `requirements-gpu.lock.txt` does not pin
  torch; it records 2.10.0+cu128 as provided by the host image.
- **Attempt 1 (25 Nov, from about 04:50 Halifax):** Cells 1 to 3 passed at `6669f58`. Cell 4 stopped at
  "Package mismatch: torch". Every other manifest package matched. The alignment was worked out step by step in
  that session, which was then abandoned to restart clean. No model calls were made. Its GPU time counts for the
  team sheet.
- **Change, notebook only (v2 of `smichelhebert/attack-rag-development-run`):**
  - Cell 1b (added after Cell 1): installs torch 2.10.0+cu128, torchvision 0.25.0+cu128 and torchaudio
    2.10.0+cu128 from the cu128 index, and torchcodec 0.10.0 as the CPU build. It writes before and after
    versions and pip logs to the run folder, re-runs the tests and asserts a clean tree.
  - torchcodec CPU build: the cu128 build fails on a missing `libnppicc.so.12` in this image. torchcodec is
    imported by sentence_transformers for audio and video types only; none is used in this study.
  - Cell 3b (added before Cell 4): caches the manifest's MiniLM snapshot (revision
    `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`), because the validator loads it with `local_files_only=True`
    and this notebook omits the restore recipe's scoped search.
  - Cell 13: `prepared-dev-validation` added to the folders the backup collects.
  - A sampler cell (added before Cell 8, during the run): logs `nvidia-smi` memory every 5 s to
    `gpu-memory.log` in the run folder. It observes only. Cell 13 also gained one line that puts the checkout on
    the import path.
- **Verification on Kaggle, attempt 2 (25 Nov):** Cell 1: 318 passed, 1 warning. Cell 1b: imports OK, CUDA
  available, 318 passed, 1 warning, tree clean. Cell 2: 2,174 checksums, build identity, source policy and
  seven-capture scope. Cell 3: 7 captures, 100,090 events, no test events opened. Cell 3b: model cached at the
  manifest revision. Cell 4: regenerated inputs and restored index checked (7 captures, 48 queries, 192 results).
- **Not touched:** index vectors and manifest, prompt v0001, the parser, the evidence budget (3,000, D12), the
  answer cap (512, D40), the questions, and the repository code at the pin. No guard was bypassed.
- **Open point:** generation runs on an environment rebuilt to match the manifest, with the rest of the image
  unverified against Xin's 22 Nov pilot image. Qwen in 4-bit with `efficient_sdpa` on the downgraded torch is
  tested by the two-question pilot (runbook section 5). **Result, 25 Nov:** the pilot and the full run completed
  on this environment (96 answers, no memory error, peak 5,383 MiB sampled). This shows that generation runs; it
  does not show that answers equal those of an image that ships torch 2.10.0+cu128.
- **For Xin and Michael:** confirm or replace the alignment. If the image keeps moving, consider pinning the
  PyTorch family in the setup script at a new pin.

### Pilot format-conflict plan (2026-11-24, Xin)

- Integrated team decisions at `4daef69`: D40 settled at 512; D6 amendment
  confirmed by Michael and Xin, permitting Michel to read development outputs/logs.
  No prompt/retrieval tuning by Michel and no pre-evaluation test-artifact access.
  These decisions supersede older pending-D40/D6 notes below.

- Preserve the raw pilot output; no manual answer edits. The existing line parser
  keeps technique pairs and ignores a standalone NONE, identically for both arms.
- Do not change `prompts/v0001.md` or `pipeline/attribute.py` before the first full
  development run: 48 questions, seven development captures, two arms, 96 answers,
  3,000 evidence tokens and a 512-token development answer cap.
- Michael/Xin: review mixed technique-plus-NONE frequency and raw/parsed consistency
  across the full development outputs, separately by arm; record cap hits too.
  Review may follow the run rather than block it on a prompt/parser change. D6
  access restrictions remain unchanged.
- Then retain v0001 with the documented rule, or test a versioned v0002 clarification
  on development data before Stage 2. Preserve and distinguish all run versions;
  no held-out tuning. This does not approve the remaining Stage 2 settings.
- Details: `docs/ANSWER_PARSING.md`, development-run clarification.

### Stage 1 test-index completion (2026-11-24, Xin; result checked Nov 23)

- Completed 59-test-capture index on Kaggle: **698,692 events / 1,889,365 parts**,
  index `fa10450efb3ce959`. Clean execution pin:
  `9ced661efd19269c8bf107c97b636b4b09ca285d`.
- Dedicated owner-private notebook Version 1 (`372796342`) finished successfully
  in 23,338.1 seconds (6h 28m 58.1s). Setup: 318 passed, one warning. This duration
  includes setup, validation and backup/restore, not just vector generation; it
  excludes the earlier failed interactive attempt.
- Private Dataset **`xindmia/attack-rag-test-stage1-43f3a349/1`** was uploaded,
  downloaded by exact version, unpacked and verified against **14,898 file hashes**.
  Original and restored Chroma passed engineering acceptance. Final log:
  `STAGE1_SUCCESS`, completed, backup_verified=true. The full artifact was not
  downloaded/independently hashed on the Mac; only the run log was downloaded.
- Acceptance covers event-ID/source/count reconciliation, provenance token limits
  and deterministic stored-representation/vector samples. Restore validation ran
  in a fresh process on the same host, not a new Kaggle host. A teammate/recipient
  should independently restore and check the environment before final use.
- Test data were indexed/checked mechanically only; **no Qwen/test scoring or
  held-out retrieval-quality inspection**. Development index is unchanged. Stage 2
  approvals are still pending. Dataset remains owner-private; no sharing change is
  implied here. Keep evidence from Michel, the blinded question author (D6).
- Next: Michael privately reviews the development pilot's techniques-plus-NONE
  conflict. Under the Nov 23 meeting update, run all 48 development questions at
  the frozen 3,000-token budget in both arms (96 answers), using the development
  index; compare and freeze remaining settings before
  held-out evaluation. Do not rebuild the test index merely to change a Qwen budget.
- See KAGGLE_TEST_INDEX_BUILD.md for artifact/restore details. Raw logs, outputs
  and credentials are not committed with this pooled handoff.

### Update (2026-11-23, team meeting)

Recorded by Michel with an AI assistant after the meeting, from Michel's account of it. One configuration line
changed (the evidence budget); no code or data changed. Michael and Xin: correct anything here that does not
match what was agreed.

- **Test index:** Xin reported that the unattended 59-capture build has finished. The acceptance record (final
  success message, backup and restore checks) is Xin's to commit; it is not in the repository as of `29dd68d`.
- **Two-stage freeze confirmed** by Michael and Michel (D19 amendment): index recipe first, evaluation settings
  second. Stage 2 is open.
- **Evidence budget frozen at 3,000 tokens** for both conditions; 6,000 dropped (D12). Set in
  `configs/default.yaml` in this commit, so the configuration hash changes: pull before running. The runbook
  `docs/KAGGLE_EVAL_DEV_RUN.md` is revised to 3,000 only (two generation runs, 96 answers; read against the
  scripts, not executed). Tests: 310 passed, 8 skipped, in a workspace without chromadb or a GPU.
- **Development run: Wed 25 Nov, run by Michel**, with first scoring. He needs access to the private
  development-index Dataset to restore it.
- **To confirm, Michael and Xin: the 25 Nov run is the development run, on the 7 captures.** At the meeting it
  was called a "test run" and was also expected to be adjusted and repeated. Michel reports that the difference
  was not clear to the team at the time. Adjusting and rerunning is what the development captures are for; the
  59 test captures are run once, after the Stage 2 freeze (D5). The difference and the sequence are written up
  in `docs/WORKPLAN.md`, "Development run and test run: the difference".
- **To confirm, Michael and Xin (D6):** Michel proposes that he may read development-split outputs and logs on
  this run, since both question sets are frozen. He would still not revise prompts or retrieval settings, and
  would not open test-split outputs or `data/labels/` before the test run is complete. If you do not confirm,
  he reads pooled files only and one of you needs to be reachable on the 25th for the pilot review and any
  failed step.
- **After the first run:** Xin and Michael adjust the set-up on the development captures and rerun over the
  weekend of 28 to 29 Nov. Each change is a new recorded configuration. The Stage 2 freeze follows; the 59 test
  captures are used once, under the frozen configuration (D5).
- **Confirmed:** D13 and D33 by Xin; D37, D38 and D39 by Michael and Xin.
- **Presentation (Tue 8 Dec):** Michael starts on it.
- **Not recorded:** working dates for the Stage 2 freeze, the test run and final scoring. The answer-length cap
  (D40, 512 proposed) was not reported as decided. Michael's private review of the pilot's format conflict is
  not reported as done.

### Update (2026-11-23, presentation and report dates)

Recorded by Michel with an AI assistant. Documentation only; no code, configuration or data changed.

- **Dates confirmed (posted on Brightspace; relayed by Michael, reported by Michel):** presentation **Tue 8 Dec**,
  final report **Thu 10 Dec**. These replace the D35 planning dates (presentation Fri 27 Nov, report Fri 4 Dec),
  which no longer apply. D35 is marked superseded; `docs/WORKPLAN.md` carries the new dates.
- Older entries below that name 27 Nov or 4 Dec are history and are left as written.
- Not set: a new experiments-stop date; left for the team (Michel, 2026-11-23). The 20 Nov date had already passed
  (update of 2026-11-17). The team needs to place the development run, the evaluation freeze, the test run and
  scoring against the new dates.
- Not updated: `docs/PRIMER.md` (timeline row "Late Nov to 4 Dec") and its Word master, which is Michel's to change.
- Michel's local clone at `C:\dev\attack-rag` brought up to `29dd68d`.

### Dedicated unattended Version 1 launched (2026-11-22, Xin)

- New owner-private notebook: `xindmia/attack-rag-test-index-unattended`, with
  no collaborators added. Version 1, `Stage 1 unattended build - 9ced661`, was
  submitted as **Save & Run All with GPU**, not an interactive cell execution.
- Saved-version viewer confirmed Running on T4 x2; code exposes GPU 0 only.
  Log confirmed execution pin `9ced661efd19269c8bf107c97b636b4b09ca285d` and
  environment setup starting. This is launch acceptance, not completed indexing.
  Local pre-submission tests: 317 passed, one skipped. Kaggle outcome pending.
- Xin explicitly authorized enabling Github token and KAGGLE_API_TOKEN for this
  notebook. Values stay in Secrets and isolated child environments. Never expose
  the notebook's private index/evidence output to Michel (D6).
- Index, engineering acceptance, private Dataset upload, all-file restored hashes
  and restored Chroma acceptance run sequentially in the saved job. Only final
  STAGE1_SUCCESS with completed/backup_verified=true means acceptance.
- Browser/Mac uptime is not required for this saved cloud execution after launch.
  No hourly agent automation was configured. Check **this saved version's** logs,
  not stale interactive output. No Qwen or held-out evaluation runs here.

### Interactive interruption and unattended recovery (2026-11-22, Xin)

- The `de22a79` interactive build did not finish. Last confirmed count: 312,320
  parts. After an inactivity warning, the reconnected host lacked the checkout,
  run directory, scratch directory and process variable. Old cell output was stale.
  No successful test-index backup or checkpoint was recovered. Empty replacement
  GPU stopped. Do not report the old launch as still running or accepted.
- Xin authorized a dedicated owner-private unattended Save & Run All restart.
  Added a foreground wrapper and engineering-only validator, with new private
  Dataset upload, version-pinned download, all-file hashes and restored-store
  checks. Local tests pass; Kaggle submission/outcome must be recorded separately.
- No research recipe or test-evaluation permission changed. The saved seven-dev
  index remains unchanged. No raw evidence or answers are included in this handoff.

### Stage 1 launch (2026-11-22, Xin)

- Kaggle launched clean commit `de22a79ed4ad33eec98cc3d7a44231836501f5ea`.
  Locked environment setup passed 311 tests, one warning. Stage 1 S1 runs the
  worker and prints pooled progress while keeping the notebook cell executing.
- Run root: `/kaggle/working/test-index-build-20261122-01`; checkout:
  `/kaggle/working/attack-rag-test-stage1-01`; setup/allocation records:
  `/kaggle/working/test-index-setup-20261122-01`; cleaned inputs and later
  backup/restore staging: `/tmp/attack-rag-test-index-20261122-01`.
- CPU storage preflight measured 19.50 GiB free in working and over 2,500 GiB
  on a separate temporary filesystem. Working remained 19.4 GiB after setup.
  The indexer retains its checkpoint and stops if free disk falls below 3 GiB.
- This records launch, not completion or acceptance. Preserve the running cell,
  logs and source paths; do not Run All, restart the session or change its code.
  Next: checkpoint/count checks, test-scoped engineering acceptance, private
  versioned Dataset backup and verified restore. No Qwen or test evaluation.

### Stage 1 build preparation (2026-11-22, Xin)

- Xin authorized the separate 59-capture index build without waiting for Michael;
  this is recorded in the D19 execution amendment and configs/index_freeze.json.
  It is not team-wide approval or permission to evaluate the held-out questions.
- Prepared scripts/run_kaggle_test_index.py: frozen-input hashes, exact clean
  commit, 59-test scope, cleaning reconciliation, one visible T4 and disk gate.
  Added --skip-smoke-query so this build cannot retrieve held-out evidence at exit.
- Build status is distinct from engineering acceptance and verified private backup.
  Preserve the seven-capture Dataset. Kaggle launch still needs storage preflight;
  Xin reports 28h 31m GPU quota remaining. No build completion claimed here.

### Session close (2026-11-22, Xin: pilot receipts and notebook publication)

- Code and pooled pilot findings are published at `c8ab66c`; generation itself
  ran at the clean `51386e3` pin. The efficient-attention candidate generated
  8/8 answers, including both 6,000-token conditions. This is a feasibility
  pilot, not an accuracy comparison: only two unique development questions ran.
- The private backup is saved and verified on Kaggle and Xin's Mac (25 file
  hashes). GPU session stopped; no additional generation or test indexing ran.
- The shared Kaggle notebook's first-cell handoff was updated and its draft
  showed saved. Xin approved **Quick Save / Never save output**, but Safari's
  control service returned `noWindowsAvailable` before a version save could
  be completed. A new saved version is **not confirmed**; do not confuse the
  saved draft with a published version. Last observed version counter: 7.
- To finish notebook publication: an editor opens `attack-rag-trial`, chooses
  Save Version → Quick Save → Never save output, saves, and records the resulting
  version number. Do not use Save & Run All or attach private runtime artifacts.
- Next development work: Michael privately reviews the output-format conflict;
  Xin/Michael then run the full 48-question, four-condition comparison (192
  answers) using a consistent recorded attention path, before choosing the
  evidence budget and answer cap. See the development runbook and freeze review.
- Test-index execution is not authorized by this session close. Follow the
  team-confirmed build gate and current freeze review; no test results may be
  used to select development settings. SFT/LoRA remains out of scope.

### Update (2026-11-22, Xin: real Qwen pilot and memory recovery)

- Qwen candidate at clean commit `51386e3` generated all eight planned pilot
  answers (two questions from one dev capture, four arm/budget conditions).
  Both 6,000-token conditions ran without the earlier attention-memory failure.
  This is not the full 48-question/seven-capture development comparison.
- Candidate override: `llm.attention_backend=efficient_sdpa`; default stays `auto`.
  Manifests record requested/selected attention, model revision and configuration.
  Cache keys isolate execution paths. Use new folders after changing code/settings.
- Same Qwen model, 4-bit, seed 42, temperature 0, 512-token answer cap and unchanged
  index. No answer hit the cap; this small sample does not freeze D40.
- Michael: please review the one output-format conflict (a technique list together
  with NONE) privately. Xin verified headings and parser count consistency. No
  parser/prompt change or manual answer correction was made. Michel sees pooled
  findings only; no answer text or evidence IDs are included here.
- Private backup `xindmia/attack-rag-dev-efficient-pilot-6866109e/1`: downloaded
  and all 25 checksums verified on Kaggle and independently on Xin's Mac. Initial
  upload failed on a 56-character title; shorter-title metadata recovery succeeded
  with zero new model calls. Both failure and recovery records are preserved.
- GPU session stopped. Full comparison, budget/cap freeze, 59-capture Kaggle index
  and final held-out evaluation remain open, in that order. See the freeze review
  and development runbook; no held-out events were processed in this work.

### Update (2026-11-22, Xin: development evaluation preflight)

- Pulled main through `a0877c3`. Xin confirms SFT is out of scope at present.
- The accepted seven-capture D36 index is unchanged; no teammate replacement index is
  recorded. The 59 test captures do not need indexing for the development Qwen pilot;
  reference test indexing follows the configuration freeze (D5).
- Local runbook corrections: actual restore checkout path; no duplicate setup; original
  build-hash verification with a narrowly tested comment/docstring-only allowance for
  `ingest/clean.py`; regenerated-development-input validation before generation; small
  real-model pilot and resume instructions using existing manifests rather than inventing
  `--run-dir` folders. Original index/checksums/manifests remain unchanged.
- Verification: 275 local tests passed, 1 skipped; notebook Python cells syntax checked.
  The source helper was also checked against Git's actual build-version source (not a
  download/acceptance check of the Kaggle artifact). No GPU, model call, test-capture
  processing or Dataset mutation. Publish a clean commit containing these fixes before
  using the updated runbook; Kaggle execution and evidence-quality review remain open.
- Step 1 handoff: `docs/KAGGLE_TEST_INDEX_BUILD.md` now prepares the separate 59-capture
  Kaggle build after freeze: split-derived selection, cleaning/report preservation,
  build flags, provenance, acceptance and private-backup requirements. Plan-only
  selection opens no held-out events. A test-scoped engineering validator remains
  step 4 implementation; existing development guards stay intact. No test build,
  Dataset upload or held-out evaluation has been started.
- Step 2 preflight code pin: `7e35b6222e51bb829a7edfe879f4c86ff7702b92`;
  the development runbook supplies the exact restore-cell assignments. This is a
  preflight pin, not the post-development test freeze. Kaggle execution is next.

### Where we are (2026-11-03)

| Workplan item | Due | Status |
| --- | --- | --- |
| Proposal (15%) | Fri 2 Oct | Submitted, reviewed and approved. |
| Two-day trial | Weeks 3 to 4 | Done. PR #2 merged into `main` 2026-10-04. |
| Subset of techniques and log sources (proposal Table 2, Michel) | 11 Oct | Done on `main`, pending team confirmation: 66 captures, Windows host logs, committed with checksums (D26, D27). `docs/DATA_SELECTION.md`. |
| Spot check of decoy exclusions and anchors (Michael or Xin) | | Done 2026-10-27 (Michael, `3c1d47b`). No corrections; all 21 anchors confirmed. D25 settled. |
| Data cleaning (Xin, Michael) | Mid Oct | Done on `main` 2026-10-31 (Michael): cleaned-event-v1, 798,782 retained envelopes, 66 of 66 captures reconcile. `docs/CLEANING_REPORT.md`, `docs/FIELD_POLICY.md`. |
| Core RAG pipeline (Xin, Michael) | Mid Oct | Pilot on `main` (2026-10-11). On 2026-11-01 Xin added cleaned-envelope ingestion and built the full index locally: 2,165,593 parts from 798,782 events, MiniLM. Index is local and ignored by git. Retrieval quality not validated; the pilot missed LSASS evidence on P1 and I3 (`notebooks/rag_pipeline/NOTES.md`, `docs/RAG_VALIDATION_CHECKLIST.md`). |
| Evaluation question freeze (Michel) | | Done 2026-11-03 (`89f1e9b`): main set 438 queries, check set 81. All overlap flags accepted. `QUERY_METHOD.md` section 17, D30, D33. |
| Qwen and evaluation integration | | Pending. One expected test failure for unfinished Qwen context formatting (`docs/PIPELINE_STATUS.md`). |
| Keyword baseline on the full selection | Weeks 5 to 7 | Done 2026-11-03 (Michel, `a1bed42`, test split): single-technique advisory F1 0.45 (random 0.35), proactive 0.10; LSASS advisory 0.49, proactive and incident 0.18. D18. |
| Progress check-in, no marks | Fri 6 Nov | Working number in hand (keyword baseline). Still to prepare: blockers and the plan; fine-tuning decision (D13). |
| Workstream owners | | Proposal Table 2 assigns owners by phase; WORKPLAN still written for two people. `docs/CLEANING_REPORT.md` names Michael as lead of Workstream A. |

### Update (2026-11-21, tuned arm cut)

Recorded by Michel with an AI assistant. Documentation only; no code, configuration or data changed.

- **D13 settled: the fine-tuning (tuned) arm is cut.** The study reports three conditions: keyword baseline,
  no-retrieval and RAG. Settled in discussion between Michel and Michael on 21 Nov (reported by Michel); Xin's
  confirmation is not recorded here.
- **D33 settled** (hand-written check set), in the same discussion with Michael; Xin's confirmation is not recorded.
- Nothing is left to do for a tuned arm: no training split, no LoRA timing, no per-technique count, no instructor
  clearance. `llm.adapter_path` stays null. The `tune` extra and the `peft` pin are left in place, unused.
- Updated to match: `docs/DECISIONS.md` (D13, with notes on D5, D7 and D17), `docs/WORKPLAN.md`, `README.md`,
  `docs/GLOSSARY.md`.
- Not updated: `docs/PRIMER.md` and its Word master still describe the tuned system as conditional (rows on LoRA,
  the fourth system and the timeline), and still list D10 as open. The Word file is the master, so the change is
  Michel's to make there.
- Report: fine-tuning leaves the abstract, the introduction and related work (the LogTinyLLM paragraph); Michel is
  updating the draft. The project plan workbook (kept outside the repository) is updated in a new version.

### Update (2026-11-21, item 33 inspection & D13 per-technique count — Michael)

- **D13 per-technique count & SFT evaluation (pooled counts only, via `eval/labels.py` at `06a272c` and `split_v1.csv`, D6):**
  - **Coverage across the 66 captures (`35` unique techniques):** **13 of 35 (37%)** techniques appear in only **1** capture overall (singletons). In the **59 test captures (`32` unique techniques)**, **17 of 32 (53%)** appear in `≤ 2` captures. Carving a separate `train` split out of the 59 test captures (D13 criterion 3) would starve rare techniques and weaken capture-level bootstrap power (D3, D5).
  - **Why SFT on only the 7 development captures has low scientific value and high overfitting risk:**
    1. **Severe label mismatch (`14` dev techniques vs. `32` test techniques):** The 7 development captures cover only `14` unique techniques; **21 of the 32 test techniques (66%) never appear in the 7 development captures**, and **3 of the 14 development techniques never appear in the test set**. Fine-tuning on 48 questions from those 7 captures exposes the adapter to only 14 positive techniques, biasing open-ended (`proactive`) test predictions toward the 14 seen techniques and against the 21 unseen test sub-techniques.
    2. **Only 7 independent observations ($N = 7$ captures, D3):** Holding out 2–3 development captures to check whether SFT helps before freezing leaves 4–5 training attacks and 2–3 validation attacks, where any F1 difference is indistinguishable from capture-to-capture noise.
    3. **Output syntax and candidate restraint are already handled without SFT:** A 48-example SFT run primarily teaches formatting and candidate-list adherence, which `prompts/v0001.md`, `eval/resolve.py` (D8 exact-name fallback), and `eval/score.py` (D23 off-list filter) already enforce.
    4. **Recommendation on D13:** Formally **cut the fine-tuning arm (D13 default)** and report these per-technique coverage numbers in the final report as the methodological justification, focusing all GPU budget on the 3-way controlled comparison (`keyword`, `unguided`, `rag`) over the full 59 test captures with separate `advisory` and `proactive` scores.
- **Item 33 — Where the 3,000–4,000 Qwen-token pieces occur:** Across the 7 development captures, index parts `> 3,000` Qwen tokens occur in only **3 captures** (the three 2019 Empire captures; 3 other development captures have 0 events `> 3,000` tokens, and the 51 `~4,050`-token PowerShell `4104`/`4103` script-block events in the development LSASS campaign are normal spaced code that `split_chunk` divides into `~30` parts of `≤ 256` Qwen tokens each, leaving 0 oversized parts).
- **What causes them:** In the 3 Empire captures (`442`, `286`, and `323` events `> 3,000` Qwen tokens; `1,051` total), every oversized part is caused by a single **~5,150-character unbroken Base64 `-enc` Empire stager**: MiniLM's WordPiece tokenizer collapses the unbroken Base64 string into 1 `[UNK]` token (`~160–250` MiniLM tokens for the whole part), whereas Qwen's BPE tokenizer expands that Base64 blob into `~3,300` tokens (`~3,400–3,540` Qwen tokens per part).
- **Composition (beacon noise vs. launch events):**
  - **1,038 of 1,051 events (98.8%)** are repetitive `PowerShell:4103` module-logging events from the Empire agent's beacon loop (`Start-Sleep`, `Get-Random`, `New-Object`) that repeat `Host Application = powershell.exe ... -enc <Base64>` inside `ContextInfo`/`Message`. In 2 of the 3 captures, `split_chunk` already puts the readable `Payload` (`CommandInvocation` / `ParameterBinding`) into Part 0 (`~250` Qwen tokens) and isolates the Base64 `Host Application` line in Part 1 (`~3,430` Qwen tokens).
  - **13 of 1,051 events (1.2%)** are the initial stager launch events (`Sysmon:1`, `Sysmon:13`, `Security:4688`, `PowerShell:4104`) carrying that same `-enc <Base64>` string in `CommandLine`, `ParentCommandLine`, `Details`, or `ScriptBlockText` (for 6 of the 13, Part 0 at `~205–262` Qwen tokens still retains the `Image`/`ParentImage` header).
- **Verdict — is there a concern?** **No concern for a `3,000` budget, and no index or code change is needed:**
  1. **Attack evidence is not lost at `3,000`:** In all 3 affected captures, the primary, human-readable evidence identifying the technique (service creation and `svcctl` pipe access, parent-child process execution, and remote-thread/process-access events) sits in compact **`120–700` Qwen-token** events/parts that are packed normally under a `3,000` budget.
  2. **Skipping the `~3,450`-token parts at `3,000` is protective:** Qwen cannot decode a 5,150-character UTF-16LE RC4 Base64 stager in-context; skipping those parts prevents an opaque Base64 blob from entering the prompt.
  3. **Risk at `6,000`:** Under a `6,000` budget, packing even one of the 1,038 repetitive `PowerShell:4103` Base64 parts consumes **~3,500 tokens (~58% of the evidence budget)** on an unreadable Base64 string, crowding out `~10–15` readable events.

### Update (2026-11-19, later: code comments rewritten for review)

Written by Michel with an AI assistant, from the same cloud workspace. Merged to `main` at `bda3d59` (fast-forward
from the branch `comments-pilot`). Reason: the code is submitted with the report, and much of it was AI-assisted, so
the comments were rewritten for a human reader in the words of the proposal and the report.

- **Comments only.** No code line changed. `scripts/check_comments_only.py --base d70822f` compares every changed
  Python file with docstrings and comments removed: 115 files changed, 0 with code differences. Tests: 253 passed.
- **Rules and terms:** `docs/GLOSSARY.md` (24 terms mapped from the proposal's wording to the names in the code, the
  comment rules, and a progress table). Proposed as D39.
- **Full treatment** (file opening, every function, a comment per step): `src/attack_rag/` except five held files;
  the 7 entry-point scripts; the 7 data, split and query-check scripts.
- **Header only:** 32 other scripts ("Role in the study") and 37 test files ("What these tests check"). Notebooks
  not touched.
- **Held back, not edited:** the six files whose text is part of the index identity (`ingest/chunk.py`,
  `ingest/field_policy.py`, `ingest/token_split.py`, `ingest/index_runtime.py`, `retrieval/embed.py`,
  `scripts/index_cleaned_otrf.py`). A comment edit there would change the identity hash of an index, so they wait
  until the index builds are finished (item 31).
- **For the authors:** three places marked "Author to confirm:" (`llm/cache.py`, `eval/retrieval_regression.py`,
  `retrieval/context_expansion.py`). The headers of the retrieval-experiment scripts were written without a full
  reading of the code (list in `docs/GLOSSARY.md` section 5).
- **Effect on teammates:** nearly every Python file changed. Pull before editing; a local edit made before the pull
  will conflict in the comment lines only.

### Update (2026-11-19, evaluation runner and RAG arm)

Written by Michel with an AI assistant, from a cloud workspace (no GPU, no model downloads). Commits `fa02afe`,
`d06c616`, `2dd6e1f`, `eded977` on `main`. No file under `data/labels/` or `data/processed/` was opened; gold files
were read by scripts that print pooled numbers only (D6).

- Michael, 18 Nov (`a6c1b2a`): `llm/local_client.py` and `pipeline/unguided.py` written, with tests.
- Evaluation runner, item 23 (D37): two stages. `scripts/run_eval.py` (`eval/run.py`) puts the frozen questions to
  one system and appends to `outputs.jsonl`; resumable, reads no labels, refuses test without `--allow-test`.
  `scripts/score_run.py` (`eval/score.py`) scores on CPU: D8 with an IDs-only row and item counts, D23, D2, D24, D3,
  D22, incident by anchor type (D25), advisory by answer position (D30), and a chance line.
- Controls (`eval/controls.py`, D15): label shuffle by capture, 200 permutations, run by `score_run.py`; hand-review
  sheet with `--review-sample`, for Michael or Xin.
- `scripts/compare_runs.py` (`eval/compare.py`, D16): results table, and the difference between a run and a
  baseline run paired by capture with a bootstrap interval. `scripts/convert_keyword_run.py` puts a keyword-baseline
  run in the runner's layout.
- RAG arm (`pipeline/rag.py`, D38): dense retrieval within the question's capture, 50 candidates, packed in rank
  order to the evidence budget. Wired as `--system rag` from a completed index checkpoint. Method and tuning options:
  `docs/RAG_ARM.md`.
- No-retrieval arm: both arms use one packer (`prompt.pack_to_budget`) and one budget key,
  `retrieval.context_token_budget` (D12). The sample is computed once per capture. Same selection as the 18 Nov loop
  on the 7 development captures (28 cases); 48 dry-run questions take 4.5 s in the arm, down from 52 s.
- Interface changes for review: `run_evaluation` replaced by `run_generation`; `shuffle_labels` and
  `sample_for_review` signatures changed; `TriageResult.usage` added (default empty); config keys added under
  `retrieval`, `vector_store` and `embedding`, `retrieval.top_k` 10 to 50, `evaluation.bootstrap_resamples` removed;
  `scripts/download_captures.py` deleted (D27). `docs/WORKPLAN.md` still names that script.
- Checked: 253 tests pass with chromadb installed. A dry run (fixed answer, no model) of both arms on the 48
  development questions, scored and compared end to end; the RAG arm against a real Chroma store with a stand-in
  hashing embedder. The keyword baseline's development predictions rescored by the new scorer match
  `run_keyword_baseline.py` on every shared cell, chance row included (numbers on D18).
- Not checked: any Qwen call; the real embedder and the Kaggle index through `run_eval.py`; budget counting and
  packer speed with the Qwen tokenizer; token accounting with a real model.
- Still raising `NotImplementedError`: `eval/labels.py` (nothing depends on it now; needed only for the D13
  per-technique count) and `llm/anthropic_client.py` (reference arm, cut first).
- Open for the team: the evidence budget value (unset; the run refuses to start without it); question length
  against the 256-token MiniLM limit on the test and check-set questions (the run stops before any model call if one
  is too long; choices in `docs/RAG_ARM.md` section 4); the no-retrieval arm samples whole events while the index
  holds token-split parts (D12); Michael to review how `score_run.py` reads the gold files (D6).

### Update (2026-11-17)

- Instructor email (item 20) sent on Mon 16 Nov (Michel, reported 2026-11-17). Recipients, wording and any reply are
  not recorded here.
- D13 (tuned arm): still being evaluated (Michel, 2026-11-17). The 13 and 15 Nov decision dates passed.
- Xin expects to finish the indexing by the weekend of 21 to 22 Nov (reported by Michel, 2026-11-17).
- Commits since the 8 Nov entries, read from `git log` and the docs they touched (written with an AI assistant; no
  file under `data/labels/` or `data/processed/` opened, D6):
  - Xin, 8 to 9 Nov (`2a33fae` to `9242c72`): the seven-capture development index was migrated to the D36 timestamps
    on Kaggle as a separate index (100,090 events, 276,228 parts; text and vectors unchanged, no re-embedding) and
    restored with 2,174 file hashes matching. All-192-search audit: migrated and restored copies agree on 192 of 192;
    against the pre-D36 baseline, ranked IDs agree on 186 of 192, one k=50 search changes selected evidence and needs
    private review, and five searches underfill in every store (cause not diagnosed). Restore fidelity only; no
    relevance or accuracy claim. Use `docs/KAGGLE_D36_RESTORE.md`. Michael needs access to the new private dataset.
    Frozen query windows are not reconciled with the canonical times. Details: `docs/PIPELINE_STATUS.md`,
    `docs/RETRIEVAL_IMPROVEMENT_LOG.md`.
  - Michael, 16 Nov (`21b27f6`): `prompts/v0001.md` (same text as `docs/PROMPT_PROPOSAL.md`), `load_prompt` and
    `format_context` in `pipeline/prompt.py`, `CachedClient` in `llm/cache.py`, with tests; the expected-failure
    marker in `tests/test_scaffold_v2.py` is removed. Tests not rerun for this entry.
- Still raising `NotImplementedError` at `21b27f6`: `pipeline/rag.py`, `pipeline/unguided.py`, `llm/local_client.py`,
  `eval/run.py`, `eval/labels.py`, `eval/controls.py`, `scripts/run_eval.py`. No Qwen run on project data since the
  trial; the development run planned for 14 Nov has not happened. No index for the 59 test captures on Kaggle yet.
- Dates: the targets in the 2026-11-04 planning entry have passed. A re-baseline is proposed, not agreed, in the
  project plan workbook (status 17 Nov v2, kept outside the repo): code Fri 20 Nov, development run Sat 21, freeze
  Sun 22, test run Mon 23 to Tue 24, scoring Wed 25, presentation Fri 27 Nov unless the instructor confirms a later
  date. The D35 experiments-stop date of Fri 20 Nov cannot be met.
- To settle: who writes `pipeline/rag.py` (the plan names Xin; Michael wrote the prompt part) and who owns
  `eval/controls.py` (handoff of 4 Nov proposes Michael; scoring is Michel's).

### Update (2026-11-08, evening, check-in sent)

- Progress update emailed to the instructor side on Sun 8 Nov at 19:38 (Michel, subject "Project Update: MIA 5150 B00, Group 21"). To: Jatin Kumar (TA). Cc: Imran Ahmad, Michael, Xin. Sent by email because no submission option for the check-in was found in Brightspace. The email offers to resubmit wherever the instructor prefers.
- Content: project summary; done since the proposal (66 captures, cleaning to about 799,000 events, 519 frozen questions, 7 development and 59 test captures, keyword baseline 0.45 advisory against 0.35 random and 0.10 on open-ended queries, search system on Kaggle for the 7 development captures, answer format and scorer); what is left (Qwen integration, retrieval validation on development captures, first Qwen result, configuration lock, one test run, report and presentation); aim to finish testing around 19 Nov; fine-tuning left open for now (D13).
- Not in the email: the questions in item 20 (tuned-arm clearance, check-in format, presentation and report dates). Item 20 stays open. No reply recorded yet.
- Decisions confirmed by all three members, per Michel, 2026-11-08: D5, D26 to D28, D19, D20, D8, D36. Verbal agreement from Michael and Xin at the 2026-11-08 working meeting, reported by Michel; `docs/DECISIONS.md` now shows these as settled.
- Kaggle GPU ceiling: the separate 20-hour project ceiling is confirmed removed (Michel, 2026-11-08); weekly Kaggle account quota still applies. Affects D13 criterion 4 and the GPU arithmetic in the 2026-11-04 entry.
- Source of the email text: the sent copy (PDF export from Outlook) was shared in chat and is not committed.

### Update (2026-11-08, timestamps)

- D36 proposed, option A (Michel, drafted with an AI assistant): non-Sysmon canonical time is `@timestamp` shifted by a per-(capture, host) offset measured from that host's Sysmon events, else null. 104 of 139 capture-hosts accepted (15 with a non-zero offset), 35 rejected, 30% of non-Sysmon events with an `@timestamp` get a null canonical time. On Security 4688 against Sysmon event 1, 168 of 168 matches on the corrected hosts agree within 2 s (0 of 168 before).
- Code: `scripts/measure_timestamp_offsets.py` writes `configs/timestamp_offsets.json`; `ingest/clean.py` gained `load_offset_table`, `apply_offset_table` and an `offsets` argument (default None keeps the earlier rule); `scripts/clean_otrf_data.py` passes the table. `tests/test_timestamp_offsets.py` added; full suite passes. Michael owns `clean.py` and should review the diff.
- Open: 11 hosts at a constant -19 h are left null; frozen query windows (on `@timestamp`) are not compared with the new canonical times; cleaned data and index metadata need regenerating, and whether embeddings need recomputing is unconfirmed. Details in `docs/TIMESTAMP_OFFSETS.md` and D36.

### Update (2026-11-08)

- D8 proposed by Michel (status proposed): each answer item carries an ATT&CK ID and the technique name, and a scoring-side resolver applies an exact-name fallback when the ID is missing or off the list. Adopted on Mon 9 Nov unless Xin or Michael objects. Full wording and reporting rules are in D8.
- Prompt wording, output syntax and the (ID, name) parser stay with Xin and Michael (D6). The resolver is scoring-side code (`eval/resolve.py`, Michel, no labels needed), so it removes the resolution step from their D8 work.
- Written 2026-11-08, with an AI assistant: `src/attack_rag/eval/resolve.py` and `tests/test_resolve.py` (16 tests on a synthetic ATT&CK bundle, all passing). Not yet run against the real bundle at 8543c5b (downloaded by `scripts/run_keyword_baseline.py`) and not yet called from `eval/run.py`.
- Interface change for review (schemas.py needs both members' review): added `AnswerItem` and `TriageResult.answer_items` (default empty, so nothing breaks), and renamed the stub `pipeline/attribute.resolve_techniques` to `parse_answer_items`, returning `(ID, name)` pairs. `predicted_techniques` stays but is not scored. All three are stubs or additive; `tests/test_answer_items.py` (3 tests) shows the pairs feeding `resolve_answer`. The parser itself is written (`parse_answer_items`, with `tests/test_attribute_parse.py`, 10 tests plus parametrised cases; whole set 32 passing). It accepts JSON or one pair per line with the ID first, keeps text as written and leaves validation to `eval/resolve.py`. Xin and Michael still choose the prompt wording and the output syntax; whichever they pick, the prompt should keep explanations off the pair lines. Parser behaviour and limits are documented in `docs/ANSWER_PARSING.md`. No generation code was written.
- Starting prompt proposed in `docs/PROMPT_PROPOSAL.md` (not in `prompts/`, no run has used it). It was written once by Michel, with an AI assistant, under the D6 terms stated in that file. Xin and Michael decide whether to adopt it and own every revision.

### Update (2026-11-04)

- Discussed automatic prompt optimisation (Lecture 7: APE, DSPy, TextGrad) as a possible addition. Outcome: deferred, optional and unlikely. Recorded as D34 (open) with the conditions for reconsidering it. No code or data touched.
- Main constraints found: generation step unwritten, retrieval unvalidated, only 7 development captures (about 7 independent units), no training split (D5), D6 keeps the query writer out of prompt tuning, and the 20 GPU-hour ceiling.
- Nothing changes for the 6 Nov check-in. Next steps below stand.

### Update (2026-11-04, planning rehearsal)

Proposed, not agreed. Working dates are derived backwards from the earlier date in each conflict (D35).

- Critical path, in order: D8 decided, retrieval validated on the 7 development captures, Kaggle path for the index,
  generation stack, development run on Kaggle (first Qwen RAG number), configuration freeze with the D13 go/no-go, one
  test run, scoring. Xin owns three consecutive links (validation, Kaggle path, generation), so the path is also a
  workload bottleneck. Proposed targets: D8 by Mon 9 Nov; validation verdict Wed 11 Nov; generation and Kaggle path
  Fri 13 Nov; development run Sat 14 Nov; freeze Sun 15 Nov; test run 16 to 19 Nov; scoring Fri 20 Nov.
- Still raising `NotImplementedError`: `llm/local_client.py`, `llm/cache.py`, `pipeline/prompt.py`, `attribute.py`,
  `rag.py`, `unguided.py`, `eval/run.py`, `eval/labels.py`, `eval/controls.py`, `scripts/run_eval.py`. The "Qwen and
  evaluation integration" row covers more than context formatting.
- D8 (technique output format) and D10 (82% and 19% figures) are still open. D8 blocks generation and the scorer input.
- The label-shuffle control rescores existing outputs against permuted labels (`eval/controls.py` docstring), so it
  needs no GPU.
- GPU arithmetic, from trial timings of 8.5 s to about 25 s per answer, 390 main plus 76 check test queries and 48
  development queries: test, no-retrieval and RAG, 932 answers, 2.2 to 6.5 h, or 6.6 to 19.4 h tripled; with
  development (96 answers) 7.3 to 21.4 h tripled. Each extra arm on the test set (tuned, retrieval ablation) adds 3.3
  to 9.7 h tripled; LoRA training is unmeasured. The trial prompt was 2,106 tokens; RAG prompts may be longer. Unknown:
  whether index builds, development runs and debugging count against the 20 h.
- Date conflicts, both listed, not reconciled (WORKPLAN, from the Brief and Handbook, versus the syllabus calendar).
  Proposal: Fri 2 Oct versus Tue 6 Oct (submitted). Reading week: Fri 30 Oct versus Tue 27 Oct. Check-in: Fri 6 Nov
  versus not on the syllabus. Presentation: Fri 27 Nov or Fri 4 Dec versus Tue 1 and Tue 8 Dec. Report: Fri 4 Dec
  versus no date on the syllabus calendar. "Experiments stop" (end of Week 11): Fri 20 Nov by WORKPLAN weeks, about Fri
  27 Nov by syllabus weeks. WORKPLAN week numbers run one ahead of the syllabus's. Also on the syllabus: Assignment 2
  due Tue 17 Nov (table layout in the PDF is ambiguous; check Brightspace).
- Proposed reallocation, to confirm with Michael and Xin at the check-in: Michael takes `unguided.py`, `cache.py`,
  `local_client.py`, the label-shuffle and hand-review controls and the per-technique count for D13; Xin keeps
  retrieval validation, the Kaggle path, `prompt.py`, `attribute.py` and `rag.py`; Michel takes the shared evaluation
  runner. Option for the Kaggle path (needs a D19 and D20 amendment): run retrieval on CPU locally, ship the retrieved
  contexts as a small file, and run generation on Kaggle, so the index does not have to move.

### Update (2026-11-03, commit map from 13 Oct to 1 Nov)

Mapped from `git log` on `main` (head `c086134`). Eight commits, three authors, none between 13 and 24 Oct. Michel's
last commit was 2026-10-12 (`1c71540`). Contents of `data/labels/` and `data/processed/` were not opened for this
map (D6); the spot-check outcome is therefore not summarised.

| Date | Author | Commit | What changed | Docs touched |
| --- | --- | --- | --- | --- |
| 2026-10-25 | Xin | `7c8dc48` | Proposed cleaned-event handoff format (status: proposal) and pipeline limitations record | `CLEANED_EVENT_SPEC.md`, `PIPELINE_LIMITATIONS.md`, `PIPELINE_SETUP.md`, `README.md`, `AI_USE.md` |
| 2026-10-25 | Xin | `7bbf1b8` | Reviewed RAG video transcripts against the pilot limitations | `PIPELINE_LIMITATIONS.md`, `AI_USE.md` |
| 2026-10-27 | Michael | `3c1d47b` | Human spot check of decoy exclusions and incident anchors reported complete; `show_event.py` extended | `spot_check_v1.xlsx` (not opened), `scripts/show_event.py` |
| 2026-10-31 | Michael | `26dbcc7` | Cleaner (`ingest/clean.py`), batch runner, fixture bundle and 9 tests for cleaned-event-v1 | `scripts/`, `src/`, `tests/` |
| 2026-10-31 | Michael | `beab65e` | Full-selection cleaning run, committed report, field inventory (380 fields) and field policy | `FIELD_POLICY.md`, `data/field_inventory.json`, `cleaning_report.json` |
| 2026-10-31 | Michael | `26c63ff` | Cleansing report: 831,623 raw lines, 32,841 duplicates dropped (3.95%), 798,782 retained, 66 of 66 reconcile | `CLEANING_REPORT.md` |
| 2026-11-01 | Xin | `576a7ab` | Cleaned-envelope ingestion, expanded field policy, token-bounded parts, resumable indexing, validation checklist, 78 tests passing | `CHUNKING_POLICY.md`, `FIELD_POLICY.md`, `PIPELINE_STATUS.md`, `RAG_VALIDATION_CHECKLIST.md`, `PIPELINE_SETUP.md`, `NOTES.md`, `AI_USE.md` |
| 2026-11-01 | Xin | `c086134` | Recorded the completed full vector index (2,165,593 parts, 16,919 batches, about 27,800 s) | `PIPELINE_STATUS.md` |

Points that need the team:

- **D22 and D28 settled (Michel, 2026-11-03).** D22 rejected (names retained), D28 adopted as written (one capture
  ID, `member_index` in provenance). `CLEANING_REPORT.md` and the cleaner already follow both. `CLEANED_EVENT_SPEC.md`
  and `PIPELINE_STATUS.md` still say proposed and need a one-line update.
- **Index location (D19).** The full index exists only on Xin's machine. A Kaggle transfer or rebuild is unplanned.
- **Spot-check outcome.** Complete: no corrections to decoy exclusions, all 21 anchors confirmed (Michael, relayed 2026-11-03). D25 settled; `DECOY_EXCLUSION.md` updated. Committed exclusion and anchor files stand; the query build can run.
- **Task list relayed for Xin is already done.** Consuming cleaned envelopes, adopting the expanded allowlist and building the full index landed 2026-11-01 (`576a7ab`, `c086134`). The open work for Xin is retrieval validation and the Kaggle path for the index.
- **Minor count differences.** The handoff of 11 Oct cited 237 event types and about 4% duplicates; `CLEANING_REPORT.md`
  cites 200 event types and 3.95%. Likely different counting bases (unverified); check before quoting either.
- **Stale items.** README working agreements and WORKPLAN still describe two people (item 7 below).

### Update (2026-11-03, evening)

- Query sets frozen (`89f1e9b`): main 438, check 81; all overlap flags accepted (`QUERY_METHOD.md` section 17).
- D5 adopted: 7 development captures (one per family, trial capture included), 59 test
  (`data/eval/splits/split_v1.csv`, `5adf4fa`). Retrieval and prompt work use development captures only.
- Keyword baseline (D18) run once on test (`a1bed42`): first working number for the check-in, recorded on D18.
  Same pooled numbers on Windows and Linux; D20 amendment for CPU-only systems proposed.
- Tests: 89 passed, 1 skipped, 1 expected failure.

### Update (2026-10-12, evening)

- Check set (D33): Michel's 15 wordings written and placed in `data/eval/check_set/check_set_v1.xlsx` (Questions sheet,
  column F). Placeholders inserted mechanically by Claude; all rule fixes written by Michel. Filters pass (benign
  term hits only, recorded on D33).
- Filling the check set on the 30-capture sample and the event-word overlap filter wait on the spot check, since
  incident anchors may change.
- Decisions moved to adopted (Michel, pending Michael and Xin): D6 (query writer does not tune prompts; blinding rule),
  D14 (no technique names in queries; enforced by filters), D25 (anchor rules plus spot check; settled once the spot
  check confirms the anchors). D32 notes that the same workflow produced the anchors. Still for the team: D22, D28.
- Query builder extended (plan items 6 and 7): fills the check set (81 queries on the 30-capture sample) and runs the
  event-word overlap filter on both sets. Filter kept as a review aid (Michel, option 1), definition in
  `QUERY_METHOD.md` section 8. Dry run: flagged words are all generic question vocabulary; review recorded at the freeze.
- **For Michael and Xin (cleaning, retrieval):** a pooled check found generic English words (for example "timestamps",
  "response", "report") concentrated in the captures of single technique families, likely because each family was
  recorded in its own batches with shared background text. A system could separate families by background text rather
  than attack evidence. Worth checking in cleaning and in retrieval analysis: `python scripts/family_vocab_check.py`
  (names families, so Michel does not run it).

### Update (2026-10-12, morning)

- Scoring decisions settled: D2 (report technique and sub-technique, sub-technique main), D3 (average and bootstrap
  by capture, LSASS campaigns separate), D23 (off-list advisory answers ignored, off-list rate reported), D24
  (published labels main key, labels plus the decoy check's extras as a second column; labels never edited).
- Query builder written and tested (`src/attack_rag/eval/queries.py`, `scripts/build_queries.py`). Dry run on real
  inputs: 438 queries, all checks pass. Not yet run for real: waits on the spot check, then build once and freeze.
- Hand-written check set (D33): blank workbook `data/eval/check_set/check_set_v1.xlsx` with Michel; 30-capture
  sample drawn (`data/labels/otrf/check_set_sample.csv`).
- Primer: Michel's style-edited Word file is the master; `docs/PRIMER.md` re-exported from it.

### Update (2026-10-11, late evening)

- Query pool frozen: 76 of 96 wordings (D30, D31, `QUERY_METHOD.md` section 16).
- Decoy exclusions for all 66 captures and incident anchors for the 7 LSASS campaigns done by an LLM workflow behind
  a firewall (D32, `docs/DECOY_EXCLUSION.md`). Spot check by Michael or Xin pending:
  `data/labels/otrf/spot_check/spot_check_v1.xlsx`, about 1 to 2 hours. Michel must not open anything under
  `data/labels/` or `data/processed/`.
- Next for the query set: code that fills the pool's placeholders per capture (scope, seeded candidates, anchors),
  then a pooled check of the filled queries. Waits on the spot check.

### Next steps

| # | Item | Owner |
| --- | --- | --- |
| 1 | Read the selection on `main`: confirm D26 and D27, decide D28 | Michael, Xin |
| 2 | ~~Accept, change or reject the cleaning workflow~~ Implemented 2026-10-31. D22 and D28 settled 2026-11-03. Update the status lines in `CLEANED_EVENT_SPEC.md` and `PIPELINE_STATUS.md` | Xin |
| 3 | ~~Extend the chunker's allowlist; agree the event key format~~ Done 2026-11-01 (`576a7ab`, `cleaned-expanded-v1`, event keys from the cleaner) | Xin, with Michael |
| 4 | ~~Decide D22 (identifier replacement) before the first full index~~ Settled 2026-11-03: rejected | Michel |
| 5 | Read Xin's pilot commits on `main`, so everyone can explain that code | Michel, Michael |
| 6 | ~~Record the embedding model in use~~ Noted on D0b 2026-11-03: all-MiniLM-L6-v2, pinned snapshot, 256 tokens | Xin |
| 7 | Update WORKPLAN and the README working agreements from two people to three (agreement 2 already changed, D29) | Michel |
| 8 | ~~Spot-check the LLM decoy exclusions and incident anchors~~ Done 2026-10-27: no corrections, all 21 anchors confirmed | Michael |
| 9 | ~~Write the slot-filling code; build and freeze the main set~~ Done 2026-11-03 (`89f1e9b`) | Michel |
| 10 | ~~Write, fill and freeze the check set~~ Done 2026-11-03 (`89f1e9b`) | Michel |
| 11 | Replace the stale primer copy in the Claude project with the current Word master | Michel |
| 12 | Validate retrieval on development questions (`docs/RAG_VALIDATION_CHECKLIST.md`) before wiring Qwen; no tuning on frozen sets (D5) | Xin |
| 13 | Choose and time the Kaggle path for the index (D19): rebuild with GPU embeddings or upload the local index as a dataset. Do the full build after retrieval validation settles the configuration | Xin |
| 14 | Finish Qwen context formatting and the comparison runner; clear the one expected test failure. 2026-11-16: context formatting written and the expected-failure marker removed by Michael (`21b27f6`); `rag.py` still open | Xin 2026-11-19: `rag.py` written and wired (dense, `eded977`, D38); real embedder and Kaggle index untested. |
| 15 | ~~Run the keyword baseline on the full selection (D18)~~ Done 2026-11-03 by Michel (test split, `a1bed42`) | Michel |
| 16 | ~~Build and freeze both query sets~~ Done 2026-11-03. ~~Propose D5~~ Adopted 2026-11-03 (option A, 7 dev / 59 test, `scripts/draw_split.py`); confirm with the team at the 6 Nov check-in | Michel |
| 17 | ~~Prepare the 6 Nov check-in: working number, blockers, plan.~~ Update emailed 2026-11-08 19:38 (see update above; blockers not listed in it). Fine-tuning decision (D13 conditional) still open, left open in the email | All |
| 18 | ~~`tests/test_clean.py`: the AppleDouble test wrote to `/tmp`, which fails on Windows; changed to a temporary directory (2026-11-03). Michael to check~~ Done 2026-11-26: checked and confirmed by Michael | Michael |
| 19 | Windows clones: `scripts/search_capture.py` shows as modified (mode only) after Michael's executable-bit commit; set `git config core.filemode false` in Windows clones | Michel |
| 20 | Email the instructor: clearance for a tuned arm (D13), whether the 6 Nov check-in has a set format, presentation and report dates (D35). Replies can take 2 business days. 2026-11-08: not covered by the check-in email; still to send. 2026-11-16: sent (Michel, reported 2026-11-17); reply not recorded 2026-11-21: reply received (reported by Michel): the instructor is satisfied with the progress and raised no objections. No update on the presentation and report dates, which may be delayed (a class was lost to a strike). The reply itself is not in the repository 2026-11-23: dates now confirmed (posted on Brightspace; relayed by Michael, reported by Michel): presentation Tue 8 Dec, report Thu 10 Dec; D35 superseded | Michel |
| 21 | Decide D8 (model emits IDs, or a lookup step) by Mon 9 Nov. Michel only checks that scoring accepts the format (D6). 2026-11-08: Michel proposed ID plus name with a scorer-side exact-name fallback (see D8); adopted Mon 9 Nov unless Xin or Michael objects | Xin, Michael |
| 22 | ~~Close D10: find the page and the study behind the 82% and 19% figures, or drop the comparison. No GPU~~ Done 2026-11-21: source found (Jia et al., not [2]), comparison dropped; see D10 | Michel |
| 23 | ~~Shared evaluation runner: generalise `scripts/run_keyword_baseline.py` into `eval/run.py` and `scripts/run_eval.py` (test guard, resume, capture-level bootstrap). Labels loader written or reviewed by Michael (D6) | Michel, Michael ~~ Done 2026-11-19 as a two-stage runner (`fa02afe` to `eded977`, D37). 2026-11-26: gold-file read in `scripts/score_run.py` reviewed and confirmed by Michael (D6). |
| 24 | Time a sample index build on a Kaggle T4 and record index size on disk; record the Kaggle path option in D19 and D20 | Xin |
| 25 | Set the evidence budget (`retrieval.context_token_budget`, Qwen tokens, one value for both arms, D12) before the development run 2026-11-21: measured on the development captures and two candidate values proposed, 3,000 and 6,000, to be compared in the development run (D12). Freezing one value stays with Xin and Michael The answer-length cap is frozen at the same time (D40, 512 proposed) 2026-11-23: budget frozen at 3,000 at the team meeting (D12); the cap is still open | Xin, Michael |
| 26 | Development run on Kaggle: `run_eval.py` for the no-retrieval arm and the RAG arm, `score_run.py` on each, then `compare_runs.py`. First real test of `LocalClient`, the embedder and the index through the runner. Commands in `docs/RAG_ARM.md` section 2 2026-11-21: runbook written, `docs/KAGGLE_EVAL_DEV_RUN.md` (restore, cleaned events, dry run, four runs at 3,000 and 6,000, scoring, comparison, what to record). Not executed 2026-11-23: scheduled for Wed 25 Nov at 3,000 tokens only, run by Michel under the D6 amendment; Xin and Michael adjust and rerun over the weekend | Michel; then Xin, Michael |
| 27 | ~~Check question length against the embedder's limit on the test and check-set questions (the RAG run reports the count and stops); choose a remedy if any exceed it (`docs/RAG_ARM.md` section 4)~~ Done 2026-11-21 by Michel: 0 of 519 questions over the 256-token limit, longest 196 (check set, test). Counted with the tokenizer of the pinned MiniLM snapshot `1110a24` (`scripts/check_question_length.py`: tokenizer file only, truncation off). No remedy needed. `run_eval.py` repeats the count before any model call | Xin, Michael |
| 28 | ~~Label-shuffle check of the 3 Nov keyword test run, without rerunning it: `convert_keyword_run.py` on the local `runs/keyword/test-<stamp>`, then `score_run.py`. Record on D18~~ Done 2026-11-21; result on D18 | Michel |
| 29 | Review the 19 Nov interface changes (`schemas.py`, config keys, runner and control signatures; listed in the 2026-11-19 update) and D37, D38. 2026-11-26: reviewed and confirmed by Michael | Michael, Xin |
| 30 | Review the rewritten comments in your own modules (2026-11-19 later update): correct anything that misdescribes the code, resolve the three "Author to confirm:" notes, and check the retrieval-experiment script headers. Confirm or amend D39 and `docs/GLOSSARY.md`. 2026-11-26: Michael confirmed his modules and resolved the `llm/cache.py` note; Xin's two notes and script headers remain open | Michael, Xin |
| 31 | After the last index build: rewrite the comments in the six held index-identity files, and run `scripts/check_comments_only.py` before committing. Superseded 2026-12-06: the six files stay untouched; see `docs/INDEX_CODE_GUIDE.md` | Michel |
| 32 | After the development run: build the report tables and figure with `scripts/make_report_assets.py` on the three scored runs and check the LaTeX in the NeurIPS template | Michel |
| 33 | ~~Look at the events and index parts of 3,000 to 4,000 Qwen tokens on the development captures (`docs/RAG_ARM.md` section 4, "Pieces larger than the budget"): what they are, whether attack evidence sits in them, and whether the search can retrieve them. The query writer does not read events (D6)~~ Done 2026-11-21 by Michael: all oversized index parts come from a ~5,150-char unbroken Base64 `-enc` stager in 3 Empire development captures (98.8% repetitive `PowerShell:4103` beacon ticks); readable technique evidence sits in 120–700 token events, so skipping `> 3,000`-token parts at a 3,000 budget loses no attack evidence and filters out opaque Base64 blobs (see 2026-11-21 update above) | Xin, Michael |

### Member status

- **Michel:** Froze both query sets (`89f1e9b`), drew the dev/test split (D5), ran the keyword baseline on test (D18), 2026-11-03. Next: check-in preparation, instructor email (item 20), D10 (item 22), shared evaluation runner (item 23), D20 proposal, fine-tuning decision (D13). 2026-11-17: instructor email sent 16 Nov; evaluation runner (item 23) not started in the repo; D10 (item 22) open. 2026-11-19: evaluation runner, controls, run comparison, RAG arm and sampling rewrite pushed (`eded977`). Open: item 28, D10 (item 22), session docs. 2026-11-21: item 28 done (D18); D10 settled, comparison dropped (item 22); report table and figure code written. Open: items 31, 32. Question-length check done (item 27). Evidence budget measured, two candidate values proposed (D12).
- **Michael:** Leads data cleaning (proposal Table 2). Spot check done 2026-10-27 (no corrections); cleaner, report and field policy done 2026-10-31. The keyword baseline was run by Michel (D18, `a1bed42`). Next, proposed and to confirm: no-retrieval arm, response cache and local client, label-shuffle and hand-review controls, per-technique count for D13. 2026-11-17: prompt v0001, prompt loader, context formatter and response cache committed 16 Nov (`21b27f6`). Open: `unguided.py`, `local_client.py`, labels loader, restore check on the D36 development index. 2026-11-19: `local_client.py` and `unguided.py` committed 18 Nov (`a6c1b2a`); the sampling loop in `unguided.py` was rewritten on 19 Nov (same selection, see the update); `eval/labels.py` committed 19 Nov (`06a272c`). 2026-11-21: item 33 inspection and D13 per-technique count recorded (`d0dc453`, recommend cutting D13). Open: items 25, 26, 29, 30, restore check on the D36 development index.
- **Xin:** Built the pilot and, on 2026-11-01, the cleaned-envelope ingestion and full local index. Next: retrieval validation, Kaggle path for the index, prompt, output parsing and RAG generation (Qwen integration; some of it proposed to move to Michael). 2026-11-17: D36 development index migrated and verified on Kaggle (9 Nov, `9242c72`). Open: human relevance review, the remaining indexing (expected by 21 to 22 Nov), `rag.py` owner to confirm. 2026-11-19: `rag.py` is written with dense retrieval (D38); the method, budget and prompt choices stay with Xin and Michael (`docs/RAG_ARM.md`). Open: items 25 to 27 and 29, the remaining indexing.

### Where we were (2026-09-28 evening, Week 4)

| Workplan item | Due | Status |
| --- | --- | --- |
| Team registration on Brightspace | Fri 18 Sep | Done. All three members registered. |
| Shortlist, office hours | Fri 25 Sep | Not recorded (update) |
| Two-day trial | Weeks 3 to 4 | Steps 1 to 6 done (capture, events, labels, 23 queries, keyword baseline, Qwen 7B 4-bit timing on one T4). Step 7 next: numbers into the proposal. Findings: `notebooks/trial/NOTES.md` |
| Proposal (15%) | **Fri 2 Oct** | Draft exists outside the repo. Missing: trial numbers (available in NOTES.md steps 5 and 6), compute arithmetic, Xin on author list, no-retrieval arm in Section 5, query method in Section 7, verified source for the 82%/19% figures (D10). |
| Workstream owners (WORKPLAN A to D) | Before build starts | Not assigned. WORKPLAN still written for two people. |

Repository: scaffold complete at `d2da637`. On `trial/two-day-trial`: `set_prf` implemented (tests 36 passed, 1 expected-fail),
other `src/` modules not implemented. Kaggle: T4 x2 is the only GPU accelerator (D19). GPU session tested 2026-09-28: Qwen 7B
in 4-bit on one T4 works; `requirements-gpu.lock.txt` written from that environment.

### Next steps

| # | Item | Owner |
| --- | --- | --- |
| 1 | ~~Check Brightspace registration~~ Done 2026-09-27: all three registered | Michel |
| 2 | Accept the GitHub org invite (Owner), set up own Kaggle account and token, send OS and tool info | Michael |
| 3 | Set up own Kaggle account and read-only token, clone and run the tests locally, send OS and tool info | Xin |
| 4 | ~~Finish the trial: keyword baseline number (step 5), Qwen 4-bit timing and peak memory on one T4 (step 6)~~ Done 2026-09-28 | Michel |
| 5 | Agree workstreams for three people. D6 constraint: whoever builds evaluation queries does not tune prompts. | All |
| 6 | Review and confirm the adopted decisions (D12, D19, D20, D21); read the open ones raised in the trial (D22 to D25) | Michael, Xin |
| 7 | Proposal: trial numbers from `notebooks/trial/NOTES.md` steps 5 and 6 (Section 6), compute arithmetic (Section 8), claim sentence, contamination limitation (Section 7), author list of three, NeurIPS LaTeX PDF of 2 to 3 pages | All |
| 8 | After the trial: open the PR for `trial/two-day-trial` (lock file written 2026-09-28) | Michel |

### Member status

- **Michel:** Trial steps 1 to 6 done. Next: proposal edits (due Fri 2 Oct), open the trial PR.
- **Michael:** Invited to the org as Owner, not yet accepted. No pre-flight info yet. No workstream.
- **Xin:** Joined 2026-09-27. Owner in the GitHub org. Kaggle setup and workstream not started.

---

## Michel's working log

### Where we stopped (2026-11-21)

- Local clone at `C:\dev\attack-rag` brought up to `06a272c`, with an AI assistant; nothing was waiting to be pushed.
- Item 28 done: label-shuffle check on the 3 Nov keyword test predictions (result on D18). The converted run is
  local only, under `runs/keyword/` (ignored by git).
- `eval/labels.py` no longer raises `NotImplementedError` (Michael, 19 Nov, `06a272c`); the 2026-11-19 update above
  predates that commit.
- D10 settled (item 22): the 82% and 19% figures come from Jia et al., not from [2], and are not comparable; the
  comparison is dropped from the report. `docs/PRIMER.md` and the Word master still list D10 as open.
- Report tables and figure: `scripts/make_report_assets.py` (`eval/report.py`, `eval/figure.py`), written with an AI
  assistant. From the scores.json of one scored run per condition, and the file `compare_runs.py --out` writes, it
  produces five LaTeX tables per query set (main with the difference rows, secondary views, controls, answer items,
  splits by anchor type and answer position) and one figure of the main comparison with intervals, the chance line
  and the shuffled-label line. It reads pooled files only (D6). New optional dependency: matplotlib (extra `report`,
  added to `KEY_PACKAGES`, so new run manifests record its version).
- Checked: 264 tests pass without chromadb (2 skipped). The tables built from the scores.json of the 3 Nov keyword
  test run reproduce the D18 cells. The figure was drawn for the keyword run and, for layout only, with two made-up
  conditions. Not checked: any model run, the comparison file of a real pair of runs, the LaTeX in the NeurIPS
  template.
- Report: the final-report structure is at v2 (21 Nov), outside the repository: D10 comparison withdrawn,
  reference [2] dropped, label-shuffle result added.
- Item 27 done: no frozen question exceeds the embedding model's limit (see the item and `docs/RAG_ARM.md` section 4).
- Evidence budget (item 25): `scripts/measure_evidence_budget.py` written with an AI assistant and run on this
  machine. Result and proposal on D12: development run at 3,000 and at 6,000 tokens, one value frozen by Xin and
  Michael. Finding for them: a cluster of events and parts of 3,000 to 4,000 tokens (item 33).
- Runbook for the development run written for Xin and Michael: `docs/KAGGLE_EVAL_DEV_RUN.md`. Read against the
  scripts, not executed. Teams message with the status and the asks sent to both on 21 Nov.
- A follow-up Teams message went to Michael and Xin on 21 Nov with the later work: the runbook, the answer-length
  cap (D40), the instructor's reply and the updated project plan (21 Nov, kept outside the repository).
- Instructor reply recorded on item 20: satisfied with the progress, no objections, no dates confirmed. Planning
  stays on the D35 dates until new ones are given.
- Answer-length cap proposed at 512 tokens (D40); `configs/default.yaml` changed from 1,024, so run manifests made
  from this commit on have a different configuration hash. Run manifests now record the longest answer and the
  number of answers at the cap. Interface change for review: `usage_totals` takes an optional `output_cap`.
- D13 settled later on 21 Nov: the tuned arm is cut (team update of 2026-11-21 above).
- D10 amended later on 21 Nov: the report does not mention the withdrawn comparison; it states only that the
  results have no external benchmark.
- Open: item 31; item 32.

### Where we stopped (2026-11-19)

- Worked from mobile with an AI assistant in a cloud workspace; the assistant committed and pushed to `main`
  (`fa02afe`, `d06c616`, `2dd6e1f`, `eded977`). Local clone at `C:\dev\attack-rag` needs a `git pull`.
- Done: item 23 (two-stage runner), `eval/controls.py`, `compare_runs.py`, `pipeline/rag.py`, sampling rewrite,
  `docs/RAG_ARM.md`. Details in the team update of 2026-11-19.
- First at the local machine: item 28 (two commands, pooled output only).
- Next: D10 (item 22); results-table and figure code for the report once a development run exists.
- Later the same day: comments rewritten across the repository and merged to `main` (`bda3d59`); see the team update.
  Not yet done: the remaining script bodies and the six held files (item 31). The final-report structure
  (Word, v1 of 19 Nov) and the updated project plan are outside the repository.

### Where we stopped (2026-10-12, evening)

- Wrote the 15 check-set wordings in three drafts (natural style, own words); Claude inserted placeholders and flagged
  rule breaks only. Final templates in `data/eval/check_set/check_set_v1.xlsx`; filters pass.
- Next session first: team stock-take against `docs/WORKPLAN.md`, as a spreadsheet of work done and work left
  (item, owner, status, dates, dependencies).
- Next: after the spot check, fill the check set and the main set together, run the event-word overlap filter, freeze.

### Where we stopped (2026-10-12, morning)

- Settled D2, D3, D23, D24 (scoring). Built and dry-ran the query builder (438 queries; questions and gold in
  separate files). Primer paragraph on decoys added; Word master restyled by Michel, lists and status line fixed.
- Request sent to Michael for the spot check (`data/labels/otrf/spot_check/spot_check_v1.xlsx`).
- Next: write the check-set questions (natural style, no AI drafting, without consulting the ChatGPT pool), then
  filters, then build. Start a fresh chat for that work; this one is long.

### Where we stopped (2026-10-11, late evening)

- Query set: prompt v0002 run in ChatGPT (GPT-6.1 Sol Medium); 96 wordings reviewed, 76 kept, frozen in
  `data/eval/query_pool/v0002_pool.json`. Host anchors dropped (all LSASS campaigns are single-host).
- Decoy pool bounded to the 29 selection techniques; ATT&CK renumbering found (T1562 revoked at 8543c5b).
- Exclusions and anchors produced by LLM agents (two passes; session limit hit twice, resumed after resets; all work
  committed per wave). Pooled results in `docs/DECOY_EXCLUSION.md`: eligible decoys 19 to 29 per capture, 26
  judgements left unsure (excluded), 7 captures without a same-family near-miss.
- Open: spot check (Michael or Xin), slot-filling code, D22 and D28 before the first full index.

### Where we stopped (2026-10-11, afternoon)

- Data selection settled with Claude, building on the 4 Oct draft (chat only, never committed): all four groups kept;
  rule "at least 6 single-label captures per parent technique" kept and applied literally, which adds T1055 and T1562;
  three captures with contradictory labels dropped. 66 captures, 77 files, 55 MB zipped, about 832,000 events.
- Raw zips committed under `data/raw/otrf/` with a label-free manifest; labels and metadata under `data/labels/otrf/`.
  Scripts: `select_otrf_captures.py` (rebuilds the selection from an OTRF checkout), `verify_otrf_data.py`,
  `profile_otrf_data.py` (pooled counts only). Committed straight to `main` under the new working agreement 2 (D29).
- Most captures are far larger than the trial capture (median about 5,500 events), so the 4 Oct claim that atomic
  captures can be checked by hand does not hold.
- Cleaning proposal drafted for Michael. Findings that need his decisions: 14 zips with several JSON files, invalid
  UTF-8 in 14 files, 14 invalid JSON lines, 4% exact duplicates, a `tags: ["mordorDataset"]` field on 240k events.
- Primer updated for data selection and cleaning. The Word document Michel keeps is the master (resolves open
  item 3 below); `docs/PRIMER.md` is a Markdown export of it. OTRF licence notice added to `data/raw/otrf/LICENSE`,
  as the MIT licence requires for the copies.

### Where we stopped (2026-09-28, evening)

- Trial step 5 done: `notebooks/trial/step5_keyword_baseline.py`, TF-IDF match of the whole capture against ATT&CK
  (mitre/cti 8543c5b), top 3. F1 0.50 in each use case, the ceiling for k = 3 with one label; sensitivity rows range
  0 to 1.0. D18 provisional. `set_prf` implemented. Revoked-ID mapping added to the decoy method.
- Trial step 6 done on Kaggle (notebook `attack-rag-trial`, commit `fa3e6fa`): Qwen2.5-7B 4-bit on one T4, about
  8.5 s per call at 2,106 prompt and 86 output tokens, peak 6.5 GiB, load 14 s cached. Lock file committed.
  Findings recorded in NOTES.md and noted on D11b, D12, D17 and D19; the one bearing most on the proposal is that
  raw events cost about 400 tokens each, so a matched budget shows the no-retrieval arm about 3% of a capture.
- Commits `c22254f`, `fa3e6fa`, `4d084af` on `trial/two-day-trial`, pushed. PR not yet opened.
- Kaggle notebook reduced to five cells: A clone at a commit (token masked in all output), B install with a saved log,
  C timing run, D results, E lock file. Kaggle group created; its name reads MIA5310A (check against MIA 5150).
- Git runs on Michel's Windows machine. Seen from the assistant's side of the folder link, files show permission and
  line-ending differences that are not real, so the assistant only reads git state and Michel runs git.

### Where we stopped (2026-09-27, evening)

- Trial steps 1 to 4 done on branch `trial/two-day-trial`: capture downloaded and verified, six attack events traced,
  label schema confirmed, 23 reviewed queries. Recorded in `notebooks/trial/NOTES.md` and `notebooks/trial/queries.*`.
- Query method written (primer Section 6; the Word copy on OneDrive is the working version). Queries generated with
  ChatGPT from `prompts/query_generation/v0001.md`, then reviewed one by one.
- Open decisions D22 to D25 recorded. Proposal changes listed in the team table above.
- Editor: VS Code, with `C:\dev\attack-rag` in its own window and this repo's `.venv` as the interpreter.

### Open for Michel

| # | Item |
| --- | --- |
| 1 | Open a PR for `trial/two-day-trial` for team review (branch pushed at `4d084af`) |
| 2 | Proposal edits (team table, row "Proposal"): trial numbers, and Section 8 arithmetic from about 8.5 s per call and 14 s load per session |
| 3 | Decide which primer is the master: `docs/PRIMER.md` (committed, older) or the Word copy on OneDrive (current) |
| 4 | Install the Claude GitHub App on the org, limited to `attack-rag` |
| 5 | Update WORKPLAN, README and working agreements from two people to three |
| 6 | `docs/KAGGLE.md`: replace the `%%bash` clone cell with the notebook's Cells A to E (masks the token in all output). Accelerator wording and repo URL fixed 2026-09-28. |
| 7 | Optional: time a smaller Qwen in 16-bit (`--model Qwen/Qwen2.5-3B-Instruct --quant none`) for D11b |
| 8 | Kaggle group name: MIA5310A or MIA 5150, and its URL |
| 9 | Parked: pin pytest helper packages, GitHub Actions, PR template with an AI-use line. ~~`.gitattributes`~~ Added 2026-11-04 (`132e28f`, `* text=auto eol=lf`). Windows clones: `git pull`, then discard line-ending-only changes. Eight tracked files stay CRLF in the repo (`MANIFEST.csv`, five label CSVs, `v0002_raw.md`, `technique_search_patterns.csv`) until renormalised; check checksums and loaders first |
