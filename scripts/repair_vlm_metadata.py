"""Roll back VLM-rectified tables that broke the 100% number lock.

Restore `raw_content_backup` and mark the node rejected so the audit cannot
mistake a corrupted rectification for authoritative content.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from audit_processed_data import check_number_lock  # noqa: E402

PROCESSED = ROOT / "data" / "processed"


def main() -> None:
    total = 0
    for path in sorted(PROCESSED.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        changed = 0
        for node in data.get("nodes", []):
            if node.get("level") != "TABLE":
                continue
            meta = node.get("metadata") or {}
            backup = meta.get("raw_content_backup")
            content = node.get("content", "")
            conflict = bool(
                meta.get("vlm_rectified")
                and (meta.get("vlm_rejected") or meta.get("vlm_error"))
            )
            number_lock_ok = check_number_lock(
                backup, content
            )[0] if meta.get("vlm_rectified") and backup else True
            if not conflict and number_lock_ok:
                continue
            if not backup:
                continue
            node["content"] = backup
            meta["vlm_rectified"] = False
            meta["vlm_rejected"] = True
            meta["quality_note"] = "rolled_back_vlm_number_lock"
            meta.pop("vlm_error", None)
            node["metadata"] = meta
            changed += 1
        if changed:
            path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        total += changed
        print(f"{path.name}: {changed} table(s) rolled back")
    print(f"TOTAL rolled back: {total}")


if __name__ == "__main__":
    main()
