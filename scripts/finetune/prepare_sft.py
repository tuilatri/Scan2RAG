"""Prepare sealed SFT JSONL from owner-approved QA pairs (P23 pilot).

Only split == "train" rows are written; val/held_out pairs never enter the
-training file. Shuffle is seeded for reproducibility.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_PAIRS = ROOT / "drafts/p22/exports/owner_qa_pairs_grand_approved.json"
DEFAULT_OUT = ROOT / "data_experiments/qwen3.5-2b/data/finetune/pilot_v1/sft_train.jsonl"
SYSTEM_PROMPT = (
    "Bạn là trợ lý trả lời câu hỏi về tiêu chuẩn sức khỏe theo Thông tư của Bộ Quốc phòng. "
    "Trả lời ngắn gọn, chính xác theo văn bản."
)


def build_sft(pairs: list[dict[str, Any]], seed: int = 42) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for pair in pairs:
        if pair.get("split") != "train":
            continue
        rows.append({
            "id": pair["id"],
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": pair["question"]},
                {"role": "assistant", "content": pair["answer"]},
            ],
        })
    random.Random(seed).shuffle(rows)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", default=str(DEFAULT_PAIRS))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    pairs = json.loads(Path(args.pairs).read_text(encoding="utf-8")).get("pairs", [])
    rows = build_sft(pairs, args.seed)
    train_ids = {row["id"] for row in rows}
    sealed = [p for p in pairs if p.get("split") in ("val", "held_out")]
    assert not train_ids & {p["id"] for p in sealed}, "seal broken: eval pair in train file"
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    counts = {"train": len(rows), "val": sum(1 for p in pairs if p.get("split") == "val"),
              "held_out": sum(1 for p in pairs if p.get("split") == "held_out")}
    print(f"WROTE: {out} | counts={counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
