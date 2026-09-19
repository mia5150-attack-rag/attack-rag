Thin command-line entry points go here once the modules they call exist
(for example `run_ingest.py`, `run_eval.py`). Keep logic in `src/attack_rag/`; scripts only parse
arguments, load the config, and call into the package.
