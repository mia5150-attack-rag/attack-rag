Prompt files, one per version: `v0001.md`, `v0002.md`, and so on. Append-only. The prompt
hash is recorded in each run manifest, so results stay traceable to the exact text that produced them.

Prompts used to generate evaluation queries live in `query_generation/`, numbered the same way and also append-only.
They are kept apart so their versions never mix with the systems' prompt versions.
