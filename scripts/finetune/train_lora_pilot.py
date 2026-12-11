"""QLoRA pilot training on sealed SFT data (P23). Runs on a 4GB laptop GPU.

Manual training loop (no TRL dependency): prompt tokens are masked, loss only
on the assistant answer. Smoke mode trains N steps and reports peak VRAM.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_SFT = ROOT / "data_experiments/qwen3.5-2b/data/finetune/pilot_v1/sft_train.jsonl"
DEFAULT_OUT = ROOT / "data_experiments/qwen3.5-2b/data/finetune/pilot_v1/adapter"
DEFAULT_LOG = ROOT / "data_experiments/qwen3.5-2b/data/finetune/pilot_v1/train_log.json"
DEFAULT_MODEL = "Qwen/Qwen3.5-2B"


def _encode(tokenizer: Any, messages: list[dict[str, str]]) -> tuple[list[int], list[int]]:
    prompt_text = tokenizer.apply_chat_template(
        messages[:2], tokenize=False, add_generation_prompt=True
    )
    answer_text = messages[2]["content"]
    prompt_ids = tokenizer(prompt_text, add_special_tokens=False)["input_ids"]
    answer_ids = tokenizer(answer_text, add_special_tokens=False)["input_ids"]
    eos = tokenizer.eos_token_id
    input_ids = prompt_ids + answer_ids + [eos]
    labels = [-100] * len(prompt_ids) + answer_ids + [eos]
    return input_ids, labels


def _collate(batch: list[tuple[list[int], list[int]]], pad_id: int) -> dict[str, Any]:
    import torch

    max_len = max(len(ids) for ids, _ in batch)
    input_ids, labels, attention = [], [], []
    for ids, lab in batch:
        pad = max_len - len(ids)
        input_ids.append(ids + [pad_id] * pad)
        labels.append(lab + [-100] * pad)
        attention.append([1] * len(ids) + [0] * pad)
    return {
        "input_ids": torch.tensor(input_ids, dtype=torch.long),
        "labels": torch.tensor(labels, dtype=torch.long),
        "attention_mask": torch.tensor(attention, dtype=torch.long),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sft", default=str(DEFAULT_SFT))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--log", default=str(DEFAULT_LOG))
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=5e-5)
    parser.add_argument("--bs", type=int, default=2)
    parser.add_argument("--accum", type=int, default=8)
    parser.add_argument("--max-len", type=int, default=512)
    parser.add_argument("--smoke-steps", type=int, default=0, help="train only N steps then exit")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    assert torch.cuda.is_available(), "CUDA required for pilot training"
    torch.manual_seed(args.seed)
    random.seed(args.seed)

    rows = [json.loads(line) for line in Path(args.sft).read_text(encoding="utf-8").splitlines() if line.strip()]
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    encoded = []
    for row in rows:
        ids, labels = _encode(tokenizer, row["messages"])
        encoded.append((ids[: args.max_len], labels[: args.max_len]))
    print(f"rows={len(rows)} max_len={max(len(e[0]) for e in encoded)}")

    quantization = BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True, bnb_4bit_quant_type="nf4",
    )
    model = AutoModelForCausalLM.from_pretrained(
        args.model, quantization_config=quantization, device_map="auto"
    )
    model.gradient_checkpointing_enable()
    model.config.use_cache = False
    lora = LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
        task_type="CAUSAL_LM", target_modules="all-linear",
    )
    model = get_peft_model(model, lora)
    model.print_trainable_parameters()

    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=0.0
    )
    total_batches = math.ceil(len(encoded) / args.bs) * args.epochs
    total_steps = max(1, total_batches // args.accum)
    warmup = max(5, int(0.10 * total_steps))

    def _lr_lambda(step_num: int) -> float:
        if step_num < warmup:
            return step_num / max(1, warmup)
        progress = (step_num - warmup) / max(1, total_steps - warmup)
        return 0.5 * (1.0 + math.cos(math.pi * min(1.0, progress)))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, _lr_lambda)

    start = time.time()
    losses: list[float] = []
    skipped_nan = 0
    step = 0
    done = False
    for epoch in range(args.epochs):
        if done:
            break
        order = list(range(len(encoded)))
        random.Random(args.seed + epoch).shuffle(order)
        optimizer.zero_grad()
        for bi in range(0, len(order), args.bs):
            batch = _collate([encoded[i] for i in order[bi: bi + args.bs]], tokenizer.pad_token_id)
            batch = {k: v.to(model.device) for k, v in batch.items()}
            output = model(**batch)
            if not torch.isfinite(output.loss):
                skipped_nan += 1
                optimizer.zero_grad()
                print(f"WARNING non-finite loss skipped (count={skipped_nan})", flush=True)
                continue
            loss = output.loss / args.accum
            loss.backward()
            if (bi // args.bs + 1) % args.accum == 0 or bi + args.bs >= len(order):
                total_norm = torch.nn.utils.clip_grad_norm_(
                    [p for p in model.parameters() if p.requires_grad], 1.0
                )
                if not torch.isfinite(total_norm):
                    skipped_nan += 1
                    optimizer.zero_grad()
                    print(f"WARNING non-finite grad norm skipped (count={skipped_nan})", flush=True)
                    continue
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad()
                step += 1
                losses.append(float(output.loss.detach()))
                if step % 5 == 0 or step == 1:
                    peak = torch.cuda.max_memory_allocated() / 1e9
                    print(f"step {step}/{total_steps} loss={losses[-1]:.4f} "
                          f"peakGB={peak:.2f} elapsed={time.time() - start:.0f}s", flush=True)
                if args.smoke_steps and step >= args.smoke_steps:
                    done = True
                    break
    elapsed = time.time() - start
    peak_gb = torch.cuda.max_memory_allocated() / 1e9
    print(f"DONE steps={step} epochs={args.epochs} time={elapsed:.0f}s peakGB={peak_gb:.2f}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(out)
    tokenizer.save_pretrained(out)
    log_path = Path(args.log)
    log_path.write_text(json.dumps({
        "steps": step, "losses": losses, "skipped_nan": skipped_nan, "elapsed_sec": elapsed, "peak_gb": peak_gb,
        "epochs": args.epochs, "lr": args.lr, "bs": args.bs, "accum": args.accum,
        "rows": len(rows), "smoke": bool(args.smoke_steps),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE adapter -> {out} | log -> {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
