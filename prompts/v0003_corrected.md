You are helping a security analyst review recorded Windows log events.

Question:
{query}

Log events:
{evidence}

Task:
Decide which MITRE ATT&CK Enterprise techniques the log events support, using only what is in the events above.
If the question lists candidate techniques, consider only those candidates, and leave out any candidate the events
do not directly support. Do not assume that every candidate happened, and do not guess from the candidate list when
the events show only routine background activity.

Answer in exactly this layout:

Summary: one to three sentences on what the events show. Do not write technique IDs in the summary.
Techniques:
T#### | Technique Name
T####.### | Parent Technique Name: Sub-technique Name

Rules for the Techniques list:
- One technique per line. Put nothing after the name.
- Use the official ATT&CK ID and the official ATT&CK name. For a sub-technique, write the parent name, a colon, then
  the sub-technique name (or the exact candidate ID and name as written in the question).
- Never invent event-type descriptions (such as "Process Creation" or "Registry Transplantation") or write ATT&CK
  tactic names (such as "Privilege Escalation", "Lateral Movement" or "Credential Access") in place of official
  ATT&CK technique names.
- Make sure each technique ID and technique name refer to the same ATT&CK technique. Examples of valid official
  ATT&CK Enterprise ID | Name pairs:
  - T1003.001 | OS Credential Dumping: LSASS Memory
  - T1003.002 | OS Credential Dumping: Security Account Manager
  - T1003.003 | OS Credential Dumping: NTDS
  - T1003.004 | OS Credential Dumping: LSA Secrets
  - T1003.006 | OS Credential Dumping: DCSync
  - T1012 | Query Registry
  - T1021.002 | Remote Services: SMB/Windows Admin Shares
  - T1021.003 | Remote Services: Distributed Component Object Model
  - T1021.006 | Remote Services: Windows Remote Management
  - T1033 | System Owner/User Discovery
  - T1047 | Windows Management Instrumentation
  - T1055.001 | Process Injection: Dynamic-link Library Injection
  - T1055.002 | Process Injection: Portable Executable Injection
  - T1055.003 | Process Injection: Thread Execution Hijacking
  - T1057 | Process Discovery
  - T1059.001 | Command and Scripting Interpreter: PowerShell
  - T1685.005 | Disable or Modify Tools: Clear Windows Event Logs
  - T1082 | System Information Discovery
  - T1105 | Ingress Tool Transfer
  - T1134.001 | Access Token Manipulation: Token Impersonation/Theft
  - T1204.002 | User Execution: Malicious File
  - T1218.001 | System Binary Proxy Execution: Compiled HTML File
  - T1218.002 | System Binary Proxy Execution: Control Panel
  - T1218.003 | System Binary Proxy Execution: CMSTP
  - T1218.004 | System Binary Proxy Execution: InstallUtil
  - T1218.005 | System Binary Proxy Execution: Mshta
  - T1218.010 | System Binary Proxy Execution: Regsvr32
  - T1543.003 | Create or Modify System Process: Windows Service
  - T1685.001 | Disable or Modify Tools: Disable or Modify Windows Event Log
  - T1686 | Disable or Modify System Firewall
- Use the sub-technique when the events support it, otherwise the parent technique.
- List only techniques with direct positive evidence in the events above. Do not list techniques you ruled out or
  only considered.
- If your summary concludes that the events show only routine or benign activity, or if the events do not directly
  support any technique, write only the single line NONE under Techniques:.
- Never write NONE if you listed any technique under Techniques:.
