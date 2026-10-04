"""Trial step 6: load a local Qwen model on one Kaggle T4, time generations, record peak GPU memory.

Throwaway trial code (see README.md in this folder). Not an evaluation: the answer text is printed
only to check that the model produces something sensible.

What it measures, for the compute arithmetic in proposal Section 8:
  - model load time (download excluded when the weights are already cached; the first run includes it)
  - prompt tokens, generated tokens, seconds and tokens per second for each timed run, after one warm-up
  - peak GPU memory allocated and reserved by PyTorch

The prompt imitates one RAG call: a system instruction, a block of raw events from the trial capture
cut to a token budget, and one trial query (P1). The capture is downloaded from the pinned OTRF commit
and checked against the SHA-256 recorded in NOTES.md step 1.

Quantization for the 4-bit run: NF4 with double quantization and float16 compute (the T4 has no
bfloat16). D17 requires the same setting in every arm, so this is the setting to carry forward.

Run from the repository root on the GPU host, after scripts/setup_gpu_host.sh:
    python notebooks/trial/step6_qwen_timing.py
    python notebooks/trial/step6_qwen_timing.py --model Qwen/Qwen2.5-3B-Instruct --quant none
Writes a JSON record to runs/. Not yet run: written 2026-09-28 without GPU access.
"""
from __future__ import annotations

import os

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "0")  # exactly one GPU, before torch is imported

import argparse
import hashlib
import io
import json
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import torch
import transformers
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

from attack_rag.envinfo import package_versions
from attack_rag.runlog import _git_dirty, _git_sha

CAPTURE_URL = ("https://raw.githubusercontent.com/OTRF/Security-Datasets/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/"
               "datasets/atomic/windows/credential_access/host/psh_lsass_memory_dump_comsvcs.zip")
CAPTURE_SHA256 = "0af9e920220d746432f0972be83ad057629695540aecd68c15869d190786e1ae"
CAPTURE_ZIP = Path("data/raw/psh_lsass_memory_dump_comsvcs.zip")
QUERIES = Path("notebooks/trial/queries.json")
QUERY_ID = "P1"

SYSTEM = ("You are a security analyst. Answer using only the Windows event log records provided. "
          "List the MITRE ATT&CK technique IDs the evidence supports, one per line, each with a one-line reason.")


def load_events() -> list[str]:
    if not CAPTURE_ZIP.exists():
        CAPTURE_ZIP.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading capture from {CAPTURE_URL}")
        CAPTURE_ZIP.write_bytes(urllib.request.urlopen(CAPTURE_URL, timeout=60).read())
    data = CAPTURE_ZIP.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != CAPTURE_SHA256:
        raise SystemExit(f"Capture SHA-256 mismatch: {digest}")
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        (name,) = zf.namelist()
        lines = zf.read(name).decode("utf-8").splitlines()
    return [line for line in lines if line.strip()]


def build_messages(tokenizer, events: list[str], query: str, budget: int) -> tuple[list[dict], int]:
    """Add events in file order until the event block reaches the token budget."""
    block, used, n = [], 0, 0
    for line in events:
        cost = len(tokenizer(line + "\n", add_special_tokens=False)["input_ids"])
        if used + cost > budget:
            break
        block.append(line)
        used += cost
        n += 1
    user = "Event records (JSON, one per line):\n" + "\n".join(block) + f"\n\nQuestion: {query}"
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], n


def load_model(name: str, quant: str):
    major = int(transformers.__version__.split(".")[0])
    dtype_key = "dtype" if major >= 5 else "torch_dtype"
    kwargs = {"device_map": {"": 0}, dtype_key: torch.float16}
    if quant == "4bit":
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        )
    return AutoModelForCausalLM.from_pretrained(name, **kwargs)


def generate(model, tokenizer, messages, max_new_tokens: int) -> tuple[str, int, int, float]:
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(text, return_tensors="pt").to(model.device)
    torch.cuda.synchronize()
    start = time.perf_counter()
    with torch.inference_mode():
        out = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
    torch.cuda.synchronize()
    seconds = time.perf_counter() - start
    prompt_len = inputs["input_ids"].shape[1]
    new = out[0, prompt_len:]
    return tokenizer.decode(new, skip_special_tokens=True), prompt_len, len(new), seconds


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--quant", choices=["4bit", "none"], default="4bit")
    ap.add_argument("--context-tokens", type=int, default=3000, help="token budget for the event block")
    ap.add_argument("--max-new-tokens", type=int, default=256)
    ap.add_argument("--runs", type=int, default=3, help="timed runs after one warm-up")
    args = ap.parse_args()

    if not torch.cuda.is_available():
        raise SystemExit("No GPU visible. Check the notebook accelerator setting.")
    gpu = torch.cuda.get_device_name(0)
    print(f"GPU: {gpu} (visible devices: {torch.cuda.device_count()})")
    print(f"Commit {_git_sha()}, dirty {_git_dirty()}")

    events = load_events()
    query = next(q["query"] for q in json.loads(QUERIES.read_text(encoding="utf-8"))["queries"]
                 if q["id"] == QUERY_ID)

    torch.manual_seed(42)
    t0 = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = load_model(args.model, args.quant)
    load_seconds = time.perf_counter() - t0
    print(f"Loaded {args.model} ({args.quant}) in {load_seconds:.1f} s; "
          f"allocated after load {torch.cuda.memory_allocated() / 2**30:.2f} GiB")

    messages, n_events = build_messages(tokenizer, events, query, args.context_tokens)
    torch.cuda.reset_peak_memory_stats()

    answer, prompt_len, n_new, secs = generate(model, tokenizer, messages, args.max_new_tokens)
    print(f"Warm-up: {prompt_len} prompt tokens ({n_events} events), {n_new} new tokens, {secs:.1f} s")

    runs = []
    for i in range(args.runs):
        answer, prompt_len, n_new, secs = generate(model, tokenizer, messages, args.max_new_tokens)
        runs.append({"prompt_tokens": prompt_len, "new_tokens": n_new, "seconds": round(secs, 2),
                     "new_tokens_per_second": round(n_new / secs, 2)})
        print(f"Run {i + 1}: {n_new} new tokens in {secs:.1f} s ({n_new / secs:.1f} tokens/s)")

    peak_alloc = torch.cuda.max_memory_allocated() / 2**30
    peak_reserved = torch.cuda.max_memory_reserved() / 2**30
    print(f"Peak GPU memory: {peak_alloc:.2f} GiB allocated, {peak_reserved:.2f} GiB reserved")
    print("\nAnswer (last run, for a sanity check only):\n" + answer)

    record = {
        "step": "trial step 6", "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": _git_sha(), "git_dirty": _git_dirty(), "gpu": gpu,
        "model": args.model, "quant": args.quant,
        "bnb_config": "nf4, double quant, float16 compute" if args.quant == "4bit" else None,
        "context_token_budget": args.context_tokens, "events_in_prompt": n_events, "query_id": QUERY_ID,
        "max_new_tokens": args.max_new_tokens, "load_seconds": round(load_seconds, 1),
        "runs": runs, "peak_allocated_gib": round(peak_alloc, 2), "peak_reserved_gib": round(peak_reserved, 2),
        "packages": package_versions(), "answer": answer,
    }
    out = Path("runs") / f"trial_step6_{args.model.split('/')[-1]}_{args.quant}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
