# Decision log

Status values: **settled** (in the proposal), **adopted** (used in the scaffold, confirm with your teammate),
**proposed** (needs a team decision), **open**. Record the date and outcome once decided. Do not delete superseded
entries, mark them.

| ID | Decision | Status | Notes |
| --- | --- | --- | --- |
| D0 | Dataset: Mordor/OTRF. BOTS dropped (about 16 GB against the roughly 10 GB retrieval guidance). | settled | Proposal Section 5 |
| D0b | Vector store Chroma, embeddings local, model choice open (Qwen3-Embedding-0.6B or all-MiniLM-L6-v2) | settled | Proposal Section 5 |
| D0c | One model-independent generation interface | settled | Implemented in `llm/base.py` |
| D1 | Evaluation unit: set of technique IDs per (query, capture) against that capture's `attack_mappings` | settled | Proposal Sections 7 and 10. Confirm the schema on real files in the trial. |
| D4 | Leakage rule: nothing label-derived in the index or prompts (technique, tactics, title, description, tags, path) | settled | Proposal Section 10. Enforced by `validate_chunks`. |
| D7 | Frozen vs tuned comparison uses the same base model, dataset, queries, and retrieval setup | settled | Proposal Sections 2 and 5 |
| D11a | Base model Qwen2.5-7B-Instruct, run locally | settled | Proposal Section 5 |
| D11b | Final model size, and whether to pilot on a smaller Qwen | open | Handbook: a smaller model with more conditions beats a bigger model with one. Decide after trial timings. |
| D12 | No-retrieval arm sees the query plus a seeded, fixed-budget sample of raw events, budget matched to the RAG arm | adopted | Option A. Option B (query only) can be added as a floor. Needed because the claim is RAG vs unguided prompting. |
| D13 | Scope tiers: must, conditional, cut first (see WORKPLAN) | proposed | Handbook warns against stapled ideas |
| D14 | Evaluation queries never contain technique names or descriptions | proposed | Otherwise the query leaks the answer, even without logs |
| D15 | Contamination controls: no capture ids or metadata in prompts, label-shuffle control, hand review of 10 outputs, limitation stated in proposal Section 7 | proposed | Cannot verify what Qwen saw in pretraining |
| D16 | Variance and ablation: bootstrap intervals over queries or captures, one retrieval ablation run through config overrides | proposed | Handbook rubric for benchmark studies expects both |
| D17 | Quantization identical across all arms | proposed | A different quantization would confound the tuning comparison |
| D5 | Freeze splits before prompt iteration. Split by capture. Add a train split only if tuning proceeds. Use test once per frozen configuration. | proposed | |
| D6 | Whoever builds the evaluation queries does not iterate on prompts | proposed | Proposal Section 9 states the rationale, owners to be confirmed |
| D2 | Match at technique level, sub-technique level, or report both | open | Proposal Section 7 lists this as open |
| D3 | Aggregation: micro vs macro. Resample by query or by capture in the bootstrap. | open | Queries on one capture are not independent |
| D8 | Technique resolution: model emits IDs (validate against ATT&CK list) or separate lookup step | open | |
| D9 | Chunking policy: event, time window, or process tree | open | Decide after the audit |
| D10 | External comparison to the 82% and 19% figures | open | Check what metric and dataset the underlying studies used. Set-based F1 and "accuracy" differ. 2026-09-27: not found in [1] (Habibzadeh et al.); [2] (Chen et al.) could not be accessed to confirm. Find the page and underlying study before the proposal is submitted, or drop the comparison. |
| D18 | Keyword baseline design: term matching against technique names and descriptions, or a simple classifier on dev captures only | open | Must be a fair baseline a reviewer would accept |
| D19 | Reference environment for all reported results: Kaggle, one accelerator type, one GPU per job. Local machines are for code and GPU-free work. | adopted | Chosen by Michel to avoid maintaining different environments. Confirm with Michael and Xin. Reopen if the trial shows install failures or unusable timing. Not chosen: Colab, local GPU (12 GB, and Michael's hardware unknown). 2026-09-27: Kaggle offers T4 x2 as its only GPU accelerator, so the reference type is T4, one GPU per job. Clone, install and tests passed on a CPU session. GPU session untested. |
| D20 | Environment control: lock file written from the environment after a successful trial run, manifest records packages, commit, GPU and `git_dirty`, results valid only from clean-tree runs on the reference platform | adopted | Nothing is pinned before the trial, because a pin does not show that a set of versions works |
| D21 | Session state lives in `docs/handoff.md`, at two levels: team status against the workplan (next steps with owners, status per member) and individual working logs. Updated at the end of each working session. Decisions stay in this file. Repository docs take precedence over chat history and notes kept elsewhere. | adopted | Chosen by Michel 2026-09-27. Confirm with Michael and Xin. |
| D22 | Identifier replacement: replace distinctive user, host and domain names (for example wardog, WORKSTATION5, the lab domain) with consistent neutral stand-ins in every event field and every query, before chunking. Not removal: the names link events and serve as incident anchors. | open | Raised 2026-09-27 in the trial query review. Reason: the names are tied to the public OTRF dataset, so a model may recall the capture instead of reading evidence (extends D15). Must be complete (paths, SIDs, Message text) or it leaves partial cues. Effect size unknown; measure by running a subsample with and without replacement. **Decide when the ingest module is designed (Weeks 5 to 7), before the first full index is built and before the test split is frozen (D5).** Not needed for the trial. |
| D23 | Advisory scoring of answers outside the candidate set: ignore them (pure verification) or count them as false positives | open | Raised 2026-09-27 (trial query A8). **Decide before the evaluation runner is written (Weeks 5 to 7).** |
| D24 | Label completeness for proactive and incident queries: score against the dataset label only, or against the label plus techniques a person has verified in the events (for example PowerShell and rundll32 in SDWIN-201018195009) | open | Raised 2026-09-27 (trial query P1). Same human judgement already used to exclude decoys. **Decide during the dataset audit, before the test split is frozen (D5).** |
| D25 | Incident anchors: (a) a selection rule that does not depend on anyone who has read the answer, for example anchors drawn from the capture's identifiers by code, or chosen by a team member who has not seen the events; (b) the anchor type (user, process, time, host) recorded with every query, with results split by anchor type | open | Raised 2026-09-27 in the trial query review. In the trial, the anchors in `prompts/query_generation/v0001.md` were chosen by a drafter who had read the events, and two of them point almost straight at the attack: process 4824 (the attacking process) and 07:50:06 (the second the dump was written). Acceptable for the trial. **Decide before generating queries for the full study (Weeks 5 to 7), before the test split is frozen (D5).** |
