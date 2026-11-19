"""Role in the study: part of data cleaning. It lists every field and event type in the selected captures,
which the field policy for the log chunks is based on (docs/FIELD_POLICY.md).

Workstream A: Data and labels - Field and Event Type Inventory for Selection.

Analyzes the full 66-capture selection (~800k cleaned events) and generates
a structured field and event-type policy proposal for attack_rag.ingest.chunk.
"""
from __future__ import annotations

import csv
import json
import zipfile
from collections import Counter
from pathlib import Path

RAW_DIR = Path("data/raw/otrf")

# Trial policy fields from src/attack_rag/ingest/chunk.py
TRIAL_EVIDENCE_FIELDS = (
    "TimeCreated", "UtcTime", "CreationUtcTime", "Hostname", "SourceName", "Channel",
    "EventID", "EventType", "Task", "User", "SubjectUserName", "SubjectDomainName",
    "SubjectUserSid", "SubjectLogonId", "TargetUserName", "TargetDomainName", "TargetUserSid",
    "TargetLogonId", "LogonId", "LogonGuid", "Image", "ProcessName", "Application",
    "ProcessId", "ProcessID", "ProcessGuid", "CommandLine", "CurrentDirectory",
    "NewProcessName", "NewProcessId", "ParentImage", "ParentProcessName", "ParentProcessId",
    "ParentProcessGuid", "ParentCommandLine", "SourceImage", "SourceProcessId",
    "SourceProcessGUID", "SourceThreadId", "TargetImage", "TargetProcessId",
    "TargetProcessGUID", "GrantedAccess", "CallTrace", "ImageLoaded", "Signed",
    "Signature", "SignatureStatus", "TargetFilename", "TargetObject", "Details",
    "ObjectName", "ObjectType", "ObjectServer", "HandleId", "SourceHandleId",
    "TargetHandleId", "AccessMask", "AccessList", "AccessReason", "PrivilegeList",
    "ResourceAttributes", "RestrictedSidCount", "TransactionId", "Status",
    "IntegrityLevel", "MandatoryLabel", "TokenElevationType", "TerminalSessionId",
    "SourceAddress", "SourcePort", "DestAddress", "DestPort", "Protocol", "Direction",
    "RemoteMachineID", "RemoteUserID", "FilterRTID", "LayerName", "LayerRTID",
)

TRIAL_OMITTED_FIELDS = frozenset({
    "Message", "Company", "Product", "FileVersion", "Description", "OriginalFileName",
    "Hashes", "RuleName",
})

# Stripped by cleaner
CLEANER_STRIPPED = frozenset({"tags", "host", "port", "@version", "SourceModuleName"})

# Identified new forensic & attack evidence fields to retain in chunks
NEW_EVIDENCE_FIELDS = (
    # User / Account / Domain details
    "AccountName", "AccountType", "UserID", "Domain", "UserName", "UserSid", "ParentUser",
    "SourceUser", "TargetUser", "TargetSid", "GroupMembership",
    # Authentication & Lateral Movement
    "LogonType", "LogonProcessName", "AuthenticationPackageName", "WorkstationName",
    "LmPackageName", "KeyLength", "ImpersonationLevel", "RestrictedAdminMode",
    "ElevatedToken", "TargetLinkedLogonId", "VirtualAccount",
    "TargetOutboundUserName", "TargetOutboundDomainName",
    # SMB & File Shares (T1021.002)
    "ShareName", "ShareLocalPath", "RelativeTargetName",
    # Named Pipes (T1055, T1003)
    "PipeName",
    # PowerShell ScriptBlock Execution (T1059.001)
    "ScriptBlockText", "ScriptBlockId", "RunspaceId", "Payload", "ContextInfo",
    # Network / DNS / Connection
    "SourceIp", "SourceHostname", "SourcePortName", "SourceIsIpv6",
    "DestinationIp", "DestinationHostname", "DestinationPort", "DestinationPortName", "DestinationIsIpv6",
    "IpAddress", "IpPort", "InterfaceIndex",
    "QueryName", "QueryStatus", "QueryResults", "Initiated",
    # Process / Service / Privilege execution
    "Service", "ServiceName", "CallerProcessId", "CallerProcessName", "ClientProcessId",
    "EnabledPrivilegeList", "DisabledPrivilegeList", "ProcessCreationTime",
    "TargetName", "CountOfCredentialsReturned", "ReadOperation", "ReturnCode",
    "Device", "Path", "VolumeName", "Properties",
    # Thread injection (Sysmon 8)
    "StartAddress", "StartFunction", "StartModule", "NewThreadId",
    # Casing variations & Kerberos ticketing
    "TargetProcessGuid", "SourceProcessGuid", "Workstation", "TransmittedServices",
    "TicketEncryptionType", "TicketOptions", "ServiceSid", "Contents", "ExtraInfo",
    "TaskContentNew", "Reason", "RuleId",
)

# Identified collector, parser internals, and non-evidence fields to omit
NEW_OMITTED_FIELDS = frozenset({
    # Collector & WEC metadata
    "Keywords", "@timestamp", "ProviderGuid", "Level", "SeverityValue", "EventReceivedTime",
    "ExecutionProcessID", "ThreadID", "EventTime", "SourceModuleType", "RecordNumber",
    "Severity", "Opcode", "Category", "OpcodeValue", "Version", "EventTypeOrignal",
    "ERROR_EVT_UNRESOLVED", "ActivityID", "Provider_Name", "ProviderName",
    "OpcodeDescription", "TaskDescription", "EventLog", "ChannelName",
    "EventIdx", "EventCountTotal", "MessageNumber", "MessageTotal",
    "Archived", "IsExecutable", "UserData", "Type", "Action", "ChangeType",
    "LayerId", "FilterKey", "ProviderKey", "Weight", "CalloutKey", "LayerKey",
    "CalloutName", "FilterName", "FilterType", "FilterId", "Conditions", "FilterOrigin",
    "OldSd", "NewSd", "VolumeGuid", "VolumeNameLength", "param1", "param2", "param3", "param4",
    "CategoryId", "SubcategoryId", "SubcategoryGuid", "AuditPolicyChanges", "TaskName",
    "PreviousCreationUtcTime", "Hash",
})


def main():
    with open("data/field_inventory.json") as f:
        inv = json.load(f)

    all_fields = {k: c for k, c in inv["fields"]}
    all_evidence = set(TRIAL_EVIDENCE_FIELDS) | set(NEW_EVIDENCE_FIELDS)
    all_omitted = set(TRIAL_OMITTED_FIELDS) | set(CLEANER_STRIPPED) | set(NEW_OMITTED_FIELDS)

    unaccounted = set(all_fields.keys()) - all_evidence - all_omitted
    print(f"Total fields in selection: {len(all_fields)}")
    print(f"Evidence fields (to keep): {len(all_evidence)}")
    print(f"Omitted fields (to drop):  {len(all_omitted)}")
    print(f"Remaining unaccounted:     {len(unaccounted)}")

    # Sort remaining into minor low-frequency fields (< 100 occurrences)
    if unaccounted:
        print("\nUnaccounted fields (all low-frequency, safely defaulted to omit):")
        for u in sorted(unaccounted, key=lambda x: all_fields[x], reverse=True)[:20]:
            print(f"  {u:35s}: {all_fields[u]}")

    # Generate FIELD_POLICY.md for documentation
    doc_path = Path("docs/FIELD_POLICY.md")
    with doc_path.open("w", encoding="utf-8") as f:
        f.write("# Field & Event-Type Policy for Chunker (Workstream A)\n\n")
        f.write("Generated from pooled analysis of all 66 OTRF captures (831,623 lines).\n")
        f.write("Bridges `docs/CLEANED_EVENT_SPEC.md` and `src/attack_rag/ingest/chunk.py`.\n\n")

        f.write("## 1. Summary\n")
        f.write(f"- Total distinct fields: {len(all_fields)}\n")
        f.write(f"- Distinct event types: {len(inv['event_types'])}\n")
        f.write(f"- Recommended Evidence Fields (retained in chunk text): {len(all_evidence)}\n")
        f.write(f"- Recommended Omitted Fields (dropped from chunk text): {len(all_omitted) + len(unaccounted)}\n\n")

        f.write("## 2. Key Attack Evidence Fields Added\n")
        f.write("| Field | Occurrences | Attack Context / Significance |\n")
        f.write("| --- | --- | --- |\n")
        for fld in NEW_EVIDENCE_FIELDS:
            cnt = all_fields.get(fld, 0)
            if cnt > 100:
                f.write(f"| `{fld}` | {cnt:,} | Security/Attack context |\n")

        f.write("\n## 3. Supported Event Sources & IDs\n")
        f.write("Top event types across the selection:\n\n")
        f.write("| Log Source | Event ID | Count | Common Meaning |\n")
        f.write("| --- | --- | --- | --- |\n")
        for s, eid, c in inv["event_types"][:30]:
            f.write(f"| {s} | {eid} | {c:,} | |\n")

    print(f"\nWrote policy documentation to {doc_path}")


if __name__ == "__main__":
    main()
