# AI assistance log

## Rules for this project (Project Brief and Handbook)

The syllabus AI rule covers assignments. The project has its own rule.

- Allowed: coding, debugging, reading papers, improving writing.
- Required: a short paragraph in the report appendix naming the tools and what each was used for.
- An LLM that is part of the method (Qwen, and any LLM used to write evaluation queries) is described in the Method section.
- Prohibited: submitting anything unchecked. A made-up citation, an invented number, or a method you cannot explain counts as academic fraud.
- Every reference an AI tool gives must be checked against the source.
- Making up results or reporting only the runs that worked falls under Regulation A-4. Keep failed runs.

## Working practice

1. AI may draft. A person runs and reads the code before it is committed.
2. The other team member reviews every pull request, and each of us must be able to explain all of the code.
3. Each PR description says which AI tool was used and for what.
4. Add a row below when an AI tool contributes. Use it to write the appendix paragraph.

## Log

| Date | Person | Tool | Used for | Checked by |
| --- | --- | --- | --- | --- |
| 2026-09-19 | Michel | Claude | Repository layout, interface contracts, stubs with docstrings, config and run-manifest infrastructure, response-cache key, planning documents, tests for that infrastructure. Pipeline logic (parsing, chunking, retrieval, prompting, technique resolution, baseline, metrics, evaluation runner) left unwritten by choice. | Tests run (27 passed, 5 expected-fail). Claims about labels checked against OTRF metadata docs. To be reviewed by Michael. |
| 2026-09-19 | Michel | Claude | Environment tooling: package-version helper, lock-file generator, GPU-host setup script (syntax checked only, not run on Kaggle), manifest extension, Kaggle runbook, tests for these. Kaggle-specific details in the runbook are marked (verify). | Tests run (32 passed, 5 expected-fail). Setup script and runbook untested on Kaggle. To be reviewed by Michael. |
