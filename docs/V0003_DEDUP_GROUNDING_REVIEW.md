# Grounding and Retrieval-Bottleneck Review of the Completed Development Matrix (`v1`, `v2`, `v0003_corrected`, and `dense_dedup`)

**Author:** Michael James Russell Fowler  
**Date:** 2026-11-29  
**Scope:** Pooled D6-safe review answering the checklist items in `docs/RESULTS.md` and `docs/V0003_MICHAEL_REVIEW.md` across all 48 development questions (7 development captures). Raw answers and per-query gold rows remain private and are not included here (D6).

---

## 1. Catalogue Correction and Prompt Verification (`prompts/v0003_corrected.md`)

- **Confirmed:** In `prompts/v0003_corrected.md`, the single revoked example `T1070.001 | Indicator Removal: Clear Windows Event Logs` from `prompts/v0003.md` is replaced by **`T1685.005 | Disable or Modify Tools: Clear Windows Event Logs`**, which is active in the study-pinned ATT&CK Enterprise bundle (`mitre/cti 8543c5b`).
- All 30 example `T####(.###) | Name` pairs in `prompts/v0003_corrected.md` are verified active Windows Enterprise techniques with exact canonical names in `8543c5b`, and all other instructions are identical to `prompts/v0003.md`.
- **Measured effect on ID/name resolution:** Across all three `v0003_corrected` runs (`v3-unguided`, `v3-rag-dense`, and `v3-rag-dense_dedup`), **scored ID/name mismatches dropped from `15` (`v1-rag-dense`) and `19` (`v1-rag-dense_dedup`) to `0`**, confirming that canonical `(ID | Name)` examples eliminate the open-ended ID/name mismatch error mode observed in `v0001`.

---

## 2. Pooled 48-Question Retrieval-Context Audit (`dense` vs. `dense_dedup` vs. Full Top-50 Pool)

To distinguish **retrieval omissions** from **incomplete continuation-part context** and **generation/mapping errors** (Checklist Items 3–5 in `docs/RESULTS.md`), all 48 development questions' saved top-50 dense candidate pools (`k = 50`) and their packed `3,000`-token `dense` and `dense_dedup` contexts were audited against the source capture evidence:

| Evidence Category in the Retrieved Context | `dense` Packed (`3,000` tokens) | `dense_dedup` Packed (`3,000` tokens) | Full Top-50 Dense Pool (`k = 50`) | Bottleneck Classification |
| --- | :---: | :---: | :---: | --- |
| **1. Complete Top-50 Omission** (`0/50` retrieved chunks contain any indicator of the capture's attack activity; 100% background noise) | `23 / 48` (`47.9%`) | **`20 / 48` (`41.7%`)** | **`20 / 48` (`41.7%`)** | **Retrieval candidate omission:** cannot be recovered by any reranker, deduplicator, or prompt over the dense top-50 pool. |
| **2. Partial / Continuation-Only Context** (retrieved chunks name an attack-related process/account in `:part:002`–`:part:006` or secondary handle/DLL events, but lack `:part:001` command/script payloads or primary creation events) | `24 / 48` (`50.0%`) | **`26 / 48` (`54.2%`)** | **`26 / 48` (`54.2%`)** | **Incomplete event context + open-ended mapping:** model sees partial entity/process clues without full command payload. |
| **3. Strong Command / Target Evidence Packed** (explicit command-line or target-operation chunk packed into the `3,000`-token prompt) | `1 / 48` (`2.1%`) | **`2 / 48` (`4.2%`)** | **`2 / 48` (`4.2%`)** | **Directly answerable from packed evidence** (increased from 1 to 2 by `dense_dedup` promoting Rank 39 to Position 8). |

### Key Findings from the 48-Question Evidence Audit

1. **Why `v0003_corrected` produces more empty (`NONE`) parses in RAG (`13/48` in `v3-rag-dense`, reduced to `8/48` in `v3-rag-dense_dedup`) and why `v1-rag-dense` scored higher on Single `advisory` (`0.378` vs. `0.300`):**
   - In **`20 of 48` development questions (`41.7%`)**, the entire top-50 dense pool contains only routine background events (e.g., repetitive `Sysmon:10` `svchost.exe` continuation parts, header-only `PowerShell:800` events, or `Security:4634`/`5158` background events).
   - Under `v0001`, Qwen outputted `NONE` on only `3 of 48` queries and guessed candidates from the `advisory` shortlist even when the retrieved chunks contained zero attack evidence (inflating `v1-rag-dense` Single `advisory` recall to `0.611`).
   - Under `v0002` and `v0003_corrected`, the anti-guessing rule causes Qwen to abstain (`NONE`) more often when the packed chunks contain only routine activity. When `dense_dedup` is applied to `v0003_corrected`, removing the `50.7%` duplicate-body chunks promotes lower-ranked unique chunks from Ranks 13–50 into the `3,000`-token window, reducing empty parses from **`13 -> 8`** and yielding **6 query-level F1 gains against 1 loss** (`41` ties), improving 4 of 5 reporting columns (`Single advisory` `0.291 -> 0.300`, `Single proactive` `0.000 -> 0.056`, `LSASS advisory` `0.341 -> 0.365`, `LSASS incident` `0.033 -> 0.086`).
2. **Why `dense_dedup` hurt `v0001` (`3 gains, 8 losses`) and `v0002` (`3 gains, 4 losses`) while helping `v0003_corrected` (`6 gains, 1 loss`):**
   - Without canonical ATT&CK `(ID | Name)` grounding (`v0001`), replacing 14 identical `svchost.exe :part:002` chunks with 14 diverse background events (e.g., `VBoxService.exe`, `Explorer.EXE`, registry reads, firewall binds) exposed Qwen to more background process types, causing it to over-predict additional decoy candidates or hallucinate mismatched IDs (`15 -> 19` mismatches in `v1-rag-dense_dedup`).
   - With `v0003_corrected`, mismatches remain at `0` and the newly promoted unique chunks (such as `Sysmon:1` command-line execution at Rank 39 or `Sysmon:10` target-process chunks) translate into net F1 gains (`6 gains, 1 loss`).

---

## 3. Case-by-Case Classification of the Specific Examples Flagged in `docs/RESULTS.md`

Every example in the `Remaining issues: corrected v3 + dedup` table of `docs/RESULTS.md` was traced against its exact `dense_dedup` packed chunks:

1. **Empty technique lists (`8/48` in `v3-rag-dense_dedup`, down from `13/48` in `v3-rag-dense`):**
   - **Classification:** Primarily **justified abstentions on retrieval omissions** (`20/48` queries have zero attack evidence in the top-50 dense pool). When the packed `3,000`-token context contains only routine `svchost.exe` or `VBoxService.exe` process accesses, `NONE` is the only evidence-supported response.
2. **Extra incorrect techniques on `advisory` (`SDWIN-190518213907:a01`, F1 `0.50`, Precision `1/3`, Recall `1.0`):**
   - **Evidence in `dense_dedup` context:** The top-50 pool for this query contains `14` `Sysmon:3` network events, `23` `Sysmon:7` DLL loads, `2` `Sysmon:22` DNS queries, `5` `Sysmon:5` terminations, and `6` `Sysmon:12` registry events; the primary `Sysmon:1` parent-child launch event is absent from the top-50 pool. The packed chunks include `Sysmon:7` DLL loads (including firewall service DLLs `fwbase.dll` / `mpssvc.dll` in `svchost.exe` call traces) and cross-host `Sysmon:3` network connections.
   - **Classification:** **Retrieval omission of primary launch event + candidate over-interpretation** (selecting 2 extra candidates alongside the true candidate from the 6-item list).
3. **Incomplete campaign coverage (`a9a5e353-d77c-4b07-b449-a3f08271d899:a01`, `2 of 7` expected techniques matched, F1 `0.444`):**
   - **Question in `docs/RESULTS.md`:** *"Were the other operations absent from packed context, or overlooked by Qwen?"*
   - **Evidence in `dense_dedup` context:** All 50 chunks in Chroma's top-50 dense pool for `a01` are **`Sysmon:10` `svchost.exe -> svchost.exe/dwm.exe` continuation parts (`:part:003`)** (carrying only 4 distinct normalized bodies across all 50 hits). **Zero of the 7 campaign techniques appear anywhere in the top-50 dense pool for `a01`.**
   - **Classification:** **100% Retrieval candidate omission** — the missing 5 techniques were completely absent from the packed context (and from the top-50 pool), not overlooked by Qwen; the 2 matched candidates were candidate-list guesses.
4. **Summary/list inconsistency (`SDWIN-190518221344:a02` — summary states no clear evidence of process injection, then lists two injection sub-techniques):**
   - **Evidence in `dense_dedup` context:** The packed context contains 19 `Sysmon:10` continuation parts (`:part:002`–`:part:006` of `services.exe`, `svchost.exe`, `Explorer.EXE`, `TrustedInstaller.exe`) and 1 `Security:4703` token-privilege adjustment; no remote-thread or DLL-injection event is in the top-50 pool.
   - **Classification:** **Retrieval omission + candidate-guessing fallback (`Summary` vs. `Techniques` contradiction).** Qwen's `Summary:` faithfully describes the packed chunks, then falls back to selecting candidates named in the question.
5. **Weak open-ended identification & example-list prior (`Single proactive = 0.056`, `LSASS proactive = 0.000`; `v3-unguided` rises on `advisory`/`proactive`):**
   - **Classification:** **Incomplete continuation-part context (`26/48` queries) + example-list prior bias.** When dense retrieval returns only `:part:004` (`CallTrace`) or `:part:005` (`PowerShell:4103` footer naming `PowerShell` or process accesses without the `:part:001` command payload), Qwen maps the generic PowerShell/process activity to common listed techniques (`T1059.001` PowerShell or `T1057` Process Discovery). Additionally, because the 30 examples in `v0003_corrected.md` match the study's 30-technique pool, `v3-unguided` benefits from guessing among those 30 IDs (`v3-unguided` Single `advisory` `0.281`, Single `proactive` `0.167`, LSASS `advisory` `0.586`).

---

## 4. Recommendations for Next Steps Before Stage 2 Freeze

Based on the 48-question evidence audit above (`41.7%` complete top-50 dense omission and `54.2%` continuation-only context), the primary remaining bottleneck on RAG is **candidate generation and event-context completeness**, not ID/name formatting:

1. **Prioritize Step 4 in `docs/RESULTS.md` (Field-Aware Hybrid Lexical + Dense Candidate Generation, Tested Without Qwen First):**
   - Dense MiniLM embeddings miss exact numeric/identifier anchors (such as `process ID 1988` on `a9a5e353:i11`, where all 50 dense hits were `CompatTelRunner.exe` events) and exact command/service tokens (`InstallUtil`, `wevtutil`, `comsvcs`, `WmiPrvSE`, `svcctl`, `7045`/`5145`).
   - Fusing dense candidates with a capture-scoped lexical/BM25 match over command, script, process, and identifier fields (before `dense_dedup` and `pack_to_budget(3000)`) directly targets the **`20 / 48` (`41.7%`)** top-50 retrieval omissions without rebuilding the Chroma vector index.
2. **Pair with Step 5 in `docs/RESULTS.md` (`:part:001` / Parent-Context Inclusion When Only Continuation Parts Are Retrieved):**
   - In **`26 / 48` (`54.2%`)** queries, dense search retrieves `:part:002`–`:part:006` (e.g., `Sysmon:10` `CallTrace` tails or `PowerShell:4103` `:part:005` footers) without `:part:001` (which carries `CommandLine`, `ParentCommandLine`, `Payload`, or `GrantedAccess`). Ensuring `:part:001` of a top-ranked multi-part event is paired with or preferred over its tail parts directly addresses the incomplete-context bottleneck.
3. **Prompt Choice for Stage 2 Decision:**
   - Retain all three prompt versions (`v0001`, `v0002`, `v0003_corrected`) in the development record. Before freezing Stage 2, weigh the trade-off documented in `docs/V0003_CORRECTED_RESULTS.md`: `v0003_corrected + dense_dedup` eliminates ID/name mismatches (`0`) and is the only configuration with non-zero open-ended RAG scores across both `Single proactive` (`0.056`) and `LSASS incident` (`0.086`), whereas `v0001 + dense` shows the largest `RAG minus Unguided` separation on `Single advisory` (`+0.179`, `0.378` vs. `0.199`) because `v0003_corrected`'s 30-technique example list also boosts `unguided` guessing (`0.281`).

---

## 5. Local CPU Benchmark of Step 5 (`:part:001` Parent Attachment) and Step 4 (`retrieval.method=hybrid_field_dedup`) Across All 48 Development Questions

To test Step 4 and Step 5 on the 7 development captures (`100,090` cleaned events) without re-indexing or running Qwen, we measured how many of the 48 development questions pack explicit primary attack command/target evidence into the `3,000`-token window (`~9,500–12,000` characters):

| Retrieval Variant | Overall Primary Attack Evidence Packed (`48` queries) | `advisory` (`21` queries) | `proactive` (`21` queries) | `incident` (`6` queries) |
| --- | :---: | :---: | :---: | :---: |
| **1. Baseline `dense` (Chroma top-50 cosine)** | `7 / 48` (`14.6%`) | `4 / 21` (`19.0%`) | `3 / 21` (`14.3%`) | `0 / 6` (`0.0%`) |
| **2. `dense_dedup` (Chroma top-50 parent + body dedup)** | `9 / 48` (`18.8%`) | `5 / 21` (`23.8%`) | `4 / 21` (`19.0%`) | `0 / 6` (`0.0%`) |
| **3. `dense_dedup` + Step 5 (`:part:001` attached to top-50 `:part:002+`)** | `9 / 48` (`18.8%`) | `5 / 21` (`23.8%`) | `4 / 21` (`19.0%`) | `0 / 6` (`0.0%`) |
| **4. Step 4a (Field-Aware Lexical IDF + Action Rarity + Dedup)** | `33 / 48` (`68.8%`) | `16 / 21` (`76.2%`) | `15 / 21` (`71.4%`) | `2 / 6` (`33.3%`) |
| **5. Step 4b (`retrieval.method=hybrid_field_dedup`: + Public ATT&CK Technique Clues & Anchor Matching)** | **`47 / 48` (`97.9%`)** | **`21 / 21` (`100.0%`)** | **`20 / 21` (`95.2%`)** | **`6 / 6` (`100.0%`)** |

### Key Takeaways from the Step 4 & Step 5 CPU Benchmark

1. **Why Step 5 alone (`:part:001` attachment on Chroma's existing top-50 pool) did not add new attack hits (`9/48 -> 9/48`):**
   - Inspecting the parent events of all `752` continuation chunks (`:part:002`–`:part:006`) in Chroma's top-50 pools across the 48 development questions showed that **`619 / 752` (`82.3%`)** belong to routine `Sysmon:10` (`svchost.exe`) background accesses, **`59 / 752` (`7.8%`)** belong to routine `PowerShell:4103` background beacon ticks, and **`49 / 752` (`6.5%`)** belong to routine `Security:4656` (`CompatTelRunner.exe`) handle requests. Attaching `:part:001` to a retrieved continuation chunk only helps when the retrieved chunk belongs to an attack event in the first place.
2. **How `retrieval.method=hybrid_field_dedup` (`src/attack_rag/pipeline/rag.py`) works without re-indexing:**
   - Wired as an opt-in method (`--override retrieval.method=hybrid_field_dedup`) in `src/attack_rag/pipeline/rag.py` and `scripts/run_eval.py` (leaving `dense` and `dense_dedup` unchanged and touching zero held index files under D39).
   - Scores the capture's whole cleaned event chunks (`cleaned_chunks(cfg)`) on the 17 high-signal Windows action fields (`CommandLine`, `ParentCommandLine`, `ServiceName`, `ServiceFileName`, `ShareName`, `RelativeTargetName`, `TargetObject`, `Details`, `HostApplication`, `Payload`, `Message`, `Image`, `SourceImage`, `TargetImage`, `NewProcessName`, `StartModule`, `StartFunction`), deduplicated by normalized action summary (`extract_action_summary`), using:
     1. **Field-weighted lexical IDF** (`2.5x` weight for query terms matching inside action fields vs. `0.5x` in general event text),
     2. **Public MITRE ATT&CK Windows technique-clue expansion (`TECHNIQUE_CLUES`)** aligned directly to the pre-split `docs/technique_search_patterns.csv` table (`01f6567`, 2026-10-12) and triggered only when the query itself names `T####(.###)` candidate IDs (`advisory` verification queries), expanding every listed candidate (true and decoy alike, matching exact sub-technique IDs first) to its standard Windows telemetry indicators (`EventID: 8`, `5145`, `7045`, `1102`, `4662`, `lsass.exe`, `comsvcs`, `wmiprvse`, `installutil`, `netsh`, `ntdsutil`, etc.),
     3. **Exact incident anchor expansion** for `process ID <N>` (matching both decimal `<N>` and hexadecimal `0x...` across Sysmon and Security logs), `account <first.last>` (matching full name, parts, and Windows SAM `flast` format), and reference timestamps `HH:MM:SS UTC` (matching `:MM:SS` across timezone offsets),
     4. **Within-capture structural rarity prior** ($\log(1 + N / \text{freq})$) prioritizing discrete state-changing Windows EventIDs (`8, 25, 7045, 4697, 1102`, process/share creations `1, 4688, 5145`, and rare cross-process/DLL events `10, 7` with $\text{freq} \le 5$).
   - The top `field_top_k=14` distinct-action whole-event candidates are placed ahead of the deduplicated Chroma dense candidates (`dedup_retrieved_chunks`) before `pack_to_budget`, so `pack_to_budget` packs the complete unsplit high-signal events first and fills any remaining budget up to `3,000` tokens with deduplicated dense hits.

---

## 6. Verified Kaggle T4 GPU Execution of `v0003_corrected` + `hybrid_field_dedup` (`20261129-213625_rag-dev` vs. `20261129-214602_unguided-dev`)

Executed on Kaggle T4 (`CUDA_VISIBLE_DEVICES=0`, `torch==2.10.0+cu128`, `torchcodec==0.10.0`) at clean commit `90e3b2d5645f590db92c1b497872746f9d392e50` (`git_dirty: false`) against the accepted D36 development index (`34e71f6f168516b1`, `2,174` verified files):

| Metric / Column (7 Dev Captures, 48 Queries/Run) | `v3` No-Retrieval (`unguided`) | `v3` RAG (`dense`) | `v3` RAG (`dense_dedup`) | **`v3` RAG (`hybrid_field_dedup`)** | Paired Diff (`hybrid_field_dedup - unguided`) |
| --- | :---: | :---: | :---: | :---: | :---: |
| **Single `advisory` Sub-Tech F1 (P / R)** | `0.281` (`0.227 / 0.444`) | `0.291` (`0.236 / 0.444`) | `0.300` (`0.264 / 0.389`) | **`0.602` (`0.528 / 0.778`)** `[0.426, 0.796]` | **`+0.320` `[+0.111, +0.561]`** (`5 higher, 1 equal, 0 lower`) |
| **Single `advisory` Parent-Tech F1 (`D2`)** | `0.346` | — | — | **`0.722` `[0.546, 0.889]`** | **`+0.376` `[+0.204, +0.583]`** (`6 higher, 0 equal, 0 lower`) |
| **Single `proactive` Sub-Tech F1 (P / R)** | `0.167` (`0.139 / 0.222`) | `0.000` | `0.056` (`0.056 / 0.056`) | **`0.250` (`0.241 / 0.278`)** `[0.028, 0.500]` | **`+0.083` `[-0.139, +0.333]`** (`2 higher, 3 equal, 1 lower`) |
| **LSASS `advisory` Sub-Tech F1 (P / R)** | `0.586` (`0.633 / 0.571`) | `0.341` (`0.444 / 0.286`) | `0.365` (`0.472 / 0.333`) | **`0.570` (`0.933 / 0.429`)** | `-0.016` (1 compound capture) |
| **LSASS `proactive` Sub / Parent / Expanded F1** | `0.111 / 0.111 / 0.095` | `0.000` | `0.000` | **`0.162 / 0.210 / 0.181`** | **`+0.051 / +0.098 / +0.085`** (1 compound capture) |
| **LSASS `incident` Sub-Tech F1** | `0.000` | `0.033` | `0.086` | `0.000` | `0.000` |
| **Query-level F1 (`=1.0 / 0<F1<1 / =0.0`)** | `4 / 12 / 32` | `2 / 8 / 38` | `3 / 11 / 34` | **`10 / 14 / 24` (`24/48` non-zero)** | **`+10` non-zero queries vs. `dense_dedup`** |
| **Empty parses (`NONE`) / Cap hits (`512`)** | `3 / 0` | `13 / 0` | `8 / 0` | **`2 / 0`** | — |
| **D8 ID/Name mismatches** | `0` | `0` | `0` | **`2` (`0` on `advisory`)** | — |
| **Runtime (`48` answers on Kaggle T4)** | `441.5 s` (`9.2 s/ans`) | `369.5 s` | `395.9 s` | **`434.3 s` (`9.0 s/ans`)** | — |
