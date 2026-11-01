# Chunking examples: raw logs → generated chunks

Historical trial examples: these illustrate trial-event-v1/v2, not the current cleaned-expanded-v1
envelope IDs or full-selection field policy. Keep them as an experiment record. See the
[current policy](../../docs/CHUNKING_POLICY.md) and [pipeline status](../../docs/PIPELINE_STATUS.md).

Recorded 2026-10-11, using policy `trial-event-v1`. These three pairs show complete raw event
objects and the exact chunk text produced by the current formatter. JSON is pretty-printed for
reading; field values are unchanged. They are illustrative examples, not retrieval results.

## Source and reproduction

Capture: `SDWIN-201018195009`. Source: [pinned OTRF archive](https://raw.githubusercontent.com/OTRF/Security-Datasets/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/atomic/windows/credential_access/host/psh_lsass_memory_dump_comsvcs.zip).

Archive SHA-256: `0af9e920220d746432f0972be83ad057629695540aecd68c15869d190786e1ae`.

Source member: `psh_lsass_memory_dump_comsvcs_2020-10-18T19500924.json`, JSON Lines.
Rows below are 1-based original file lines, not chronological event numbers.

The source repository states its license inconsistently: its LICENSE file and README badge say
MIT, while a README section says GPL-3.0 and points to an older repository. See the
[trial findings](../trial/NOTES.md). Preserve provenance; the discrepancy remains unresolved.

To rebuild the full local data and chunks, run from the repository root:

```sh
PYTHONPATH=src .venv/bin/python scripts/download_trial_capture.py
PYTHONPATH=src .venv/bin/python scripts/preview_trial_chunks.py
```

Full data stays in ignored `data/raw/trial/` and `data/processed/trial/`. This document shares
only three examples. Dataset IDs and provenance here are documentation, not model input.

## 1. Process creation — source line 107

Process 4824 starts with a command requesting a dump of process 756; parent process 6100 is PowerShell. CommandLine and parent links remain. Message duplicates the structured fields, so it is omitted. Product/version details, Description, OriginalFileName, Hashes and RuleName are also omitted under the pilot policy.

### Complete raw event

```json
{
  "Company": "Microsoft Corporation",
  "Task": "1",
  "Description": "Windows host process (Rundll32)",
  "CommandLine": "\"C:\\Windows\\System32\\rundll32.exe\" C:\\windows\\System32\\comsvcs.dll MiniDump 756 C:\\Users\\wardog\\AppData\\Local\\Temp\\lsass-comsvcs.dmp full",
  "TimeCreated": "2020-10-18 07:50:05.917",
  "Product": "Microsoft® Windows® Operating System",
  "OriginalFileName": "RUNDLL32.EXE",
  "User": "WORKSTATION5\\wardog",
  "ParentProcessId": "6100",
  "Channel": "Microsoft-Windows-Sysmon/Operational",
  "IntegrityLevel": "High",
  "ProcessGuid": "{39e4a257-d4ad-5f8c-3303-000000000700}",
  "CurrentDirectory": "C:\\Users\\wardog\\",
  "Hashes": "SHA1=7662A8D2F23C3474DEC6EF8E2B0365B0B86714EE,MD5=F68AF942FD7CCC0E7BAB1A2335D2AD26,SHA256=11064E9EDC605BD5B0C0A505538A0D5FD7DE53883AF342F091687CAE8628ACD0,IMPHASH=F27A7FC3A53E74F45BE370131953896A",
  "UtcTime": "2020-10-18 23:50:05.910",
  "SourceName": "Microsoft-Windows-Sysmon",
  "ParentCommandLine": "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe ",
  "TerminalSessionId": "2",
  "ProcessId": "4824",
  "ParentImage": "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe",
  "FileVersion": "10.0.18362.1 (WinBuild.160101.0800)",
  "ParentProcessGuid": "{39e4a257-d445-5f8c-2c03-000000000700}",
  "LogonGuid": "{39e4a257-f1ac-5f8b-d961-0c0000000000}",
  "Image": "C:\\Windows\\System32\\rundll32.exe",
  "Hostname": "WORKSTATION5",
  "LogonId": "0xc61d9",
  "EventID": 1,
  "RuleName": "-",
  "Message": "Process Create:\r\nRuleName: -\r\nUtcTime: 2020-10-18 23:50:05.910\r\nProcessGuid: {39e4a257-d4ad-5f8c-3303-000000000700}\r\nProcessId: 4824\r\nImage: C:\\Windows\\System32\\rundll32.exe\r\nFileVersion: 10.0.18362.1 (WinBuild.160101.0800)\r\nDescription: Windows host process (Rundll32)\r\nProduct: Microsoft® Windows® Operating System\r\nCompany: Microsoft Corporation\r\nOriginalFileName: RUNDLL32.EXE\r\nCommandLine: \"C:\\Windows\\System32\\rundll32.exe\" C:\\windows\\System32\\comsvcs.dll MiniDump 756 C:\\Users\\wardog\\AppData\\Local\\Temp\\lsass-comsvcs.dmp full\r\nCurrentDirectory: C:\\Users\\wardog\\\r\nUser: WORKSTATION5\\wardog\r\nLogonGuid: {39e4a257-f1ac-5f8b-d961-0c0000000000}\r\nLogonId: 0xC61D9\r\nTerminalSessionId: 2\r\nIntegrityLevel: High\r\nHashes: SHA1=7662A8D2F23C3474DEC6EF8E2B0365B0B86714EE,MD5=F68AF942FD7CCC0E7BAB1A2335D2AD26,SHA256=11064E9EDC605BD5B0C0A505538A0D5FD7DE53883AF342F091687CAE8628ACD0,IMPHASH=F27A7FC3A53E74F45BE370131953896A\r\nParentProcessGuid: {39e4a257-d445-5f8c-2c03-000000000700}\r\nParentProcessId: 6100\r\nParentImage: C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\r\nParentCommandLine: C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe "
}
```

### Exact generated chunk text

```text
TimeCreated: 2020-10-18 07:50:05.917
UtcTime: 2020-10-18 23:50:05.910
Hostname: WORKSTATION5
SourceName: Microsoft-Windows-Sysmon
Channel: Microsoft-Windows-Sysmon/Operational
EventID: 1
Task: 1
User: WORKSTATION5\wardog
LogonId: 0xc61d9
LogonGuid: {39e4a257-f1ac-5f8b-d961-0c0000000000}
Image: C:\Windows\System32\rundll32.exe
ProcessId: 4824
ProcessGuid: {39e4a257-d4ad-5f8c-3303-000000000700}
CommandLine: "C:\Windows\System32\rundll32.exe" C:\windows\System32\comsvcs.dll MiniDump 756 C:\Users\wardog\AppData\Local\Temp\lsass-comsvcs.dmp full
CurrentDirectory: C:\Users\wardog\
ParentImage: C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe
ParentProcessId: 6100
ParentProcessGuid: {39e4a257-d445-5f8c-2c03-000000000700}
ParentCommandLine: C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe 
IntegrityLevel: High
TerminalSessionId: 2
```

### Chunk reference and metadata

Chunk ID: `SDWIN-201018195009:line:000107`.

```json
{
  "capture_id": "SDWIN-201018195009",
  "timestamp": "2020-10-18 07:50:05.917",
  "log_source": "Microsoft-Windows-Sysmon",
  "host": "WORKSTATION5",
  "event_id": 1
}
```

## 2. Process access — source line 76

Process 4824 accesses process 756, identified as lsass.exe. Source/target process IDs and GUIDs, GrantedAccess and the full CallTrace remain. Message duplicates these fields and is omitted; RuleName is also omitted. Access-code interpretation is not added by the formatter.

### Complete raw event

```json
{
  "SourceImage": "C:\\Windows\\System32\\rundll32.exe",
  "TimeCreated": "2020-10-18 07:50:06.001",
  "GrantedAccess": "0x1410",
  "SourceName": "Microsoft-Windows-Sysmon",
  "SourceThreadId": "4372",
  "CallTrace": "C:\\windows\\SYSTEM32\\ntdll.dll+9c584|C:\\windows\\System32\\KERNELBASE.dll+305fe|C:\\windows\\System32\\comsvcs.dll+3c56f|C:\\Windows\\System32\\rundll32.exe+3bcf|C:\\Windows\\System32\\rundll32.exe+62d9|C:\\windows\\System32\\KERNEL32.DLL+17c24|C:\\windows\\SYSTEM32\\ntdll.dll+6cea1",
  "UtcTime": "2020-10-18 23:50:05.963",
  "TargetProcessGUID": "{39e4a257-f131-5f8b-0c00-000000000700}",
  "SourceProcessId": "4824",
  "EventID": 10,
  "Channel": "Microsoft-Windows-Sysmon/Operational",
  "Task": "10",
  "RuleName": "-",
  "Message": "Process accessed:\r\nRuleName: -\r\nUtcTime: 2020-10-18 23:50:05.963\r\nSourceProcessGUID: {39e4a257-d4ad-5f8c-3303-000000000700}\r\nSourceProcessId: 4824\r\nSourceThreadId: 4372\r\nSourceImage: C:\\Windows\\System32\\rundll32.exe\r\nTargetProcessGUID: {39e4a257-f131-5f8b-0c00-000000000700}\r\nTargetProcessId: 756\r\nTargetImage: C:\\windows\\system32\\lsass.exe\r\nGrantedAccess: 0x1410\r\nCallTrace: C:\\windows\\SYSTEM32\\ntdll.dll+9c584|C:\\windows\\System32\\KERNELBASE.dll+305fe|C:\\windows\\System32\\comsvcs.dll+3c56f|C:\\Windows\\System32\\rundll32.exe+3bcf|C:\\Windows\\System32\\rundll32.exe+62d9|C:\\windows\\System32\\KERNEL32.DLL+17c24|C:\\windows\\SYSTEM32\\ntdll.dll+6cea1",
  "Hostname": "WORKSTATION5",
  "TargetProcessId": "756",
  "TargetImage": "C:\\windows\\system32\\lsass.exe",
  "SourceProcessGUID": "{39e4a257-d4ad-5f8c-3303-000000000700}"
}
```

### Exact generated chunk text

```text
TimeCreated: 2020-10-18 07:50:06.001
UtcTime: 2020-10-18 23:50:05.963
Hostname: WORKSTATION5
SourceName: Microsoft-Windows-Sysmon
Channel: Microsoft-Windows-Sysmon/Operational
EventID: 10
Task: 10
SourceImage: C:\Windows\System32\rundll32.exe
SourceProcessId: 4824
SourceProcessGUID: {39e4a257-d4ad-5f8c-3303-000000000700}
SourceThreadId: 4372
TargetImage: C:\windows\system32\lsass.exe
TargetProcessId: 756
TargetProcessGUID: {39e4a257-f131-5f8b-0c00-000000000700}
GrantedAccess: 0x1410
CallTrace: C:\windows\SYSTEM32\ntdll.dll+9c584|C:\windows\System32\KERNELBASE.dll+305fe|C:\windows\System32\comsvcs.dll+3c56f|C:\Windows\System32\rundll32.exe+3bcf|C:\Windows\System32\rundll32.exe+62d9|C:\windows\System32\KERNEL32.DLL+17c24|C:\windows\SYSTEM32\ntdll.dll+6cea1
```

### Chunk reference and metadata

Chunk ID: `SDWIN-201018195009:line:000076`.

```json
{
  "capture_id": "SDWIN-201018195009",
  "timestamp": "2020-10-18 07:50:06.001",
  "log_source": "Microsoft-Windows-Sysmon",
  "host": "WORKSTATION5",
  "event_id": 10
}
```

## 3. File creation — source line 75

Process 4824 creates the dump file named in the launch command. TargetFilename and process identifiers remain. Message duplicates the structured fields and is omitted; RuleName is also omitted.

### Complete raw event

```json
{
  "TimeCreated": "2020-10-18 07:50:06.001",
  "SourceName": "Microsoft-Windows-Sysmon",
  "TargetFilename": "C:\\Users\\wardog\\AppData\\Local\\Temp\\lsass-comsvcs.dmp",
  "UtcTime": "2020-10-18 23:50:05.963",
  "ProcessGuid": "{39e4a257-d4ad-5f8c-3303-000000000700}",
  "Image": "C:\\Windows\\System32\\rundll32.exe",
  "CreationUtcTime": "2020-10-18 23:50:05.963",
  "EventID": 11,
  "Channel": "Microsoft-Windows-Sysmon/Operational",
  "Task": "11",
  "RuleName": "-",
  "Message": "File created:\r\nRuleName: -\r\nUtcTime: 2020-10-18 23:50:05.963\r\nProcessGuid: {39e4a257-d4ad-5f8c-3303-000000000700}\r\nProcessId: 4824\r\nImage: C:\\Windows\\System32\\rundll32.exe\r\nTargetFilename: C:\\Users\\wardog\\AppData\\Local\\Temp\\lsass-comsvcs.dmp\r\nCreationUtcTime: 2020-10-18 23:50:05.963",
  "Hostname": "WORKSTATION5",
  "ProcessId": "4824"
}
```

### Exact generated chunk text

```text
TimeCreated: 2020-10-18 07:50:06.001
UtcTime: 2020-10-18 23:50:05.963
CreationUtcTime: 2020-10-18 23:50:05.963
Hostname: WORKSTATION5
SourceName: Microsoft-Windows-Sysmon
Channel: Microsoft-Windows-Sysmon/Operational
EventID: 11
Task: 11
Image: C:\Windows\System32\rundll32.exe
ProcessId: 4824
ProcessGuid: {39e4a257-d4ad-5f8c-3303-000000000700}
TargetFilename: C:\Users\wardog\AppData\Local\Temp\lsass-comsvcs.dmp
```

### Chunk reference and metadata

Chunk ID: `SDWIN-201018195009:line:000075`.

```json
{
  "capture_id": "SDWIN-201018195009",
  "timestamp": "2020-10-18 07:50:06.001",
  "log_source": "Microsoft-Windows-Sysmon",
  "host": "WORKSTATION5",
  "event_id": 11
}
```

## What to review together

The matching process IDs connect launch → LSASS access → dump-file creation, although these
are three separate chunks. Retrieval may return only part of that sequence. All original
fields remain in the raw logs; omissions affect the searchable representation only.

Both TimeCreated and UtcTime remain as recorded, despite their apparent offset disagreement.
Host/user identifiers remain for the trial. Chunk text has no added technique label or capture ID;
internal metadata and chunk IDs must be excluded from the later Qwen prompt.

Check the [chunking policy](../../docs/CHUNKING_POLICY.md) before changing field choices.
The v1 chunks above are event-formatting examples; some exceed the embedding limit. The
pilot splitting stage and its verified final parts are shown below.

## Pilot chunking exercise: token-bounded parts (trial-event-v2)

This adds a second stage to the v1 examples above. Source row 76's formatted process-access
event exceeds MiniLM's configured 256-token limit and is subdivided below. These are the
complete final part texts, copied from the generated output—not shortened excerpts.

Each part repeats event/source/process IDs and image names. Its ID retains source line 76
and adds a part number. Source IDs remain outside the searchable text. Full formatted evidence
is preserved across the parts, with repeated context removed for the reconstruction check.

### Source line 76, part 1 — 250 tokens

Chunk ID: `SDWIN-201018195009:line:000076:part:001`.

```text
Event context:
TimeCreated: 2020-10-18 07:50:06.001
Hostname: WORKSTATION5
SourceName: Microsoft-Windows-Sysmon
EventID: 10
SourceImage: C:\Windows\System32\rundll32.exe
SourceProcessId: 4824
TargetImage: C:\windows\system32\lsass.exe
TargetProcessId: 756
Event evidence:
TimeCreated: 2020-10-18 07:50:06.001
UtcTime: 2020-10-18 23:50:05.963
Hostname: WORKSTATION5
SourceName: Microsoft-Windows-Sysmon
Channel: Microsoft-Windows-Sysmon/Operational
EventID: 10
Task: 10
SourceImage: C:\Windows\System32\rundll32.exe
SourceProcessId: 4824
SourceProcessGUID: {39e4a257-d4ad-5f8c-3303-000000000700}
SourceThreadId: 4372
TargetImage: C:\windows\system32\lsass.exe

```

### Source line 76, part 2 — 147 tokens

Chunk ID: `SDWIN-201018195009:line:000076:part:002`.

```text
Event context:
TimeCreated: 2020-10-18 07:50:06.001
Hostname: WORKSTATION5
SourceName: Microsoft-Windows-Sysmon
EventID: 10
SourceImage: C:\Windows\System32\rundll32.exe
SourceProcessId: 4824
TargetImage: C:\windows\system32\lsass.exe
TargetProcessId: 756
Event evidence:
TargetProcessId: 756
TargetProcessGUID: {39e4a257-f131-5f8b-0c00-000000000700}
GrantedAccess: 0x1410

```

### Source line 76, part 3 — 235 tokens

Chunk ID: `SDWIN-201018195009:line:000076:part:003`.

```text
Event context:
TimeCreated: 2020-10-18 07:50:06.001
Hostname: WORKSTATION5
SourceName: Microsoft-Windows-Sysmon
EventID: 10
SourceImage: C:\Windows\System32\rundll32.exe
SourceProcessId: 4824
TargetImage: C:\windows\system32\lsass.exe
TargetProcessId: 756
Event evidence:
CallTrace: C:\windows\SYSTEM32\ntdll.dll+9c584|C:\windows\System32\KERNELBASE.dll+305fe|C:\windows\System32\comsvcs.dll+3c56f|C:\Windows\System32\rundll32.exe+3bcf|C:\Windows\System32\rundll32.exe+62d9|C:\windows\System32\KERNEL32.DLL+17c24|C:\windows\SYSTEM32\ntdll.dll+6cea1
```

All 184 events produced 418 final chunks; 74 events were split and 110 stayed unchanged.
The independent audit measured 73–256 tokens per final chunk, including special tokens,
with zero oversized chunks. All original formatted events reconstruct exactly from their parts.
This preserves the v1 formatting output; it does not restore fields omitted by that policy.

Parts can be retrieved separately, so not every returned part necessarily includes the full
call trace or sequence. We have not evaluated retrieval or attribution yet. See
[NOTES](NOTES.md) for the pilot findings and reproduction commands.
