"""Apply curated OCR corrections to processed JSON before VLM/audio review.

Numbers are masked by the corrector, so score tables are never rewritten.
Run after `ingest_documents.py --all` and before `fix_medical_table_columns.py`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.ingestion.vietnamese_corrector import correct  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
TEXT_FIELDS = {"content", "title", "breadcrumb"}


def _walk(node: object) -> int:
    changed = 0
    if isinstance(node, dict):
        for key, value in node.items():
            if key in TEXT_FIELDS and isinstance(value, str):
                fixed = correct(value)
                if fixed != value:
                    node[key] = fixed
                    changed += 1
            else:
                changed += _walk(value)
    elif isinstance(node, list):
        for item in node:
            changed += _walk(item)
    return changed


def main() -> None:
    for path in sorted(PROCESSED.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        changed = _walk(data)
        if changed:
            path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        print(f"{path.name}: {changed} fields corrected")


if __name__ == "__main__":
    main()
