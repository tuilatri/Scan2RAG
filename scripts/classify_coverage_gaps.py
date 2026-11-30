"""Classify the 111 corpus tables: score, form/report, or list/other.

Used to explain the canonical coverage gap honestly instead of forcing facts
out of forms and disease lists.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.ingestion.table_structure import normalize

FORM_HINTS = (
    "mẫu", "mau ", "báo cáo", "bao cao", "phiếu", "phieu",
    "số:", "so:", "ký tên", "ky ten", "ubnd", "cộng hòa",
    "cong hoa", "độc lập", "doc lap",
)
SCORE_HINTS = ("diem", "điem", "iem", "dim", "đim", "die", "ieam")
SCORE_RE = re.compile(r"^[1-6]$")


def classify_table(content: str) -> tuple[str, str]:
    """Return (classification, reason) for one Markdown table."""
    lowered = str(content).lower()
    if any(hint in lowered for hint in FORM_HINTS):
        return "form_or_report", "form/report markers present"

    lines = [line for line in content.splitlines() if line.strip().startswith("|")]
    score_column: int | None = None
    for line in lines:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        for index, cell in enumerate(cells):
            if any(hint in normalize(cell) for hint in SCORE_HINTS):
                score_column = index
                break
        if score_column is not None:
            break

    if score_column is not None:
        for line in lines:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if score_column < len(cells) and SCORE_RE.match(cells[score_column]):
                return "score_table", "score header and score cells present"
    return "list_or_other", "no score header/column"


def main() -> int:
    tables: list[dict[str, object]] = []
    for path in sorted((ROOT / "data/processed").glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        for node in document.get("nodes", []):
            if not (node.get("is_table") or "table" in str(node.get("id", ""))):
                continue
            kind, reason = classify_table(str(node.get("content", "")))
            tables.append({
                "document_id": document.get("document_id", path.stem),
                "id": node.get("id"),
                "page": node.get("page_number"),
                "classification": kind,
                "reason": reason,
            })

    counts = Counter(str(item["classification"]) for item in tables)
    print(json.dumps({
        "tables_total": len(tables),
        "classification": dict(counts),
        "score_tables": [item["id"] for item in tables if item["classification"] == "score_table"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
