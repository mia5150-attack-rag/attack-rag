# Decoy exclusion and incident anchors: method and results

How we decided, for each capture, which techniques may be offered as decoys in advisory questions, and how the
incident anchors for the LSASS campaigns were chosen. Both steps require reading the logs, which the person who
writes the evaluation queries (Michel) must not do (D6, D25), so they were done by an LLM workflow behind a firewall
and are verified by a human spot check.

Status: both passes run 2026-10-11; human spot check by Michael complete 2026-10-27 (`3c1d47b`), no corrections. Decisions: D32 (candidate lists), D25
(anchors). This document contains pooled results only and is safe for the query writer to read.

---

## 1. Why exclusions are needed

Advisory questions list candidate techniques: the true labels plus decoys (`QUERY_METHOD.md` section 6). If a decoy
actually happened in the capture, a correct "yes" is scored as wrong. So every technique that occurred must be
removed from that capture's decoy options. Errors are lopsided: wrongly excluding a technique only removes one decoy
option; wrongly keeping one can corrupt the score. The workflow therefore over-excludes when in doubt.

## 2. Bounding the task

- **Decoy pool** (`data/labels/otrf/decoy_pool.csv`): the 29 techniques labelled anywhere in the selection, excluding
  parent-only IDs (T1003, T1021, T1055, T1218) and the two LSASS-campaign labels that cannot appear in host logs
  (T1587.001, T1608.001). Decoys are drawn only from this pool, so near-misses come from our own families.
- **ATT&CK version**: IDs are mapped to the pinned mitre/cti commit 8543c5b, where T1562 has been revoked:
  T1562.002 is now T1685.001 and T1562.004 is now T1686. Labels, decoys and scoring all use the pinned IDs.
- **Evidence hints**: each pool entry describes what the technique looks like in Windows host logs (written from
  ATT&CK, not from any capture).

## 3. Workflow

| Step | What | Files |
| --- | --- | --- |
| 1 | Extract high-signal events per capture (process creation, PowerShell, process access, registry, files, network, logons, shares, services, WMI), each with a source reference; sections are capped | `scripts/extract_signal_events.py` → `data/processed/evidence/` (ignored) |
| 2 | Pass 1: for each capture, an LLM agent marks every pool technique not in the labels as present (with cited events), unsure, or absent | `prompts/decoy_exclusion/v0001.md` (6 captures, Claude Opus 5.5), `v0002.md` (60 captures, Claude Sonnet 5.5) → `exclusions/pass1/` |
| 3 | Pass 2: each "unsure" is settled by targeted searches of the full raw capture | `scripts/search_capture.py`, `prompts/decoy_exclusion/v0003.md` (Claude Sonnet 5.5) → `exclusions/pass2/` |
| 4 | Merge: excluded = present plus remaining unsure | `data/labels/otrf/decoy_exclusions.csv` |
| 5 | Anchors: an agent applies three fixed rules to the 7 LSASS campaigns and cites the events | `prompts/incident_anchors/v0001.md` → `data/labels/otrf/incident_anchors.csv` |
| 6 | Human spot check, using generic per-technique search patterns written from ATT&CK (independent of the agents' own searches) | `scripts/build_spot_check.py` → `data/labels/otrf/spot_check/spot_check_v1.xlsx`; `docs/technique_search_patterns.csv`, `scripts/check_technique.py`, `scripts/show_event.py` |
| 7 | Pooled results | `scripts/summarize_exclusions.py` |

**Firewall.** Agents wrote results straight to files and reported only counts. Nothing about any capture's content
was relayed to the query writer. The query wordings were frozen before any of this ran (D30), so nothing seen here
can reach them. Everything under `data/labels/` and `data/processed/` is off limits to the query writer.

**Validation, run on every output.** Each pool technique not in the capture's labels appears exactly once as
present, unsure or absent; every "present" cites at least one event; pass 2 keeps every pass-1 "present".

**Anchor rules** (fixed before the run): user = the account under which the attacker's first process runs; process =
the process ID of the first attacker-controlled process in the chain leading to the credential dump; time = the
timestamp of the first event in which an attacker-controlled process opens LSASS to read its memory. The three
anchors sit at different points of the attack, and anchor type is recorded with every query (D31).

## 4. Results (pooled)

| Measure | Pass 1 | Pass 2 (final) |
| --- | --- | --- |
| Judgements: present | 78 | 133 |
| Judgements: unsure (counted as excluded) | 648 | 26 |
| Judgements: absent | 1,090 | 1,657 |

- Pass 2 settled the pass-1 "unsure" judgements as 567 absent, 53 present and 26 still unsure. Two further unsure
  judgements became present without a logged resolution entry; they are excluded either way.
- 534 of the 648 pass-1 "unsure" judgements came from captures whose evidence summary was truncated, the main
  reason for the second pass.
- Eligible decoys per capture after exclusion: minimum 19, median 26, maximum 29. No capture is left without
  decoys. 7 captures have no same-family near-miss left; their decoys come from other families.
- Incident anchors: 21 of 21 assigned (user, process, time for each of the 7 campaigns); no rule failed.
- Spot check: complete 2026-10-27 (Michael, `3c1d47b`). No corrections to exclusions; all 21 anchors confirmed. 10 captures sampled with seed 5150 (2 LSASS campaigns, 8 single-technique), 83 exclusion
  judgements (all present and unsure, up to 5 absent resolved in pass 2 per capture) and all 21 anchors.

## 5. Deviations and limitations

- **Run history.** The first run (prompt v0001) let agents read raw captures; they wrote their own helper scripts
  and exhausted the session budget after 6 captures. Those 6 results are kept. Prompt v0002 restricted agents to
  the evidence file. Files of unclear origin written between 15:41 and 15:48 (before this workflow started) were
  moved unread to `data/processed/stray_2026-10-11/` and not used. In pass 2, one agent wrote one output file with
  an inline Python command instead of the file tool; content checks passed.
- **Two models.** Pass 1 used Claude Opus 5.5 for 6 captures and Claude Sonnet 5.5 for 60; pass 2 and the anchors
  used Claude Sonnet 5.5. The per-capture record says which.
- **Evidence summary.** Field and event filters plus section caps mean some evidence is not in the summary; pass 2
  compensates by searching the raw capture, but only for judgements pass 1 marked unsure. A pass-1 "absent" based on
  a truncated summary was not re-checked.
- **LLM judgement.** Exclusions are an LLM's reading of the logs, verified on a sample, not an exhaustive human audit.
  They affect only which decoys may be drawn; they never change the labels used for scoring (D24 stays open).
