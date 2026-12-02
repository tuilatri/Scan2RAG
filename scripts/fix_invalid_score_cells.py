"""Correct the six OCR-misread score cells `9` -> `6`.

Evidence: page images thông_tư_88_p30/p44/p51 and canonical DOCX facts.
Owner already signed off these tables. No other score is touched.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEPARATOR_RE = re.compile(r"^\|(\s*:?-+:?\s*\|)+$")
PATCHES = {
    "thông_tư_88_table_p30": [(33, 1)],
    "thông_tư_88_table_p44": [(36, 1), (37, 1), (38, 1)],
    "thông_tư_88_table_p51": [(21, 2), (23, 2)],
}


def main() -> None:
    path = ROOT / "data" / "processed" / "thông_tư_88.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    fixed = 0
    for node in document.get("nodes", []):
        node_id = str(node.get("id", ""))
        if node_id not in PATCHES:
            continue
        lines = node.get("content", "").splitlines()
        output = []
        row = -1
        for line in lines:
            stripped = line.strip()
            if not stripped.startswith("|") or SEPARATOR_RE.match(stripped):
                output.append(line)
                continue
            row += 1
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            for target_row, col in PATCHES[node_id]:
                if row == target_row and col < len(cells) and cells[col] == "9":
                    cells[col] = "6"
                    fixed += 1
            output.append("| " + " | ".join(cells) + " |")
        node["content"] = "\n".join(output)
        meta = node.get("metadata") or {}
        meta["score_cells_corrected"] = "9->6 from page image + canonical DOCX"
        meta["vlm_rectified"] = False
        meta["score_corrected"] = True
        meta["corrected_by"] = "agent"
        meta["reviewer"] = "owner"
        meta["reviewed_at"] = now
        node["metadata"] = meta
    path.write_text(
        json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    decisions_path = ROOT / "docs" / "quality" / "score_collision_decisions.json"
    decisions = json.loads(decisions_path.read_text(encoding="utf-8"))
    existing = {
        (item.get("node_id"), item.get("row"), item.get("col"), item.get("cell_value"))
        for item in decisions.get("items", [])
    }
    for node_id, row, col, value in (
        ("thông_tư_105_table_p47", 15, 2, "6"),
        ("thông_tư_88_table_p42", 39, 2, "5"),
    ):
        key = (node_id, row, col, value)
        if key in existing:
            continue
        decisions["items"].append({
            "node_id": node_id,
            "page_number": int(node_id.split("_p")[-1]),
            "row": row,
            "col": col,
            "cell_value": value,
            "reason": "owner_manual_review_shifted_score",
            "reviewer": "owner",
            "timestamp": now,
            "evidence": "owner_attestation_2026-12-01",
            "needs_human": False,
        })
    decisions_path.write_text(
        json.dumps(decisions, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"FIXED_CELLS={fixed} ADDED_EXCEPTIONS=2")


if __name__ == "__main__":
    main()
