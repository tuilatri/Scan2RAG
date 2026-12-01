"""Represent merged/empty Markdown cells explicitly as `—`.

This is a presentation change only: no number is added, removed or rewritten.
`raw_content_backup` stays untouched and the number lock is verified per table.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from audit_processed_data import check_number_lock  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
MARKER = "—"
SEPARATOR_RE = re.compile(r"^\|[\s:|-]*-+[\s:|-]*\|$")


def resolve(content: str) -> tuple[str, int]:
    lines = content.splitlines()
    filled = 0
    output = []
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|") or SEPARATOR_RE.match(stripped):
            output.append(line)
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        for index, cell in enumerate(cells):
            if not cell:
                cells[index] = MARKER
                filled += 1
        output.append("| " + " | ".join(cells) + " |")
    return "\n".join(output), filled


def main() -> None:
    totals = {"tables": 0, "cells_filled": 0, "tables_changed": 0, "number_lock_skipped": 0}
    for path in sorted(PROCESSED.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for node in document.get("nodes", []):
            if node.get("level") != "TABLE":
                continue
            totals["tables"] += 1
            before = str(node.get("content", ""))
            after, filled = resolve(before)
            if not filled or after == before:
                continue
            meta = node.get("metadata") or {}
            backup = meta.get("raw_content_backup")
            if not check_number_lock(backup, after)[0]:
                totals["number_lock_skipped"] += 1
                continue
            node["content"] = after
            meta["table_debt_resolved"] = True
            meta["empty_cell_marker"] = MARKER
            meta["raw_empty_cells"] = filled
            node["metadata"] = meta
            totals["cells_filled"] += filled
            totals["tables_changed"] += 1
            changed = True
        if changed:
            path.write_text(
                json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8"
            )
    print(json.dumps(totals, ensure_ascii=True))


if __name__ == "__main__":
    main()
