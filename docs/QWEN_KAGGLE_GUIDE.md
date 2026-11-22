# Qwen loading and evaluation on Kaggle

Updated 2026-11-22. For teammates running or reviewing the development evaluation.

We download a pretrained Qwen model into Kaggle and run inference on one Kaggle GPU.
The notebook launches code from a pinned GitHub commit; it is not a hosted Qwen chat
service. No training or fine-tuning takes place in the current evaluation.

For executable setup, restore, pilot, scoring and resume instructions, follow
[the development runbook](KAGGLE_EVAL_DEV_RUN.md). This guide explains what those
steps do. An opt-in memory-efficient path has now passed the eight-answer pilot;
the full development comparison and team review remain pending.

## The model we use

`Qwen/Qwen2.5-7B-Instruct` is an instruction-following language model released by
the Qwen team at Alibaba Cloud. The published model has about 7.6 billion
parameters, the learned numerical values used to generate text. Its weights are
available under Apache 2.0. “Open-weight” is the precise description here; access
to weights does not mean that its complete original training data is published.
See the [official model card](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct).

“Pretrained” means its developers have already trained it. “Instruct” means it has
also been trained to follow instructions. Our project supplies questions and log
evidence to this existing model, without changing its learned parameters.
SFT and LoRA fine-tuning are out of the current scope (D13).

## What each component does

| Component | Role in our evaluation |
| --- | --- |
| Kaggle | Provides the notebook session, files, CPU and GPU. |
| GitHub repository | Holds the versioned code, configuration and prompts. |
| Hugging Face Hub | Hosts the tokenizer and pretrained Qwen model files we download. |
| Transformers | Loads those files, applies Qwen's chat format and calls generation. |
| bitsandbytes | Loads model weights in a compressed 4-bit representation. |
| PyTorch and CUDA | Execute model calculations on the GPU. |
| MiniLM | Embeds the search question for retrieval; it does not write the answer. |
| Chroma | Searches stored log vectors and returns candidate evidence chunks. |
| Qwen | Reads the assembled prompt and generates the answer. |

Qwen does not connect to Chroma itself. Our Python code retrieves evidence and
places the selected text into Qwen's prompt.

## How Qwen gets loaded

1. Clone a named repository commit and install the locked GPU dependencies using
   `scripts/setup_gpu_host.sh`. Keep the checkout clean and generated files outside it.
2. Set `CUDA_VISIBLE_DEVICES=0` before the GPU libraries load. Even if Kaggle allocates
   two T4 devices, our evaluation uses only the first one.
3. The evaluation runner creates `LocalClient`, implemented in
   [`src/attack_rag/llm/local_client.py`](../src/attack_rag/llm/local_client.py).
4. `AutoTokenizer.from_pretrained(...)` loads Qwen's tokenizer. It converts text into
   token IDs and supplies the conversation template expected by the model.
5. `AutoModelForCausalLM.from_pretrained(...)` loads the weights. Our client requests
   4-bit NF4 quantization with double quantization and float16 computation on GPU 0.
6. The client calls `model.eval()` and generates under PyTorch inference mode.
   These are inference operations, not training steps or gradient updates.

The model files are cached after download within the environment. A subsequent
process can reuse that download, but must still load the model into GPU memory.
Our current command-line evaluation launches separate processes for the conditions
and budgets. Do not assume their GPU model instance is shared or that the session
cache will survive a new Kaggle session.

The relevant defaults are in [`configs/default.yaml`](../configs/default.yaml):
Qwen2.5-7B-Instruct, 4-bit loading, temperature 0, seed 42 and no adapter. The pilot
explicitly used a 512-token answer cap. The cap and evidence budget are not yet frozen.

## How a question becomes an answer

1. `scripts/run_eval.py` reads a development question and identifies its capture.
2. The selected condition prepares evidence from that capture:

   | Condition | Evidence preparation |
   | --- | --- |
   | No retrieval, CLI name `unguided` | Uses a seeded sample of whole cleaned events, packed within the evidence budget. It is not a prompt with no logs. |
   | RAG, CLI name `rag` | Embeds the question with MiniLM, searches Chroma within the capture, and packs retrieved log parts into the evidence budget. |

3. The runner combines the instructions, question and selected evidence into a prompt.
4. Qwen's tokenizer applies the chat template and converts the prompt into token IDs.
5. `model.generate(...)` produces answer tokens, up to the configured answer cap.
6. The tokenizer decodes the newly generated tokens into text. The runner saves the
   answer and run records rather than treating the response as an established fact.
7. `scripts/score_run.py` evaluates the saved outputs against ground truth;
   `scripts/compare_runs.py` compares conditions. The ground-truth answer is not
   supplied to Qwen in its generation prompt.

The main saved files are `outputs.jsonl` and `manifest.json`. They record answers,
evidence references and reproducibility information. See the runbook for scoring
and comparison paths; do not recreate the experiment with ad hoc notebook prompts.

## What the token budgets mean

The proposed comparison uses 3,000 and 6,000 **Qwen evidence tokens**, with a maximum
of 512 newly generated answer tokens. Instructions, the question and chat formatting
also occupy input tokens, so the evidence budget is not the complete prompt length.
MiniLM's 256-token embedding limit is a separate limit measured with a different tokenizer.

Both conditions use the same model, quantization, answer cap and evidence budget.
However, they differ in evidence units as well as selection: no retrieval uses whole
events, while RAG uses indexed parts. This is a methodological limitation to retain
when interpreting the comparison.

Temperature 0 uses greedy decoding. It reduces sampling variability, but is not a
guarantee of identical output across different hardware, kernels or software versions.
Keep execution settings consistent and record the commit and environment.

## Pilot status on 2026-11-22

Execution commit: `7e35b6222e51bb829a7edfe879f4c86ff7702b92`.

- Kaggle setup passed 276 tests with one warning.
- The development index restore verified 2,174 file checksums. Input and retrieval
  preflight completed seven capture audits and 192 search checks across 48 questions.
  These are engineering checks, not proof of answer accuracy or evidence relevance.
- The planned pilot was two questions per condition at each budget: eight answers.
- The 3,000-token no-retrieval and RAG runs each produced two answers: four total.
  Their limited runs show `aborted` in the manifests; they are not full 48-question runs.
- The 6,000-token no-retrieval run failed with CUDA out of memory in the attention
  path. It requested another 4.29 GiB when approximately 3.88 GiB was free.
  The 6,000-token RAG pilot was not reached.
- A private backup was uploaded, downloaded and verified against all 21 file
  checksums. The idle GPU session was then stopped. No memory fix is applied yet.

Four-bit loading reduces weight memory, but input processing, attention and generation
also need GPU memory. Loading successfully therefore does not establish that every
prompt length will fit. The failure is not evidence that the Chroma index needs rebuilding.

Subsequent candidate execution at `51386e3` used `llm.attention_backend=efficient_sdpa`
in all four conditions and generated all eight answers without a memory error.
The setting is opt-in; default `auto` remains unchanged. Manifests record the selected
path and resolved model revision, and cache keys prevent cross-path answer reuse.
The repeat pilot covered two questions from one development capture. One answer
mixed a technique list with NONE and needs Michael's private review; no parser or
prompt was changed. Backup upload needed a shorter-title metadata recovery, then
all 25 file hashes passed on restore and on Xin's Mac. The GPU session is off.

Preserve the original failed attempt and the recovery records.
Only after the pilot passes and is reviewed should we run all 48 development questions
at both budgets and conditions: 192 answers. Xin and Michael then review results to
freeze settings before the 59-capture test-index build and held-out evaluation.

## Sharing and reproducibility rules

- Use only the seven development captures for this work. Do not inspect or tune on
  the 59 held-out test captures before the freeze.
- Keep credentials in Kaggle Secrets, never in cells, output, Git or chat.
- Keep answer text, evidence IDs and detailed diagnostic artifacts private from
  Michel, the blinded query author (D6). Share pooled summaries and this guide.
- A private backup under Xin's account does not automatically give teammates access.
  Do not add collaborators to evidence artifacts without checking the blinding rules.
- Record the clean Git commit, GPU, settings and allocation/runtime information.
  Saved index and run artifacts must survive session loss through verified backups.
- Do not reuse old run folders after changing the commit, prompt or settings. Follow
  the runbook's exact resume requirements when continuing an unchanged run.

## Files to read next

1. [Development evaluation runbook](KAGGLE_EVAL_DEV_RUN.md) for the operational steps.
2. [D36 index restore](KAGGLE_D36_RESTORE.md) for restoring and checking the saved index.
3. [RAG arm](RAG_ARM.md) for retrieval, evidence packing and methodological limitations.
4. [Local model client](../src/attack_rag/llm/local_client.py) for model loading and generation.
5. [Default configuration](../configs/default.yaml) for the settings and override names.
