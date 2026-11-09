# Timestamp offsets (D36, option A)

Written 2026-11-08 by Michel, drafted with an AI assistant. D36 option A adopted for pipeline
implementation after Xin reported agreement with Michel on 2026-11-08. Michael owns the cleaner.
Kaggle migration acceptance is tracked separately in [PIPELINE_STATUS](PIPELINE_STATUS.md).

## Problem

Sysmon events carry `UtcTime`, which is true UTC. Other channels carry `@timestamp`, which the earlier cleaner rule
took as UTC. In part of the data `@timestamp` is local time labelled `Z`, so it runs a whole number of hours behind
`UtcTime`. Using it as UTC puts non-Sysmon events hours away from the Sysmon events of the same host.

## Method

`scripts/measure_timestamp_offsets.py` reads `data/raw/otrf` (MANIFEST `capture_id` and `file` only) and writes
`configs/timestamp_offsets.json`. For each Sysmon event with both fields, gap = `@timestamp` minus `UtcTime`.
Per (capture, host), an offset is accepted only if:

| Rule | Threshold |
| --- | --- |
| Sysmon events whose gap lies within 60 s of a whole number of hours | at least 95% |
| Of those, share at the single dominant hour | at least 99% |
| Dominant hour | within +-14 |

The thresholds were set before the run. The correction applied is `-3600 * dominant_hour` seconds.

## Result (66 captures, 139 capture-hosts)

| Outcome | Hosts | Non-Sysmon events with @timestamp |
| --- | --- | --- |
| Accepted at 0 h | 89 | 81,446 |
| Accepted at -7 h (6), -4 h (8), +8 h (1) | 15 | 11,462 (10,691 shifted in the cleaned output; the 771 difference was not examined) |
| Rejected, no Sysmon on the host | 22 | 8,903 null |
| Rejected, Sysmon @timestamp not on an hour grid | 2 | 1,694 null |
| Rejected, constant -19 h (outside +-14) | 11 | 28,975 null |

39,572 of 132,480 events (30%) end with a null canonical time.

## Validation

Security 4688 events are matched to Sysmon event 1 on (process id, image) and compared. This is a different channel
from the one that defined the offset.

- 15 hosts with a non-zero offset: 168 of 168 matched events are within 2 s after correction, 0 of 168 before. The same
  168 hold on the cleaned output from `clean_capture_archive`.
- 89 zero-offset hosts: 100 of 131 within 2 s, identical before and after. The 31 misses were not examined.

## Limits

- Evidence for each corrected host is the Sysmon events of that host. A host whose non-Sysmon channels run on a
  different clock from its own Sysmon events would be mis-corrected, and only the 4688 check speaks to this.
- 14 of the 15 non-zero hosts have 4688 matches. One has none, so its correction rests on the Sysmon gap alone.
- The 11 hosts at -19 h are constant but not a plausible time zone offset. They are left null. Validating them on
  4688 is a separate decision, since the rules above were fixed first.
- A capture that spans a clock change would show a second hour. The 99% rule rejects it only if the second hour
  holds more than 1% of events.
- Frozen query windows use `@timestamp`. Whether they agree with the canonical time in the 15 offset captures is not examined.
- Canonical time is index metadata. Retained evidence text carries the original timestamp fields.
- Existing cleaned data and index metadata predate this rule and need regenerating.
  The versioned migration below reuses vectors only if every regenerated part ID, text
  and non-time metadata field matches; it verifies vectors remain bit-for-bit unchanged.
  A mismatch stops the migration, rather than silently reusing a stale embedding.

## Reproduce

```text
python scripts/measure_timestamp_offsets.py     # about 40 s, rewrites configs/timestamp_offsets.json
python scripts/clean_otrf_data.py               # applies the table
pytest tests/test_timestamp_offsets.py
```

## Apply to the saved development index

Implementation checkpoint (2026-11-08 ET): the separate seven-dev index was created
at `2a33fae`, with 100,090 events / 276,228 parts and exact text/vector preservation.
Its opaque private backup was restored on Kaggle at `46ceb80`, with 2,174 matching file
hashes, seven capture audits / 192 searches and a five-hit smoke query. Use
[the D36 restore guide](KAGGLE_D36_RESTORE.md); no rebuild is needed for team use.
The older baseline is retained. Current tests passed locally and on Kaggle: 203 passed,
1 existing expected failure. Extended all-search rank/count qualification is tracked
in [the improvement log](RETRIEVAL_IMPROVEMENT_LOG.md); it is not an accuracy result.

In this dev subset, 250,208 part timestamps changed formatting only and 11,021 old
unsupported timestamps were removed; no non-zero measured host correction was applied.
This is not a new real-offset validation. 6,464 events remain unresolved and all remain
indexed. Original field conflicts are intentionally retained. Question windows and
model-visible raw time strings have not been reconciled by this migration.

Do not remeasure offsets on test data or regenerate all captures during development.
Use the committed offset table and regenerate only the seven development captures.
Keep the verified baseline Dataset/index unchanged; write a separate timestamp-policy
identity. Unknown canonical times are omitted from Chroma metadata, not replaced with
guessed values; the event itself is retained.

```text
python scripts/prepare_dev_captures.py --output-dir /NEW/cleaned-dev
python scripts/migrate_timestamp_index.py --source-index /RESTORED/7c4ed16a166a2f1c --input-dir /NEW/cleaned-dev --output-root /NEW/indexes --platform kaggle --device cuda:0 --verify-searches
```

Paths above are placeholders, not literal commands to run unchanged. The migration
requires the baseline's pinned packages, tokenizer revision, clean named commit and
one visible T4. It copies the baseline store, regenerates every chunk for comparison,
updates timestamp metadata only, checks deletions of unresolved timestamps and compares
48 frozen development questions at k=5/10/20/50 before/after. Ranking differences are
reported, not hidden or automatically interpreted as quality gains.

For Xin's private Kaggle run, `scripts/run_kaggle_timestamp_migration.py` orchestrates
setup, isolated Kaggle 2.2.5 client, explicit baseline version 1, checksums, migration,
immediate new private index backup, download verification, seven-capture validation,
restored query and a separate private checks backup. Supply `MIGRATION_KAGGLE_TOKEN`
from Kaggle Secrets in a child environment, never in arguments or source. Launch with
`--run-dir /kaggle/working/runs/NEW-RUN-NAME` from the pinned checkout. No collaborators
are added and no evidence should be printed into the shared notebook (D6).

This fixes accepted host-clock offsets in **canonical metadata**, not every timestamp
disagreement. Frozen question windows and original timestamp strings in evidence remain
unchanged. Do not introduce hard time filtering until their basis has been reconciled.
