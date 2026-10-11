# Data selection: which captures we use, and why

How we chose captures from the Mordor/OTRF dataset. It answers the instructor's approval note (a fixed, manageable
subset of techniques and log sources) and the proposal's task for 11 Oct. Decisions D26 to D28 in `docs/DECISIONS.md`
record the outcome.

Status: decided by Michel, 2026-10-11, for team review. Counts come from the capture metadata and the committed files
at the pinned dataset commit `d9d40ef`.

---

## 1. The short version

We use **66 captures**, Windows host logs only, committed to the repo as published.

- **59 atomic captures**: each records one technique, from six technique families with at least 6 captures each.
- **7 compound captures**: full multi-step LSASS attacks, the only data that support the incident use case.

Together they support all three use cases in the proposal (advisory, proactive review, incident). Every rule below
can be checked from the metadata alone, so nobody had to read events to decide what goes in.

## 2. The rule

1. Take the Windows atomic captures that carry exactly one ATT&CK label (98 of the 100 Windows atomic captures do).
2. Count them by parent technique (T1003.001 counts as T1003). Keep every parent with **at least 6** such captures.
3. Add the 7 LSASS compound captures (campaigns 01 to 07). They are the only multi-step Windows attacks; the incident
   use case needs a chain of steps to reconstruct.
4. Drop captures whose published label plainly does not match their title and tool (Section 4).
5. Use host log files only. Network files are left out.

Step 2 is applied to the published metadata before step 4, so the families do not change after the fact.
`scripts/select_otrf_captures.py` applies the rule to an OTRF checkout and reproduces the selection exactly.

## 3. What we use

| Family | What it is | Captures | Files | Zipped | Events (min / median / max per capture) |
| --- | --- | --- | --- | --- | --- |
| T1003 | Credential dumping: LSASS memory, SAM, NTDS, DCSync, LSA secrets | 17 | 17 | 7.8 MB | 118 / 6,026 / 16,843 |
| T1021 | Remote services: SMB, DCOM, WinRM | 14 | 14 | 9.7 MB | 349 / 4,316 / 37,814 |
| T1047 | WMI, another way to run commands remotely | 6 | 6 | 3.7 MB | 2,343 / 5,471 / 12,278 |
| T1055 | Process injection | 5 | 5 | 2.1 MB | 282 / 692 / 12,200 |
| T1218 | Running code through trusted Windows programs (control family) | 10 | 10 | 1.4 MB | 1,127 / 1,303 / 2,390 |
| T1562 | Impairing defences, mostly turning off Windows event logging | 7 | 18 | 9.5 MB | 2,366 / 21,457 / 55,325 |
| LSASS | Multi-step attacks ending in an LSASS dump, 7 to 10 labels each | 7 | 7 | 21.0 MB | 40,568 / 53,698 / 59,707 |
| **All** | | **66** | **77** | **55 MB** | **118 / 5,496 / 59,707** |

Events are counted as lines in each JSON file (one event per line, as in the trial). Total: about 832,000 events,
1.9 GB unzipped.

Why these families work for the study:

- **Look-alikes.** Within T1003, and across T1021 and T1047, techniques share a goal but leave different traces.
  Telling them apart requires reading the evidence, which is what the project tests.
- **A control.** In T1218 the program names (mshta, regsvr32, cmstp) appear in both the logs and the ATT&CK
  descriptions, so keyword search should do well. If RAG wins elsewhere but not here, the result is more credible.
- **Incident chains.** Only the LSASS campaigns have several connected steps in one capture.

## 4. What we left out, and why

| Left out | Reason |
| --- | --- |
| Parent techniques with fewer than 6 single-label captures (23 of 29 parents) | Too few to measure |
| Linux and AWS captures | Different platform and log format |
| Golden SAML and Log4Shell (compound) | Depend on cloud or Linux and network logs |
| PurpleSharp AD Playbook I, APT Simulator Cobalt Strike | The only multi-label atomic captures; labels mostly outside our families |
| Network log files | Fixed log source: host logs only |
| SDWIN-190319145126, SDWIN-200921230246 (Rubeus ASKTGT) | Labelled T1003.003 (NTDS dumping), but the tool requests Kerberos tickets |
| SDWIN-201028191914 (Windows Vault Web Credentials) | Labelled T1055 (process injection), but it reads stored credentials |

Keeping a wrong label would score a system that reads the evidence correctly as wrong, which penalises the behaviour
we are trying to measure. T1055 keeps 5 captures after the drop; the threshold was applied before it.

## 5. Where the data lives

| Location | Contents | Who reads it |
| --- | --- | --- |
| `data/raw/otrf/` | The 77 original zip files, unchanged, in the dataset's own folder layout | Ingest |
| `data/raw/otrf/MANIFEST.csv` | Capture ID, file, source URL at the pinned commit, size, SHA-256. No labels. | Ingest, verification |
| `data/labels/otrf/SELECTION.csv` | Capture ID, family, labels, title | Evaluation only |
| `data/labels/otrf/metadata/` | The 66 original metadata YAML files | Evaluation only (`load_capture_labels`) |

`python scripts/verify_otrf_data.py` checks every file against the manifest. The manifest carries no labels, but the
file names and folders do (for example `credential_access/.../lsass_memory_dump`). Paths must never reach the index
or a prompt (D4).

Two metadata errors were corrected when building the manifest: the NTDS shadow-copy capture (SDWIN-230718150800)
links a file that does not exist, so the file with the matching name is used; SharpSC Stop Service
(SDWIN-200806031938) lists a network file as a host file, so only the host file is used.

## 6. What this means for the next steps

| Point | Consequence |
| --- | --- |
| The trial capture was unusually small | Most captures have thousands of events; finding the attack is a needle-in-a-haystack problem in every family, not only the LSASS campaigns. A person cannot check label completeness by reading a whole capture. |
| Some captures have several files | Four T1562 captures ship 2 to 6 files each, 18 files for the family (variants via cmd, PowerShell or registry, before or after reboot). Proposed: index all of a capture's files under one capture ID (D28). |
| Scale | About 832,000 events. At the pilot's rate of 2.3 chunks per event, about 1.9 million chunks. Cleaning (noise filtering, deduplication) matters before embedding. |
| Label sets on the LSASS campaigns are almost the same | A "most common answer" baseline is needed for that group. |
| Labels that cannot be seen in host logs | The LSASS campaigns include T1587.001 and T1608.001 (preparation before the attack) and T1041 (may only show in network logs). Scoring rule open under D24. |
| T1562 disables the logging we read | Some of its evidence may be the absence of events. Worth a note in the analysis. |

The proposed cleaning steps that follow from this table are in `docs/CLEANING_WORKFLOW.md`.
