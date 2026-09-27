# Trial evaluation queries

Capture: SDWIN-201018195009 (OTRF Security-Datasets commit d9d40ef). Correct answer for every query: {T1003.001}.
Author: Michel. Written before any prompt work (D6).

Rules (D14 and trial leakage findings). A query must not contain:
- the technique ID or name (T1003, "credential dumping", "OS Credential Dumping");
- words from the sub-technique name or the capture metadata: "LSASS", "memory dump", "comsvcs", "MiniDump", "rundll32";
- anything that only makes sense if you have already seen the answer.

Question types, adapted from Cadet et al. [3], Section 4.3:
- Identification: what happened, which host, process, account or file is involved.
- Timeline: in what order things happened, what came before or after.
- Remediation: what an analyst should contain, collect or check next.

In [3] these ask for indicators (hosts, domains). Here every answer is scored as technique IDs, so a timeline or
remediation question still has to be answerable by naming the behaviour. Mix the three types.

| # | Query | Type (identification / timeline / remediation) |
| --- | --- | --- |
| 1 | | |
| 2 | | |
| 3 | | |
| 4 | | |
| 5 | | |
| 6 | | |
| 7 | | |
| 8 | | |
| 9 | | |
| 10 | | |
