"""Refresh mirror artifacts from the current corpus truth (no metric loosening)."""

from __future__ import annotations

import datetime as dt
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from audit_processed_data import check_number_lock  # noqa: E402

OCR_PATH = ROOT / "data/benchmarks/ocr_comparison/qwen3_vl_4b_report.json"
GEMINI_PATH = ROOT / "data/benchmarks/ocr_comparison/gemini_auditor_report.json"


def main() -> None:
    tables = []
    for path in sorted((ROOT / "data/processed").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        tables.extend(n for n in data.get("nodes", []) if n.get("level") == "TABLE")
    models = Counter(
        str(n.get("metadata", {}).get("rectified_model", "unknown")) for n in tables
    )
    breaches = sum(
        1 for n in tables
        if not check_number_lock(
            n.get("metadata", {}).get("raw_content_backup"), n.get("content", "")
        )[0]
    )
    now = dt.datetime.now(dt.timezone.utc).isoformat()

    ocr = json.loads(OCR_PATH.read_text(encoding="utf-8"))
    ocr.setdefault("summary", {}).update({
        "total_rectified": sum(
            1 for n in tables if n.get("metadata", {}).get("vlm_rectified")
        ),
        "total_tables": len(tables),
        "safeguard_breaches_in_corpus": breaches,
    })
    ocr["models"] = dict(models)
    ocr["generated_at"] = now
    ocr["refresh_note"] = "Mirrored from current processed corpus after table-debt resolution."
    OCR_PATH.write_text(json.dumps(ocr, ensure_ascii=False, indent=2), encoding="utf-8")

    gemini = json.loads(GEMINI_PATH.read_text(encoding="utf-8"))
    gemini["verified_count"] = sum(
        count for name, count in models.items() if "gemini" in name.lower()
    )
    gemini["generated_at"] = now
    gemini["refresh_note"] = "Mirrored from current processed corpus."
    GEMINI_PATH.write_text(
        json.dumps(gemini, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "tables": len(tables), "models": dict(models), "breaches": breaches,
    }, ensure_ascii=True))


if __name__ == "__main__":
    main()
