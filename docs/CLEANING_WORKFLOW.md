# Data cleaning workflow: proposal for Michael

Proposed by Michel, 2026-10-11, for Michael (cleaning lead) to accept, change or reject. Nothing here is implemented.
It turns the 66 committed captures (`docs/DATA_SELECTION.md`) into clean, traceable events that Xin's chunker and the
keyword baseline can both read. Numbers come from `scripts/profile_otrf_data.py`, which prints pooled counts only.

---

## 1. What the data looks like

| Finding (pooled over all 66 captures) | Count | Why it matters |
| --- | --- | --- |
| Zip files / JSON files inside them | 77 / 91 | 14 zips hold several JSON files. Xin's trial downloader assumes one. |
| Lines (events) | 831,637 | The trial had 184. |
| Exact duplicate lines within a file | 32,841 (about 4%) | Repeated evidence crowds out other chunks in retrieval. |
| JSON files with invalid UTF-8 bytes | 14 of 91 | The current parser stops on the first bad byte. |
| Lines that are not valid JSON | 14, in 4 captures | The current parser raises on them. |
| Distinct field names | 380 | Xin's formatter has a reviewed allowlist for the trial's 88 and raises on any other. |
| Distinct (Channel, EventID) types | 237 | The formatter accepts about 17. |
| Timestamp fields | TimeCreated (591k), @timestamp (828k), UtcTime (697k), EventTime (240k) | No single field is present everywhere. |
| Channel spelled `security` (lower case) | 6,181 events | Same channel as `Security`; filters and counts split it in two. |
| Collector fields `tags`, `host`, `port`, `@version`, `SourceModuleName` | 240,168 events | `tags` is always `["mordorDataset"]`: it names the dataset (contamination cue, D15). |
| Sysmon event 10 (process access) | 402,625 (48%) | The largest source of volume, and also the main evidence for LSASS dumping. |
| Event size | median 2,240 characters, max 45,336 | PowerShell script-block and Message text can be very long. |

## 2. Principles

1. **Keep the raw files untouched.** Cleaning writes to `data/processed/` (not committed) and can be rerun from scratch.
2. **Every cleaned event traces back** to capture, file, JSON member and line.
3. **No step uses labels.** Cleaning code never opens `data/labels/` (D4).
4. **Rules are designed from structure and volume, not from knowing where the attack is.** A filter tuned by looking
   at attack events favours whichever system it was tuned against.
5. **One cleaned dataset feeds every arm** (keyword baseline, no-retrieval, RAG), so cleaning cannot explain a
   difference between them.
6. **Every step reports what it changed**, as counts per capture, in a cleaning report that is committed.

## 3. Proposed steps

| # | Step | What it does | Decision for Michael |
| --- | --- | --- | --- |
| 1 | Verify | `scripts/verify_otrf_data.py` against the manifest | None |
| 2 | Read | Every JSON member of every zip; invalid UTF-8 bytes replaced and counted; invalid JSON lines skipped and listed | Replace-and-count, or stop and inspect by hand? (14 files, 14 lines) |
| 3 | Provenance | Stable event key: `capture_id`, file, member, line. Extends Xin's `<capture_id>:line:<n>` format, which has no room for several files | Key format; agree it with Xin since the chunker uses it |
| 4 | Normalise | Channel case; one canonical timestamp field (raw ones kept); EventID as integer; host names as written | Which timestamp wins when several are present |
| 5 | Strip collector fields | Drop `tags`, `host`, `port`, `@version` and `SourceModuleName`, which the collection pipeline added to 240,168 events (`tags`, `host` and `SourceModuleName` each hold a single constant value) | Others may qualify (for example `EventTypeOrignal`, not yet checked); confirm after the field inventory (step 7) |
| 6 | Deduplicate | Remove exact duplicate events within a file, keep the first, count the rest | Exact only now; near-duplicates later if needed |
| 7 | Field and event-type inventory | Pooled list of the 380 fields and 237 event types with counts; sort each into keep, drop or review | Extends Xin's allowlist in `chunk.py`; Xin should review |
| 8 | Volume control | Optional. Candidates: cap very long fields, collapse runs of identical process-access events | See Section 4 before choosing anything |
| 9 | Identifier replacement | Replace lab user, host and domain names with neutral stand-ins (D22) | D22 is open; decide here, before the index is built |
| 10 | Write and report | One cleaned JSONL per capture in `data/processed/otrf/`; cleaning report with counts per step and capture | Report format |
| 11 | Check | Tests on small fixtures; counts reconcile (in = out + dropped, per step); a second run gives identical output | None |

Steps 1 to 7 and 10 to 11 are mechanical and low-risk. Steps 8 and 9 change what evidence the systems see and need
a team decision.

## 4. The risky step: volume control

The obvious target is Sysmon event 10, half of all events. It is also where LSASS dumping shows up (a process opening
lsass.exe). A filter that drops "noisy" process-access events could delete the evidence for our largest family, or
keep it only because someone knew to look for it. Two options:

- **No volume filtering.** Rely on deduplication and on retrieval to find the evidence. Simplest and safest. Retrieval
  has a harder job, and embedding cost grows (about 1.9 million chunks at the pilot's rate).
- **Volume rules defined without looking at attack events**, for example collapsing identical source/target/access
  triples within a short time window into one event with a count. Write the rule from the event schema, check it on
  the trial capture only, then freeze it before any other capture is inspected.

Proposed: start with no volume filtering, measure the chunk count after steps 1 to 7, and revisit only if embedding
time or retrieval quality requires it.

## 5. Who sees what

Michel builds the evaluation queries, so he should not read individual cleaned events or per-capture breakdowns by
event type (D6, D25). Pooled profiles and per-capture counts (events in, events out) are fine. Michael and Xin work
on the events freely.

## 6. Open decisions this touches

D9 (chunking), D22 (identifier replacement), D24 (labels not visible in logs), D28 (several files per capture).
Settle D22 and D28 before the first full index is built.
