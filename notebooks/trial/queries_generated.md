# Trial queries, LLM-drafted (30) (superseded)

Superseded 2026-09-27 by the reviewed ChatGPT set in `queries.md`. Kept for comparison only; not used in the trial.

Drafted by Claude (Anthropic) on 2026-09-27 following PRIMER Section 6. Status: proposed, pending Michel's review.
The drafter had read the capture's events, which breaks Section 6 constraint 1. These queries are for the trial only
and cannot serve as the hand-written check set (that stays in queries.md).

Capture: SDWIN-201018195009. Label: {T1003.001}. ATT&CK source: mitre/cti commit 8543c5b (Enterprise ATT&CK, modified 2026-07-31).
Decoys: seeded random draw (seed 42) from Windows techniques, excluding T1003.001, its parent T1003, and techniques
that are plausibly present but unlabelled in this capture: T1059, T1059.001 (PowerShell), T1218, T1218.011 (Rundll32),
T1070, T1070.001 (the capture contains a Security 1102 log-cleared event).

Checks run on every query (candidate lists exempt): forbidden terms (none found); two-word overlap with the T1003 and
T1003.001 names and descriptions (only function-word pairs such as 'after a'); words shared with the capture events
(only scope and anchor words such as the host name, user and log source names).

| ID | Use case | Type | Anchor | Query | Candidate set (advisory only) |
| --- | --- | --- | --- | --- | --- |
| A1 | Advisory | identification |  | An advisory attributes these techniques to a group targeting our sector: {candidates}. Which of them show up on WORKSTATION5? | T1003.001, T1008, T1563.002 |
| A2 | Advisory | identification |  | Check this host's Sysmon and Security logs for any of these techniques from a recent advisory: {candidates}. | T1003.001, T1561.002, T1036, T1048.001 |
| A3 | Advisory | timeline |  | A recent advisory lists {candidates}. If any of them occurred on this host, in what order did they happen? | T1027.017, T1003.001, T1011.001 |
| A4 | Advisory | remediation |  | We received an advisory naming {candidates}. For any of these present on WORKSTATION5, what should we contain or collect first? | T1505.001, T1059.011, T1003.001 |
| A5 | Advisory | identification |  | Advisory techniques: {candidates}. Present on this host? | T1095, T1542.002, T1003.001, T1213.002 |
| A6 | Advisory | identification |  | Threat intel says an intrusion set we track uses {candidates}. Is there evidence of any of them in these logs, and what is it? | T1003.001, T1053.005, T1564.011, T1095, T1070.007 |
| A7 | Advisory | identification |  | Between 07:45 and 07:55 on 18 October 2020, did any activity on WORKSTATION5 match these advisory techniques: {candidates}? | T1134.002, T1003.001, T1614 |
| A8 | Advisory | timeline |  | Using the techniques listed in the advisory ({candidates}), work out which ones happened here and what preceded each. | T1218.001, T1560.002, T1003.001 |
| A9 | Advisory | remediation |  | Given the advisory's techniques {candidates}, which ones need follow-up on this workstation, and what should we preserve? | T1574.010, T1027.010, T1003.001, T1499.001, T1102.003, T1547.002 |
| A10 | Advisory | identification |  | Confirm or rule out each of these advisory techniques on WORKSTATION5: {candidates}. | T1003.001, T1552.003, T1071.002 |
| P1 | Proactive | identification |  | Review WORKSTATION5's logs for 18 October 2020 and map any suspicious activity to ATT&CK techniques. |  |
| P2 | Proactive | identification |  | Anything suspicious on this host? |  |
| P3 | Proactive | timeline |  | Walk through the notable activity on WORKSTATION5 in this capture in chronological order and label any adversary behaviour. |  |
| P4 | Proactive | remediation |  | Routine review of this workstation's Sysmon and Security events: is there anything we should act on, and which techniques does it correspond to? |  |
| P5 | Proactive | identification |  | Summarize any adversary techniques visible in this host's event logs. |  |
| P6 | Proactive | identification |  | Weekly hunt: flag and classify any activity on WORKSTATION5 that looks like an attacker rather than a normal user. |  |
| P7 | Proactive | identification |  | Which ATT&CK techniques, if any, are evident in these logs? |  |
| P8 | Proactive | timeline |  | Did anything unusual happen on this host during the logging window, and when did it start? |  |
| P9 | Proactive | identification |  | Baseline check on WORKSTATION5: what deviates from normal Windows activity? |  |
| P10 | Proactive | remediation |  | From a standing review of these logs, what would you escalate to the incident team, and why? |  |
| I1 | Incident | identification | user wardog | User wardog on WORKSTATION5 was flagged by an alert at about 07:50. What did this account do around that time? |  |
| I2 | Incident | identification | process 6100 | Process 6100 on WORKSTATION5 triggered an alert. What did it lead to on this host? |  |
| I3 | Incident | timeline | time window | Our monitoring raised an alert on WORKSTATION5 between 07:49 and 07:51 on 18 October 2020. Reconstruct what happened in that window. |  |
| I4 | Incident | identification | host | WORKSTATION5 has been isolated after a suspected compromise. What attacker activity do the logs show? |  |
| I5 | Incident | remediation | user wardog | The account wardog may be compromised. Based on its activity on WORKSTATION5, what else is at risk and what should we reset or collect? |  |
| I6 | Incident | timeline | process 6100 | Build a timeline of everything process 6100 and the processes it started did on this host. |  |
| I7 | Incident | identification | process 4824 | Process 4824 on WORKSTATION5 was flagged. What was it doing? |  |
| I8 | Incident | remediation | time point | An alert fired at 07:50:06 on WORKSTATION5. What happened just before and after, and what should we preserve? |  |
| I9 | Incident | timeline | user wardog | Trace wardog's activity on WORKSTATION5 step by step from the first suspicious action. |  |
| I10 | Incident | identification | host and time | WORKSTATION5, 18 Oct 2020, 07:50. What happened? |  |
