"""Attach authority tiers to processed nodes from canonical DOCX facts.

Tier A = canonical DOCX / consolidated VBHN (may answer).
Tier B = official digital text, pending sign-off (may answer with caveat).
Tier C = OCR candidate (never a sole answer source).
Tier D = table without canonical fact or superseded (must refuse/caveat).
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CANONICAL = ROOT / "data" / "canonical" / "medical_scores_docx.json"
PROCESSED = ROOT / "data" / "processed"


def main() -> None:
    facts = json.loads(CANONICAL.read_text(encoding="utf-8")).get("facts", [])
    canonical_pages = {
        (str(fact.get("document_id", "")), int(fact.get("page") or 0))
        for fact in facts
        if fact.get("authoritative") and fact.get("source_kind") == "docx"
    }
    totals = {"A": 0, "B": 0, "C": 0, "D": 0}
    for path in sorted(PROCESSED.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        doc_id = path.stem
        for node in data.get("nodes", []):
            meta = node.get("metadata") or {}
            level = node.get("level")
            page = int(node.get("page_number") or meta.get("page") or 0)
            if level == "TABLE":
                if (doc_id, page) in canonical_pages:
                    tier, status = "A", "verified_canonical_docx"
                else:
                    tier, status = "D", "unverified_missing_canonical"
            elif meta.get("is_superseded") or node.get("is_superseded"):
                tier, status = "D", "superseded"
            elif doc_id == "thông_tư_88" or meta.get("is_consolidated"):
                tier, status = "A", "verified_consolidated"
            else:
                tier, status = "B", "pending_signoff"
            meta["source_tier"] = tier
            meta["verification_status"] = status
            node["metadata"] = meta
            totals[tier] += 1
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(totals, ensure_ascii=True))


if __name__ == "__main__":
    main()
