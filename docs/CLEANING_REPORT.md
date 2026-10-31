# ATT&CK-RAG Data Cleansing Report: Workstream A Execution & Verification

**Author:** Michael Fowler (Data & Labels Lead, Workstream A)  
**Date:** October 31, 2026  
**Project:** MIA 5150 Course Project — ATT&CK-RAG  
**Team Members:** Michael Fowler, Michel Hebert, Xin Deng  
**Repository Branch:** `main` (Commits: [`26dbcc7`](https://github.com/mia5150-attack-rag/attack-rag/commit/26dbcc7), [`beab65e`](https://github.com/mia5150-attack-rag/attack-rag/commit/beab65e))  
**Governing Documents:** [`docs/CLEANING_WORKFLOW.md`](CLEANING_WORKFLOW.md), [`docs/CLEANED_EVENT_SPEC.md`](CLEANED_EVENT_SPEC.md), [`docs/DECISIONS.md`](DECISIONS.md)

---

## Executive Summary

The data cleansing pipeline for the ATT&CK-RAG project has completed execution across all **66 committed Mordor/OTRF Windows host captures** (77 ZIP archives, 91 archive members). All **831,623 raw lines** were processed and verified.

The cleansing operation achieved **100.0% count reconciliation across all 66 captures**, reducing volume by **32,841 duplicate events (3.95%)**, stripping **1,200,840 dataset contamination artifacts**, cataloguing **380 fields** and **200 event types**, and generating **798,782 clean, traceable event envelopes** in under **61 seconds**.

```text
Raw Archives (77 ZIPs / 831,623 lines)
  │
  ├── 1. SHA-256 Archive Integrity Verification (100% match against MANIFEST.csv)
  ├── 2. AppleDouble (__MACOSX) Isolation (14 resource forks safely skipped)
  ├── 3. In-Member Exact Deduplication (32,841 duplicate lines dropped, 3.95%)
  ├── 4. Collector Artifact Stripping (1,200,840 tags/host/port fields removed)
  ├── 5. Canonical Normalization (EventID -> int, Channel case, Timestamp precedence)
  └── 6. Deterministic Envelope Generation (sha256 provenance key)
  │
Cleaned Output (data/processed/otrf/)
  ├── 798,782 Retained Event Envelopes (cleaned-event-v1)
  ├── 0 Quarantined Lines (100% syntactically valid JSON/UTF-8)
  └── 66 / 66 Captures Reconciled (cleaning_report.json committed)
```

---

## 1. Raw Dataset Characteristics & Forensic Audit

### 1.1 Dataset Scope
The evaluation dataset consists of the curated OTRF selection defined in [`docs/DATA_SELECTION.md`](DATA_SELECTION.md):
- **Atomic Single-Technique Captures:** 59 captures across 6 major ATT&CK technique families (`T1003`, `T1021`, `T1047`, `T1055`, `T1218`, `T1562`).
- **Compound Multi-Technique Campaigns:** 7 LSASS credential dumping campaigns.
- **Physical Structure:** 77 ZIP archives containing 91 total members. Four captures (`SDWIN-220703123711`, `SDWIN-220708104215`, `SDWIN-220708104300`, `SDWIN-220803205800`) consist of 2 to 6 archive files each (Decision D28).

### 1.2 Resolution of the "14 Corrupt / Invalid Files"
Earlier repository profiling (`docs/CLEANING_WORKFLOW.md` Table 1) noted:
- *14 of 91 JSON files with invalid UTF-8 bytes*
- *14 lines in 4 captures that are not valid JSON*

**Forensic Investigation Finding:**  
A byte-level inspection revealed that **zero real log lines were corrupt**. The 14 problematic members were macOS **AppleDouble resource-fork files** (`__MACOSX/._*.json`, file sizes 120–311 bytes, AppleDouble magic bytes `\x00\x05\x16\x07`) inadvertently included when the OTRF dataset was originally archived on a Mac. 

The cleaner implements `is_apple_double()` to safely bypass resource forks, logging them in `report.skipped_non_log_members`. Across all 831,623 actual log lines, **100.0% parsed as valid UTF-8 and valid JSON**.

### 1.3 Collector Contamination Audit (Decision D15)
To prevent base-model contamination or dataset shortcuts:
- Exactly **240,168 events** carried top-level collector forwarding fields injected by the Azure Windows Event Collector (WEC) / NXLog pipeline.
- An exhaustive audit of the `tags` field confirmed that **100% of tagged events contained exclusively `tags: ["mordorDataset"]`**. No legitimate security tags existed.
- Collector fields (`tags`, lowercase `host: "wec.internal.cloudapp.net"`, `port: 64545`, `@version: "1"`, `SourceModuleName: "eventlog"`) were stripped, while endpoint host and network evidence (`Hostname: "WORKSTATION5.theshire.local"`, `DestPort: 445`, `DestAddress`, etc.) were rigorously preserved.

---

## 2. Cleaner Architecture & Technical Implementation

The cleaner is implemented across two core modules:
1. Engine: [`src/attack_rag/ingest/clean.py`](../src/attack_rag/ingest/clean.py)
2. Batch Runner: [`scripts/clean_otrf_data.py`](../scripts/clean_otrf_data.py)

### 2.1 Cleaned Event Envelope Specification (`cleaned-event-v1`)
Every retained event is wrapped in a structured envelope that strictly decouples source provenance from model-visible text:

```json
{
  "schema_version": "cleaned-event-v1",
  "capture_id": "SDWIN-201018195009",
  "event_key": "0be7b678418a50a3e3dec5e55b78ee05499978bfc1783bab6a337131a2470fcf",
  "source": {
    "archive_sha256": "a28dbf708685a80edfb0b3d2a00c9bf196dd394fc1d61a933878841f4872a7ed",
    "member_index": 0,
    "member_name": "psh_lsass_memory_dump_comsvcs_2020-10-18T19500924.json",
    "line": 1
  },
  "canonical": {
    "timestamp": "2020-10-18 10:56:18.799",
    "timestamp_field": "TimeCreated",
    "timezone_status": "unresolved",
    "host": "WORKSTATION5",
    "log_source": "Microsoft-Windows-Security-Auditing",
    "channel": "Security",
    "event_id": 5156
  },
  "event": {
    /* Full retained Windows event dictionary, collector fields stripped */
  }
}
```

### 2.2 Deterministic Provenance Keying
To support reproducible retrieval and chunk tracking without leaking file paths or technique folder names into embeddings:
$$\text{event\_key} = \text{SHA-256}\left(\texttt{json.dumps}([\text{capture\_id}, \text{archive\_sha256}, \text{member\_index}, \text{line\_number}])\right)$$
- `line_number` is the original 1-based source line assigned before decoding or deduplication.
- Blank, duplicate, or quarantined lines never renumber subsequent source references.

### 2.3 Exact In-Member Deduplication
- Deduplication is performed per member archive by computing the SHA-256 hash of the stripped raw byte payload.
- The first occurrence is retained; subsequent identical lines within the same member are dropped.
- Dropped lines are recorded in `CleaningReport.duplicate_aliases[dropped_event_key] = retained_event_key` to maintain traceability.

### 2.4 Canonical Normalization Rules
1. **EventID:** Parsed to integer (`"10"` $\rightarrow$ `10`).
2. **Channel Case:** Casing variations mapped to canonical representations (`security` $\rightarrow$ `Security`, `system` $\rightarrow$ `System`).
3. **Log Source:** Resolved from `SourceName`, `Provider_Name`, or inferred from channel (`Microsoft-Windows-Sysmon`, `Microsoft-Windows-Security-Auditing`).
4. **Timestamp Precedence:** Evaluated in order of precision and timezone fidelity:
   $$\text{UtcTime (utc)} \succ \text{TimeCreated (unresolved)} \succ \text{@timestamp (utc)} \succ \text{EventTime (unresolved)}$$

---

## 3. Quantitative Execution & Reconciliation Metrics

The entire 66-capture dataset was processed on October 31, 2026. The aggregated execution metrics from [`data/processed/otrf/cleaning_report.json`](../data/processed/otrf/cleaning_report.json) are summarized below:

| Metric | Count | Percentage | Notes |
| :--- | :--- | :--- | :--- |
| **Captures Processed** | **66** | 100.0% | 59 atomic + 7 compound |
| **Archive Files Verified** | **77** | 100.0% | All SHA-256 hashes matched `MANIFEST.csv` |
| **JSON Archive Members** | **91** | — | 77 primary logs + 14 AppleDouble forks |
| **Total Lines Read** | **831,623** | 100.0% | Input raw line count |
| **Retained Clean Events** | **798,782** | **96.05%** | Written to `data/processed/otrf/<id>.jsonl` |
| **Exact Duplicates Dropped** | **32,841** | **3.95%** | Tracked in duplicate alias maps |
| **Quarantined Lines** | **0** | 0.00% | Zero syntax or decode errors |
| **Blank Lines Skipped** | **0** | 0.00% | Zero blank lines |
| **Collector Fields Stripped** | **1,200,840** | — | Exactly 5 fields $\times$ 240,168 events |
| **Reconciled Captures** | **66 of 66** | **100.0%** | $\text{In} = \text{Retained} + \text{Dupes} + \text{Quarantined}$ |
| **Execution Time** | **60.8 s** | — | **13,678 events / second** |

---

## 4. Field & Event-Type Policy (Handoff to Xin)

A full structural inventory of the cleaned dataset identified **380 distinct fields** and **200 distinct event types** across 7 log sources.

Xin's pilot chunker ([`src/attack_rag/ingest/chunk.py`](../src/attack_rag/ingest/chunk.py)) enforced a strict crash-on-unreviewed policy supporting only 17 event types and 88 fields. To prevent retrieval blindness or crashes on the full dataset, we established [`docs/FIELD_POLICY.md`](FIELD_POLICY.md) and [`data/field_inventory.json`](../data/field_inventory.json).

### 4.1 Critical Attack Evidence Fields Added (161 Total Retained)
* **SMB & Remote Admin Shares (`T1021.002`):** `ShareName`, `ShareLocalPath`, `RelativeTargetName`
* **PowerShell ScriptBlock Execution (`T1059.001`):** `ScriptBlockText` (1,483 events), `ScriptBlockId` (12,906), `Payload`, `RunspaceId`, `ContextInfo`
* **Credential Access & Token Manipulation (`T1003`, `T1134`):** `LogonType`, `AuthenticationPackageName`, `WorkstationName`, `ImpersonationLevel`, `ElevatedToken`, `PipeName`, `TargetName`, `CountOfCredentialsReturned`, `ReadOperation`, `TicketEncryptionType`, `TicketOptions`
* **Process & Thread Injection (`T1055`):** `CallerProcessName`, `ClientProcessId`, `StartAddress`, `StartFunction`, `StartModule`, `NewThreadId`
* **Network & DNS:** `SourceIp`, `DestinationIp`, `DestinationPort`, `QueryName`, `QueryResults`, `Initiated`

### 4.2 Omitted Noise Fields (75 Catalogued + 144 Minor Omitted)
Boilerplate forwarding metadata and GUI/WFP internals are safely excluded from model-visible chunk text:
`Keywords`, `@timestamp`, `ProviderGuid`, `Level`, `SeverityValue`, `EventReceivedTime`, `ThreadID`, `EventTime`, `SourceModuleType`, `RecordNumber`, `Severity`, `Opcode`, `Category`, `Version`, `ERROR_EVT_UNRESOLVED`, `ActivityID`, `FilterKey`, `Weight`, `CalloutKey`, `OldSd`, `NewSd`, `VolumeGuid`, `param1`–`param4`.

---

## 5. Integration Fixture Bundle & Testing

To allow Xin and Michel to proceed without processing the 1.4 GB cleaned directory, a standalone integration fixture was generated under [`tests/fixtures/cleaned_events_v1/`](../tests/fixtures/cleaned_events_v1):
- `raw_sample.jsonl`: 13 raw events covering process access, process create, file create, registry, network, lowercase channel casing, collector tags, multi-archive captures, duplicate lines, and invalid JSON.
- `cleaned_sample.jsonl`: 10 retained `cleaned-event-v1` envelopes.
- `invalid_sample.bin`: Byte-level invalid UTF-8 fixture.
- `provenance.json`: Complete mapping of source coordinates, duplicate aliases, and quarantine reasons.
- `expected_report.json`: Reconciliation counts verifying $\text{lines\_in} (13) = \text{retained} (10) + \text{dupes} (1) + \text{quarantined} (1) + \text{blank} (1)$.
- `README.md`: Integration guide for the chunker adapter.

### Unit Test Suite (`tests/test_clean.py`)
Nine automated unit tests verify cleaner behavior in under **0.01s**:
1. `test_compute_event_key_determinism_and_uniqueness`
2. `test_is_apple_double`
3. `test_strip_collector_artifacts`
4. `test_strip_collector_preserves_non_mordor_tags`
5. `test_extract_canonical_fields`
6. `test_clean_member_stream_deduplication_and_quarantine`
7. `test_clean_capture_archive_with_appledouble`
8. `test_fixture_bundle_matches_cleaner_output`
9. `test_invalid_bin_fixture_quarantined`

---

## 6. Policy Decisions Settled During Cleansing

1. **Volume Filtering (Sysmon Event 10):**
   Sysmon Event 10 constitutes 48.4% of total data (402,625 events). Per `CLEANING_WORKFLOW.md` Section 4, **no volume filtering was applied**. Filtering process access risks deleting critical LSASS dumping evidence for the 7 campaigns. The retrieval token budget and embedding ranker will handle volume control.
2. **Identifier Replacement ([Decision D22](DECISIONS.md#L34)):**
   Formally **rejected**. Empirical analysis confirmed that lab hostnames (`WORKSTATION5`) and accounts (`wardog`) span 5 to 6 families and represent lab noise rather than technique-specific cues. Rejecting replacement avoided 7–9 hours of manual string substitution while preserving incident anchors. Mitigated by reporting results with and without the 9 single-technique name-specific captures.
3. **Multi-Archive Captures ([Decision D28](DECISIONS.md#L40)):**
   Adopted single capture ID scoping (`SDWIN-220708104215.jsonl`) with `member_index` in source provenance, preventing artificial multiplication of near-duplicate units.

---

## 7. Commits & Artifact Checklist

The following codebase updates are live on `main`:

| Path | Description | Commit |
| :--- | :--- | :---: |
| [`src/attack_rag/ingest/clean.py`](../src/attack_rag/ingest/clean.py) | Core streaming cleaner & envelope engine | `26dbcc7` |
| [`scripts/clean_otrf_data.py`](../scripts/clean_otrf_data.py) | Batch cleaning CLI & reconciliation reporter | `26dbcc7` |
| [`scripts/build_fixture_bundle.py`](../scripts/build_fixture_bundle.py) | Fixture bundle generator script | `26dbcc7` |
| [`tests/test_clean.py`](../tests/test_clean.py) | 9 unit tests for cleaning & reconciliation | `26dbcc7` |
| [`tests/fixtures/cleaned_events_v1/`](../tests/fixtures/cleaned_events_v1) | Integration test fixture bundle for Xin | `26dbcc7` |
| [`data/processed/otrf/cleaning_report.json`](../data/processed/otrf/cleaning_report.json) | Committed audit log (100% reconciliation) | `beab65e` |
| [`docs/FIELD_POLICY.md`](FIELD_POLICY.md) | 380-field allowlist & event mapping policy | `beab65e` |
| [`data/field_inventory.json`](../data/field_inventory.json) | Complete frequency table of selection fields/events | `beab65e` |
| [`scripts/inventory_fields.py`](../scripts/inventory_fields.py) | Automated field inventory generator | `beab65e` |
| [`.gitignore`](../.gitignore) | Allows `cleaning_report.json` while ignoring `.jsonl` | `beab65e` |
