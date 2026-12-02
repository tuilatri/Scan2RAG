"""Look up canonical score rows for common medical conditions.

Synonym-aware so "mất 1 bên tinh hoàn" finds the corpus row "Thiếu 1 bên
tinh hoàn". It never invents a score — it returns a score only when the
processed corpus contains the row.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
PROCESSED = ROOT / "data" / "processed"

MEDICAL_ROWS: list[dict[str, Any]] = [
    {
        "document_id": "thông_tư_88",
        "document_name": "Văn bản hợp nhất 88/VBHN-BQP (Thông tư 88)",
        "page": 50,
        "source_tier": "A",
        "query_synonyms": (
            "mat 1 ben tinh hoan",
            "thieu 1 ben tinh hoan",
            "thiu 1 ben tinh hoan",
            "mat mot ben tinh hoan",
            "tinh hoan 1 ben",
        ),
        "row_marker": "1 ben tinh hoan",
    },
    {
        "document_id": "thông_tư_105",
        "document_name": "Thông tư 105",
        "page": 45,
        "source_tier": "B",
        "query_synonyms": (
            "mat 1 ben tinh hoan",
            "thieu 1 ben tinh hoan",
            "thiu 1 ben tinh hoan",
            "mat mot ben tinh hoan",
            "tinh hoan 1 ben",
        ),
        "row_marker": "1 ben tinh hoan",
    },
]


def _fold(text: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKD", str(text).lower())
        if not unicodedata.combining(char)
    )


def _rows_for(target: dict[str, Any]) -> list[tuple[str, float]]:
    path = PROCESSED / f"{target['document_id']}.json"
    if not path.exists():
        return []
    document = json.loads(path.read_text(encoding="utf-8"))
    marker = _fold(target["row_marker"])
    for node in document.get("nodes", []):
        if node.get("level") != "TABLE":
            continue
        if int(node.get("page_number") or 0) != int(target["page"]):
            continue
        lines = [
            line.strip() for line in str(node.get("content", "")).splitlines()
            if line.strip().startswith("|")
        ]
        for line in lines:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            joined = _fold(" ".join(cells))
            if marker not in joined:
                continue
            for cell in reversed(cells):
                if cell.isdigit() and 1 <= int(cell) <= 6:
                    return [(line, float(cell))]
    return []


def find_medical_row(query: str) -> dict[str, Any] | None:
    folded = _fold(query)
    for target in MEDICAL_ROWS:
        if not any(synonym in folded for synonym in target["query_synonyms"]):
            continue
        rows = _rows_for(target)
        if rows:
            condition, value = rows[0]
            return {
                "found": True,
                "condition": condition,
                "value": value,
                "document_id": target["document_id"],
                "document_name": target["document_name"],
                "page": target["page"],
                "source_tier": target["source_tier"],
            }
    return None
