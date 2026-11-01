# AI assistance log

## Rules for this project (Project Brief and Handbook)

The syllabus AI rule covers assignments. The project has its own rule.

- Allowed: coding, debugging, reading papers, improving writing.
- Required: a short paragraph in the report appendix naming the tools and what each was used for.
- An LLM that is part of the method (Qwen, and any LLM used to write evaluation queries) is described in the Method section.
- Prohibited: submitting anything unchecked. A made-up citation, an invented number, or a method you cannot explain counts as academic fraud.
- Every reference an AI tool gives must be checked against the source.
- Making up results or reporting only the runs that worked falls under Regulation A-4. Keep failed runs.

## Working practice

1. AI may draft. A person runs and reads the code before it is committed.
2. The other team member reviews every pull request, and each of us must be able to explain all of the code.
3. Each PR description says which AI tool was used and for what.
4. Add a row below when an AI tool contributes. Use it to write the appendix paragraph.

## Log

| Date | Person | Tool | Used for | Checked by |
| --- | --- | --- | --- | --- |
| 2026-11-01 | Xin | OpenAI Codex | Distinguished historical trial chunking from current cleaned-expanded-v1 policy; added PIPELINE_STATUS and navigation links. | Compared with implemented adapter/splitter and local index checkpoints; full build still running at the recorded snapshot. |
| 2026-11-01 | Xin | OpenAI Codex | Adapted chunking to cleaned envelopes and expanded policy; added pinned-model, batched/resumable Chroma ingestion and integration tests. | Rebuilt 798,782 cleaned events, validated formatting across all 66 captures; fixture/trial vectors indexed and reopened. Full index status is recorded separately. Human review pending. |
| 2026-10-25 | Xin | OpenAI Codex | Reviewed four supplied RAG transcripts and mapped themes, qualifications and research priorities into PIPELINE_LIMITATIONS.md. | Compared with current pilot; contextual retrieval percentage and Matryoshka requirement checked against primary sources. Video playback not independently verified. |
| 2026-10-25 | Xin | OpenAI Codex | Expanded the draft cleaned-event specification with suggested defaults, per-choice examples and a representative integration-fixture request. | Documentation only; proposals are not adopted cleaning rules and no fixture data or adapter was generated. |
| 2026-10-25 | Xin | OpenAI Codex | Added research-prototype scope/limitations document and README/setup notices after inspecting implementation. | Claims grounded in current code and pilot findings; supplied YouTube playlist could not be retrieved and was not used as evidence. |
| 2026-10-25 | Xin | OpenAI Codex | Reviewed team updates and drafted cleaned-event handoff with multi-file provenance, explicit open decisions and acceptance checks. | Compared with existing schemas and cleaning proposal; draft only, pending Michael/Xin review. |
| 2026-10-11 | Xin | OpenAI Codex | Wrote teammate local pipeline setup guide for Mac/Linux and Windows; linked from READMEs. | Commands checked against current scripts and local environment; Windows instructions not executed. |
| 2026-10-11 | Xin | OpenAI Codex | Implemented pretrained embedding inference with length guard, persistent cosine Chroma store, scoped retrieval, pilot runner and tests. | 418 vectors indexed/reopened; replay count unchanged; P1/I3 top-5 outputs inspected and poor evidence selection recorded. 56 tests passed, 1 existing expected failure. Human review pending. |
| 2026-10-11 | Xin | OpenAI Codex | Recorded the pilot chunking exercise in pipeline NOTES, added complete v2 split examples, and cross-linked policy/results. | Split texts and token counts taken directly from generated chunks and independent audit; documentation checked against those outputs. |
| 2026-10-11 | Xin | OpenAI Codex | Implemented token-bounded event splitting, repeated context, part/source-span provenance and tests; updated policy to trial-event-v2. | 184 events reconstructed exactly; 418 final chunks independently audited at 73–256 tokens, zero oversized. 53 tests passed, 1 existing expected failure. Human review pending. |
| 2026-10-11 | Xin | OpenAI Codex | Recorded Xin's agreed overflow-handling direction: split oversized events, preserve source references/context, and repeat token/evidence checks before indexing. | Documentation only; splitting implementation and verification remain pending. |
| 2026-10-11 | Xin | OpenAI Codex | Added and ran `scripts/audit_chunk_tokens.py`; recorded actual MiniLM input lengths and overflow findings. | All 184 chunks tokenized without truncation; 74 exceed configured 256-token limit. No vectors/index created; overflow policy pending. |
| 2026-10-11 | Xin | OpenAI Codex | Added three complete raw-event/chunk pairs in `notebooks/rag_pipeline/CHUNKING_EXAMPLES.md` (originally EXAMPLES.md; renamed for clarity) with provenance, field explanations and limitations. | Examples extracted directly from verified trial logs and current formatter; paired content checked before publication. |
| 2026-10-11 | Xin | OpenAI Codex | Documented incomplete-sequence retrieval and embedding-length limitations in `docs/CHUNKING_POLICY.md`. | Character sizes checked from the 184 generated chunks; tokenizer measurement remains pending. |
| 2026-10-11 | Xin | OpenAI Codex | Created `docs/CHUNKING_POLICY.md` and linked it from the pipeline walkthrough. | Policy checked against current chunker and recorded preview/test results; pending team review. |
| 2026-10-11 | Xin | OpenAI Codex | Inspected trial field schemas; implemented provisional one-event chunks, explicit Windows field policy, preview exporter and tests. | All 184 trial events formatted; representative process, DLL, access and file evidence inspected. Automated tests run; final chunking policy and human review pending. |
| 2026-10-11 | Xin | OpenAI Codex | Implemented the JSON Lines trial parser, pinned/checksummed trial downloader, parser tests and milestone notes. | Download checksum and 184-event count verified; 42 tests passed, 1 existing expected failure. Pending human code review. |
| 2026-10-11 | Xin | OpenAI Codex | Drafted `notebooks/rag_pipeline/README.md` from trial artifacts and our pipeline discussion; added a repository layout pointer. | Trial facts checked against committed README and NOTES; documentation only, pending team review. |
| 2026-09-19 | Michel | Claude | Repository layout, interface contracts, stubs with docstrings, config and run-manifest infrastructure, response-cache key, planning documents, tests for that infrastructure. Pipeline logic (parsing, chunking, retrieval, prompting, technique resolution, baseline, metrics, evaluation runner) left unwritten by choice. | Tests run (27 passed, 5 expected-fail). Claims about labels checked against OTRF metadata docs. To be reviewed by Michael. |
| 2026-09-19 | Michel | Claude | Environment tooling: package-version helper, lock-file generator, GPU-host setup script (syntax checked only, not run on Kaggle), manifest extension, Kaggle runbook, tests for these. Kaggle-specific details in the runbook are marked (verify). | Tests run (32 passed, 5 expected-fail). Setup script and runbook untested on Kaggle. To be reviewed by Michael. |
| 2026-09-27 | Michel | Claude | Handoff file and decision-log updates; trial support (dataset download commands with checksums, Excel view of the capture, trace of the six attack events); project primer; literature review of how sources wrote queries and of synthetic query generation; query method (primer Section 6); 30 LLM-drafted trial queries with seeded decoys and automated leakage checks (`notebooks/trial/queries_generated.*`). | Checksums matched on Michel's machine. Citations for the query method checked against paper pages through a fetch tool, not full reading; section numbers to confirm. Claude-drafted trial queries superseded by the reviewed ChatGPT set; kept for comparison. To be reviewed by Michael and Xin. |
| 2026-09-27 | Michel | ChatGPT (GPT-5.6 Sol) | Drafted 30 trial evaluation queries from `prompts/query_generation/v0001.md`, without access to the capture's events, labels or metadata. Raw output in `notebooks/trial/queries_chatgpt_raw.md`. Part of the method: to be described in the report's Method section. | Automated leakage checks passed (no forbidden terms, no ATT&CK description overlap). Reviewed by Michel 2026-09-27: 23 accepted (8 with edits), 7 rejected; edited wording re-checked. Record in `notebooks/trial/queries_chatgpt_review.json`. |
| 2026-09-28 | Michel | Claude | Trial steps 5 and 6: prototype and recommendation for the keyword baseline design (D18), `step5_keyword_baseline.py`, `set_prf`, `step6_qwen_timing.py`, Kaggle notebook cells, lock file capture, NOTES.md and decision-log entries, KAGGLE.md fixes, handoff update. | Baseline and tests run on Michel's machine (same numbers, 36 passed). Timing script run on Kaggle by Michel; figures transcribed from its output and JSON record. Baseline design chosen after seeing prototype results, stated in NOTES.md and D18. To be reviewed by Michael and Xin. |
