"""Baseline-vs-tuned pilot evaluation (P23).

Exact-match on val/held_out (closed-book) plus token-containment on the frozen
acceptance set. Heavy ML imports stay inside the generation helper so the
metric stays importable (and testable) without a training stack.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_PAIRS = ROOT / "drafts/p22/exports/owner_qa_pairs_grand_approved.json"
DEFAULT_ACCEPTANCE = ROOT / "scripts/acceptance_questions.json"
DEFAULT_MODEL = "Qwen/Qwen3.5-2B"
DEFAULT_REPORT = ROOT / "data_experiments/qwen3.5-2b/data/finetune/pilot_v1/eval_report.json"


def normalize_answer(text: str) -> str:
    normalized = unicodedata.normalize("NFC", text).casefold()
    cleaned = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in normalized)
    return " ".join(cleaned.split())


def exact_match(prediction: str, gold: str) -> bool:
    return normalize_answer(prediction) == normalize_answer(gold)


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold(), flags=re.UNICODE))


def _load_model(model_id: str, adapter_dir: str | None):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    quantization = BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True, bnb_4bit_quant_type="nf4",
    )
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForCausalLM.from_pretrained(
        model_id, quantization_config=quantization, device_map="auto",
    )
    if adapter_dir:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, adapter_dir)
    model.eval()
    return tokenizer, model


def _generate(tokenizer: Any, model: Any, system: str, prompts: list[str]) -> list[str]:
    import torch

    answers: list[str] = []
    for prompt in prompts:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(text, return_tensors="pt").to(model.device)
        with torch.no_grad():
            output = model.generate(**inputs, max_new_tokens=64, do_sample=False)
        generated = output[0][inputs["input_ids"].shape[1]:]
        answers.append(tokenizer.decode(generated, skip_special_tokens=True).strip())
    return answers


def evaluate(model_id: str, adapter_dir: str | None, sets: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    from prepare_sft import SYSTEM_PROMPT

    tokenizer, model = _load_model(model_id, adapter_dir)
    report: dict[str, Any] = {}
    for name, rows in sets.items():
        predictions = _generate(tokenizer, model, SYSTEM_PROMPT, [r["question"] for r in rows])
        exact = sum(1 for pred, row in zip(predictions, rows) if exact_match(pred, row["answer"]))
        contains = sum(1 for pred, row in zip(predictions, rows)
                       if _tokens(row["answer"]) <= _tokens(pred))
        report[name] = {
            "n": len(rows), "exact": exact, "exact_rate": exact / len(rows) if rows else 0.0,
            "contains": contains,
            "samples": [{"id": r["id"], "gold": r["answer"], "pred": p}
                        for r, p in list(zip(rows, predictions))[:5]],
        }
    del model
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", default=str(DEFAULT_PAIRS))
    parser.add_argument("--acceptance", default=str(DEFAULT_ACCEPTANCE))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--adapter", default=None, help="tuned_eval adapter dir; omit for baseline")
    parser.add_argument("--mode", choices=["baseline", "tuned"], required=True)
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    args = parser.parse_args()

    pairs = json.loads(Path(args.pairs).read_text(encoding="utf-8")).get("pairs", [])
    acc_payload = json.loads(Path(args.acceptance).read_text(encoding="utf-8"))
    acceptance_items = acc_payload.get("questions", acc_payload)
    sets = {
        "val": [p for p in pairs if p.get("split") == "val"],
        "held_out": [p for p in pairs if p.get("split") == "held_out"],
        "acceptance_closedbook": [
            {"id": str(item.get("id")), "question": str(item.get("query") or ""),
             "answer": " ".join(str(t) for t in (item.get("expected_answer_tokens") or []))}
            for item in acceptance_items
        ],
    }
    adapter = args.adapter if args.mode == "tuned" else None
    report = evaluate(args.model, adapter, sets)
    out = Path(args.report)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"mode": args.mode, "model": args.model, "adapter": adapter, "sets": report}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, stats in report.items():
        print(f"{args.mode} {name}: exact={stats['exact']}/{stats['n']} ({stats['exact_rate']:.3f})")
    print(f"WROTE: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
