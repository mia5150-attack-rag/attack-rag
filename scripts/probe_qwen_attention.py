"""Role in the study: an engineering diagnostic behind the attention setting of the reported runs
(`llm.attention_backend=efficient_sdpa`, report Appendix C; src/attack_rag/llm/efficient_attention.py). It measures
the memory of the attention step on made-up tensors of a chosen length on the T4, to find out why long prompts ran
out of memory. It loads no model and reads no project data, and it produces no result of the study.

Synthetic attention diagnostic for the Qwen T4 memory investigation.

No models, captures, questions, labels, credentials or network access. This is
not an evaluation result or a substitute for a real-model pilot. Separate child
processes isolate CUDA allocations. The efficient candidate explicitly repeats
KV heads and disallows silent fallback to the math kernel.

References:
https://github.com/huggingface/transformers/blob/v5.0.0/src/transformers/integrations/sdpa_attention.py
https://docs.pytorch.org/docs/2.10/generated/torch.nn.functional.scaled_dot_product_attention.html
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

MODES = ("gqa_auto", "repeat_efficient")


def sequence_length(value: str) -> int:
    length = int(value)
    if not 1 <= length <= 8192:
        raise argparse.ArgumentTypeError("sequence length must be between 1 and 8192")
    return length


def child_command(mode: str, length: int) -> list[str]:
    if mode not in MODES:
        raise ValueError("unknown attention probe mode")
    sequence_length(str(length))
    return [sys.executable, str(Path(__file__).resolve()), "--child", mode,
            "--sequence-length", str(length)]


def probe(mode: str, length: int) -> dict:
    # Must precede importing torch. Refuse an ambiguous multi-device setting.
    visible = os.environ.setdefault("CUDA_VISIBLE_DEVICES", "0")
    if visible != "0":
        return {"mode": mode, "status": "failed", "error": "requires CUDA_VISIBLE_DEVICES=0"}
    import torch
    from torch.nn.attention import SDPBackend, sdpa_kernel
    from torch.nn.functional import scaled_dot_product_attention as sdpa

    result = {"mode": mode, "sequence_length": length, "torch": torch.__version__,
              "scope": "synthetic attention only; not full Qwen memory"}
    if not torch.cuda.is_available():
        return dict(result, status="unavailable", error="CUDA GPU required")
    result.update(gpu=torch.cuda.get_device_name(0),
                  capability=list(torch.cuda.get_device_capability(0)))
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)

    def tensors(n):
        # Qwen2.5-7B: 28 query heads, 4 KV heads, head dimension 128.
        return (torch.randn(1, 28, n, 128, device="cuda:0", dtype=torch.float16),
                torch.randn(1, 4, n, 128, device="cuda:0", dtype=torch.float16),
                torch.randn(1, 4, n, 128, device="cuda:0", dtype=torch.float16))

    def efficient(q, k, v):
        k = k.repeat_interleave(7, dim=1)
        v = v.repeat_interleave(7, dim=1)
        with sdpa_kernel(backends=[SDPBackend.EFFICIENT_ATTENTION]):
            return sdpa(q, k, v, is_causal=True, dropout_p=0.0)

    try:
        with torch.inference_mode():
            if mode == "repeat_efficient":
                # Check causal semantics on small identical inputs before stress testing.
                q, k, v = tensors(64)
                with sdpa_kernel(backends=[SDPBackend.MATH]):
                    expected = sdpa(q, k, v, is_causal=True, dropout_p=0.0, enable_gqa=True)
                actual = efficient(q, k, v)
                result["small_reference_max_abs_error"] = (actual - expected).abs().max().item()
                result["small_reference_close"] = bool(torch.allclose(actual, expected, rtol=1e-2, atol=1e-2))
                if not result["small_reference_close"]:
                    raise RuntimeError("small synthetic reference comparison failed")
                del q, k, v, expected, actual
                torch.cuda.empty_cache()
            q, k, v = tensors(length)
            torch.cuda.reset_peak_memory_stats(0)
            start = time.monotonic()
            if mode == "gqa_auto":
                output = sdpa(q, k, v, is_causal=True, dropout_p=0.0, enable_gqa=True)
            else:
                output = efficient(q, k, v)
            torch.cuda.synchronize(0)
            result.update(status="completed", seconds=round(time.monotonic() - start, 4),
                          output_shape=list(output.shape),
                          finite=bool(torch.isfinite(output).all().item()))
    except Exception as error:
        # Only synthetic inputs are involved; no capture or credential output.
        result.update(status="failed", error_type=type(error).__name__, error=str(error)[:1800])
    result["peak_allocated_bytes"] = torch.cuda.max_memory_allocated(0)
    result["peak_reserved_bytes"] = torch.cuda.max_memory_reserved(0)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sequence-length", type=sequence_length, default=6500,
                        help="synthetic input length, not the evidence budget (default 6500)")
    parser.add_argument("--output", type=Path, help="new JSON receipt; never overwrite an existing receipt")
    parser.add_argument("--child", choices=MODES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        print(json.dumps(probe(args.child, args.sequence_length)))
        return 0
    if args.output and args.output.exists():
        parser.error("output exists; preserve the prior diagnostic")
    results = []
    for mode in MODES:
        process = subprocess.run(child_command(mode, args.sequence_length),
                                 capture_output=True, text=True, timeout=180,
                                 env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"))
        try:
            result = json.loads(process.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            result = {"mode": mode, "status": "failed", "error": "child produced no JSON receipt"}
        result["exit_code"] = process.returncode
        # Framework backend warnings are useful here; inputs are entirely synthetic.
        result["backend_warnings"] = process.stderr[-4000:]
        results.append(result)
    receipt = {"purpose": "diagnostic only; no configuration adoption", "results": results}
    encoded = json.dumps(receipt, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(encoded + "\n")
    print(encoded)
    return 0 if all(r["status"] == "completed" and r.get("finite") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
