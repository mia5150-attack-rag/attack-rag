# Field & Event-Type Policy for Chunker (Workstream A)

## Implementation update — 2026-11-01 (Xin)

The cleaned-envelope path in `ingest/chunk.py` now combines the trial evidence list with
the complete NEW_EVIDENCE_FIELDS recommendations from `scripts/inventory_fields.py`.
`ingest/field_policy.py` records those recommendations and the observed 380-field inventory.
The tables below list highlights/top event types, not an exhaustive executable allowlist.
Observed fields outside the evidence list are omitted as the proposed policy specifies;
new fields outside the inventory raise an error. Low frequency alone is not proof that
a field is irrelevant: these exclusions remain a methodological limitation for team review.

Cleaned records are no longer restricted to the trial's source/EventID list. Canonical
metadata comes from the cleaner; raw retained values remain as observed. Nested evidence
values use stable JSON. Eventlog Message remains the existing special case. Source archive
names/member paths, event keys, labels and reports never enter chunk text/index metadata.
A separate provenance file retains source references and exact split spans.

Full formatting coverage: 66 captures / 798,782 events validated. This checks schema coverage,
not evidence sufficiency, attribution accuracy or completeness of the field choices.

Generated from pooled analysis of all 66 OTRF captures (831,623 lines).
Bridges `docs/CLEANED_EVENT_SPEC.md` and `src/attack_rag/ingest/chunk.py`.

## 1. Summary
- Total distinct fields: 380
- Distinct event types: 200
- Recommended Evidence Fields (retained in chunk text): 161
- Recommended Omitted Fields (dropped from chunk text): 224

## 2. Key Attack Evidence Fields Added
| Field | Occurrences | Attack Context / Significance |
| --- | --- | --- |
| `AccountName` | 172,527 | Security/Attack context |
| `AccountType` | 172,523 | Security/Attack context |
| `UserID` | 172,523 | Security/Attack context |
| `Domain` | 172,523 | Security/Attack context |
| `UserName` | 2,310 | Security/Attack context |
| `UserSid` | 2,310 | Security/Attack context |
| `ParentUser` | 1,160 | Security/Attack context |
| `SourceUser` | 316,779 | Security/Attack context |
| `TargetUser` | 316,779 | Security/Attack context |
| `TargetSid` | 557 | Security/Attack context |
| `GroupMembership` | 553 | Security/Attack context |
| `LogonType` | 1,582 | Security/Attack context |
| `LogonProcessName` | 688 | Security/Attack context |
| `AuthenticationPackageName` | 622 | Security/Attack context |
| `WorkstationName` | 622 | Security/Attack context |
| `LmPackageName` | 622 | Security/Attack context |
| `KeyLength` | 622 | Security/Attack context |
| `ImpersonationLevel` | 602 | Security/Attack context |
| `RestrictedAdminMode` | 602 | Security/Attack context |
| `ElevatedToken` | 602 | Security/Attack context |
| `TargetLinkedLogonId` | 602 | Security/Attack context |
| `VirtualAccount` | 602 | Security/Attack context |
| `TargetOutboundUserName` | 602 | Security/Attack context |
| `TargetOutboundDomainName` | 602 | Security/Attack context |
| `ShareName` | 185 | Security/Attack context |
| `ShareLocalPath` | 125 | Security/Attack context |
| `RelativeTargetName` | 110 | Security/Attack context |
| `PipeName` | 4,030 | Security/Attack context |
| `ScriptBlockText` | 1,483 | Security/Attack context |
| `ScriptBlockId` | 12,906 | Security/Attack context |
| `RunspaceId` | 11,423 | Security/Attack context |
| `Payload` | 26,289 | Security/Attack context |
| `ContextInfo` | 26,289 | Security/Attack context |
| `SourceIp` | 5,012 | Security/Attack context |
| `SourceHostname` | 5,012 | Security/Attack context |
| `SourcePortName` | 5,012 | Security/Attack context |
| `SourceIsIpv6` | 5,012 | Security/Attack context |
| `DestinationIp` | 5,012 | Security/Attack context |
| `DestinationHostname` | 5,012 | Security/Attack context |
| `DestinationPort` | 5,012 | Security/Attack context |
| `DestinationPortName` | 5,012 | Security/Attack context |
| `DestinationIsIpv6` | 5,012 | Security/Attack context |
| `IpAddress` | 893 | Security/Attack context |
| `IpPort` | 893 | Security/Attack context |
| `InterfaceIndex` | 796 | Security/Attack context |
| `QueryName` | 1,947 | Security/Attack context |
| `QueryStatus` | 1,939 | Security/Attack context |
| `QueryResults` | 1,939 | Security/Attack context |
| `Initiated` | 5,012 | Security/Attack context |
| `Service` | 2,701 | Security/Attack context |
| `CallerProcessId` | 548 | Security/Attack context |
| `CallerProcessName` | 548 | Security/Attack context |
| `ClientProcessId` | 4,880 | Security/Attack context |
| `EnabledPrivilegeList` | 2,695 | Security/Attack context |
| `DisabledPrivilegeList` | 2,695 | Security/Attack context |
| `ProcessCreationTime` | 4,822 | Security/Attack context |
| `TargetName` | 4,822 | Security/Attack context |
| `CountOfCredentialsReturned` | 4,822 | Security/Attack context |
| `ReadOperation` | 4,822 | Security/Attack context |
| `ReturnCode` | 4,857 | Security/Attack context |
| `Device` | 2,645 | Security/Attack context |
| `Path` | 1,355 | Security/Attack context |
| `VolumeName` | 310 | Security/Attack context |
| `Properties` | 476 | Security/Attack context |
| `TransmittedServices` | 659 | Security/Attack context |

## 3. Supported Event Sources & IDs
Top event types across the selection:

| Log Source | Event ID | Count | Common Meaning |
| --- | --- | --- | --- |
| Microsoft-Windows-Sysmon | 10 | 402,625 | |
| Microsoft-Windows-Sysmon | 7 | 113,735 | |
| Microsoft-Windows-Sysmon | 12 | 101,852 | |
| Microsoft-Windows-Sysmon | 13 | 46,257 | |
| PowerShell | 800 | 31,231 | |
| Microsoft-Windows-PowerShell | 4103 | 26,385 | |
| Microsoft-Windows-Security-Auditing | 4658 | 11,966 | |
| Microsoft-Windows-Sysmon | 11 | 11,941 | |
| Microsoft-Windows-Security-Auditing | 4656 | 6,348 | |
| Microsoft-Windows-Security-Auditing | 5156 | 6,194 | |
| Microsoft-Windows-Security-Auditing | 5158 | 5,786 | |
| Microsoft-Windows-PowerShell | 4105 | 5,724 | |
| Microsoft-Windows-Security-Auditing | 4690 | 5,713 | |
| Microsoft-Windows-PowerShell | 4106 | 5,699 | |
| Microsoft-Windows-Sysmon | 3 | 5,012 | |
| Microsoft-Windows-Security-Auditing | 5379 | 4,822 | |
| Microsoft-Windows-Security-Auditing | 4663 | 4,685 | |
| Microsoft-Windows-Sysmon | 18 | 3,558 | |
| Microsoft-Windows-Security-Auditing | 4673 | 2,701 | |
| Microsoft-Windows-Security-Auditing | 4703 | 2,695 | |
| Microsoft-Windows-Sysmon | 9 | 2,645 | |
| Microsoft-Windows-Security-Auditing | 5447 | 2,310 | |
| Microsoft-Windows-Sysmon | 23 | 1,946 | |
| Microsoft-Windows-Sysmon | 22 | 1,939 | |
| Microsoft-Windows-Sysmon | 1 | 1,630 | |
| Microsoft-Windows-PowerShell | 4104 | 1,546 | |
| Microsoft-Windows-Sysmon | 5 | 1,462 | |
| Microsoft-Windows-Security-Auditing | 5154 | 1,315 | |
| Windows Error Reporting | 1001 | 902 | |
| Microsoft-Windows-Security-Auditing | 4688 | 832 | |
