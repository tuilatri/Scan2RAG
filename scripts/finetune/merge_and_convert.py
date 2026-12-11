"""Merge the pilot LoRA adapter into the base weights and convert to GGUF (P24).

Heavy ML imports stay inside functions; command builders are pure so they are
unit-testable without a GPU stack.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_MODEL = "Qwen/Qwen3.5-2B"
DEFAULT_ADAPTER = ROOT / "data_experiments/qwen3.5-2b/data/finetune/pilot_v1/adapter"
DEFAULT_MERGED = ROOT / "data_experiments/qwen3.5-2b/data/finetune/pilot_v1/merged"
DEFAULT_GGUF = ROOT / "data_experiments/qwen3.5-2b/data/finetune/pilot_v1/qwen3.5-2b-lora-pilot-f16.gguf"
DEFAULT_QUANTIZED = ROOT / "data_experiments/qwen3.5-2b/data/finetune/pilot_v1/qwen3.5-2b-lora-pilot-q4_k_m.gguf"
DEFAULT_LLAMA_DIR = Path(r"F:\GitHub_Interesting_Repos\Document-Intelligence-Pipeline\tools\llamacpp")
DEFAULT_CONVERT = Path(r"C:\Users\Admin\AppData\Local\Temp\opencode\p24_llamacpp\convert_hf_to_gguf.py")


def build_convert_command(convert_script: str, model_dir: str, outfile: str, outtype: str = "bf16") -> list[str]:
    return [sys.executable, convert_script, model_dir, "--outfile", outfile, "--outtype", outtype]


def build_quantize_command(quantize_exe: str, infile: str, outfile: str, qtype: str = "Q4_K_M") -> list[str]:
    return [quantize_exe, infile, outfile, qtype]


def merge_adapter(model_id: str, adapter_dir: str, out_dir: str) -> None:
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    print(f"loading base (bf16, CPU): {model_id}", flush=True)
    base = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch.bfloat16)
    print(f"loading adapter: {adapter_dir}", flush=True)
    merged = PeftModel.from_pretrained(base, adapter_dir).merge_and_unload()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    merged.save_pretrained(out, safe_serialization=True)
    AutoTokenizer.from_pretrained(model_id).save_pretrained(out)
    print(f"merged -> {out}", flush=True)


def _run(command: list[str]) -> None:
    print("RUN:", " ".join(command), flush=True)
    completed = subprocess.run(command, check=False)
    if completed.returncode != 0:
        raise SystemExit(f"command failed ({completed.returncode}): {command[0]} ...")
    print("OK:", command[0], flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--adapter", default=str(DEFAULT_ADAPTER))
    parser.add_argument("--merged-out", default=str(DEFAULT_MERGED))
    parser.add_argument("--gguf-out", default=str(DEFAULT_GGUF))
    parser.add_argument("--quantized-out", default=str(DEFAULT_QUANTIZED))
    parser.add_argument("--convert-script", default=str(DEFAULT_CONVERT))
    parser.add_argument("--quantize-exe", default=str(DEFAULT_LLAMA_DIR / "llama-quantize.exe"))
    parser.add_argument("--skip-merge", action="store_true", help="merged dir already exists")
    parser.add_argument("--skip-convert", action="store_true", help="GGUF already exists")
    args = parser.parse_args()

    if not args.skip_merge:
        merge_adapter(args.model, args.adapter, args.merged_out)
    if not args.skip_convert:
        _run(build_convert_command(args.convert_script, args.merged_out, args.gguf_out, "bf16"))
    if not Path(args.gguf_out).is_file():
        print(f"ERROR: GGUF missing after convert: {args.gguf_out}")
        return 1
    _run(build_quantize_command(args.quantize_exe, args.gguf_out, args.quantized_out, "Q4_K_M"))
    if not Path(args.quantized_out).is_file():
        print(f"ERROR: quantized GGUF missing: {args.quantized_out}")
        return 1
    size_mb = Path(args.quantized_out).stat().st_size / 1e6
    print(f"DONE quantized={args.quantized_out} ({size_mb:.0f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
