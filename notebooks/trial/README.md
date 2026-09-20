# Two-day trial (proposal Section 6)

Exploratory work lives here, outside the package. The handbook says: do not tune the model, do not
write clean code, do not build abstractions. Port only what proves useful into `src/attack_rag/`.

Checklist, from the handbook and the proposal. Write down what fails as well as what works.

1. Download one Mordor capture. Record size, file format, and licence.
2. Open it and read a few events by hand.
3. Confirm the label schema on the actual metadata file (where `attack_mappings` sits, and whether labels are per capture).
4. Build about 10 hand-made queries for that capture. Wording must not contain technique names or descriptions.
5. Run the keyword baseline. Print one precision or F1 number.
6. On Kaggle (`docs/KAGGLE.md`): confirm the accelerator and that Internet and the GitHub token work, install with
   `scripts/setup_gpu_host.sh`, load the local model in 4-bit, and time one generation. Note peak GPU memory and install problems.
   If time allows, time a smaller Qwen in 16-bit as well. These timings feed the compute arithmetic in Section 8.
   If the run works, write the lock file with `scripts/pin_env.py`.
7. Put the number, or what went wrong, in the proposal.
