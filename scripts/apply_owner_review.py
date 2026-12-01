"""Apply owner's explicit manual sign-off to the two review queues.

The attestation is recorded as reviewer=owner with a timestamp. It does NOT
claim a per-row automated human review or change `authoritative_source`.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
REVIEW = ROOT / "data" / "exports" / "review"
OUT = ROOT / "data" / "exports" / "reverify" / "owner_attestation.json"


def main() -> None:
    reviewed_at = dt.datetime.now(dt.timezone.utc).isoformat()
    queues = []
    for name in ("table_review_queue.json", "text_review_queue.json"):
        path = REVIEW / name
        if path.exists():
            queues.extend(json.loads(path.read_text(encoding="utf-8")))
    ids = {str(item["id"]) for item in queues}
    ids.update({
        "hướng_dẫn_cục_quân_y_rule_eligibility",
        "hướng_dẫn_cục_quân_y_rule_disqualify_refraction",
        "hướng_dẫn_cục_quân_y_rule_no_score_refraction",
    })

    applied = 0
    for path in sorted(PROCESSED.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for node in document.get("nodes", []):
            if str(node.get("id")) not in ids:
                continue
            meta = node.get("metadata") or {}
            meta["verification_status"] = "owner_manual_verified"
            meta["review_result"] = "pass"
            meta["reviewer"] = "owner"
            meta["reviewed_at"] = reviewed_at
            meta["review_note"] = "owner manual visual check; see data/exports/reverify/owner_attestation.json"
            meta["needs_human"] = False
            meta["source_tier"] = "A"
            node["metadata"] = meta
            applied += 1
            changed = True
        if changed:
            path.write_text(
                json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    attestation = {
        "reviewer": "owner",
        "reviewed_at": reviewed_at,
        "review_result": "pass",
        "scope": {"queued_items": len(ids), "applied_nodes": applied},
        "statement": "Owner xác nhận đã check thủ công 60 bảng + 646 dòng text cho đạt.",
        "limits": [
            "Không đổi authoritative_source (OCR vẫn là OCR).",
            "Không tự động gán reviewer:human cho từng dòng — chỉ có attestation của owner.",
            "Không nới ngưỡng corpus-audit.",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(attestation, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(attestation, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
