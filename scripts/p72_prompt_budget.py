"""P72 - measure the prompt budget of the frozen 78 questions.

The script replays the production retrieval of every question (same helpers as
the shadow gate) and reports how many characters the prompt carries **before**
and **after** the context packing, so the effect of the packing is a measured
number instead of an opinion.

Usage:
    python scripts/p72_prompt_budget.py [--out <report.json>] [--snapshot <dir>]
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))

import p71_shadow_retrieval_gate as gate  # noqa: E402
from app.retrieval.reranker import LegalReranker  # noqa: E402

DEFAULT_OUT = ROOT / "data" / "exports" / "analysis" / "p72_prompt_budget.json"


def _percentile(values: list[int], percentile: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round((percentile / 100) * (len(ordered) - 1))))
    return ordered[index]


def build_report(captured: dict[str, Any]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for qid, item in sorted(captured.items()):
        raw = int(item.get("context_chars_raw") or 0)
        prompt = int(item.get("context_chars_prompt") or 0)
        table_chunks = sum(
            1
            for chunk in item.get("context", [])
            if re.search(r"_w\d+$", str(chunk.get("id") or ""))
        )
        rows.append(
            {
                "question_id": qid,
                "context_chars_raw": raw,
                "context_chars_prompt": prompt,
                "saved_chars": raw - prompt,
                "table_windows": table_chunks,
                "chunks": len(item.get("context", [])),
            }
        )
    raw_values = [row["context_chars_raw"] for row in rows]
    prompt_values = [row["context_chars_prompt"] for row in rows]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "questions": len(rows),
        "raw": {
            "max": max(raw_values, default=0),
            "median": int(statistics.median(raw_values)) if raw_values else 0,
            "p95": _percentile(raw_values, 95),
            "total": sum(raw_values),
        },
        "prompt": {
            "max": max(prompt_values, default=0),
            "median": int(statistics.median(prompt_values)) if prompt_values else 0,
            "p95": _percentile(prompt_values, 95),
            "total": sum(prompt_values),
        },
        "worst_raw": sorted(rows, key=lambda row: -row["context_chars_raw"])[:5],
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--snapshot", help="directory that holds the baseline index")
    args = parser.parse_args(argv)

    bm25_path = ROOT / "data" / "bm25_index.json"
    qdrant_path = ROOT / "data" / "qdrant_db"
    if args.snapshot:
        snapshot = Path(args.snapshot)
        bm25_path = snapshot / "bm25_index.json"
        qdrant_path = snapshot / "qdrant_db"
        if not qdrant_path.is_dir():
            qdrant_path = snapshot / "qdrant" / "qdrant_db"

    searcher = gate.build_searcher(bm25_path, qdrant_path)
    reranker = LegalReranker(model_name="BAAI/bge-reranker-base", device="cpu")
    captured = gate.capture_questions(searcher, reranker)
    report = build_report(captured)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "questions": report["questions"],
                "raw": report["raw"],
                "prompt": report["prompt"],
                "worst_raw": [
                    {"question_id": row["question_id"], "raw": row["context_chars_raw"]}
                    for row in report["worst_raw"]
                ],
                "out": str(args.out),
            },
            ensure_ascii=True,
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
