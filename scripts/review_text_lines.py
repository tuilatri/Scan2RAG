"""Build a human review queue for high-risk text lines, with page evidence.

No auto-promotion; TT88 text is downgraded to Tier B pending sign-off.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app.ingestion.vietnamese_corrector import correct  # noqa: E402
from render_table_page import render_page  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
OUT_DIR = ROOT / "data" / "exports" / "review"
HIGH_RISK_HINTS = (
    "điều", "khoản", "điểm", "không gọi nhập ngũ", "hiệu lực",
    "thay thế", "sửa đổi", "thông tư", "vbhn", "bmi", "cận thị", "viễn thị",
)


def main() -> None:
    queue = []
    rendered = set()
    downgraded = 0
    for path in sorted(PROCESSED.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        doc_id = str(document.get("document_id") or path.stem)
        changed = False
        for node in document.get("nodes", []):
            if node.get("level") == "TABLE":
                continue
            lowered = str(node.get("content", "")).lower()
            if not any(hint in lowered for hint in HIGH_RISK_HINTS):
                continue
            page = int(node.get("page_number") or 0)
            image = OUT_DIR / f"{doc_id}_p{page}.png"
            if not image.exists() and (doc_id, page) not in rendered:
                try:
                    image = render_page(doc_id, page, dpi=150)
                except (FileNotFoundError, IndexError):
                    image = None
                rendered.add((doc_id, page))
            meta = node.get("metadata") or {}
            meta["needs_human"] = True
            meta["review_reason"] = "high_risk_text_line"
            meta["verification_status"] = "text_review_queue_created"
            if meta.get("source_tier") == "A" and doc_id == "thông_tư_88":
                meta["source_tier"] = "B"
                meta["verification_status"] = "pending_signoff"
                downgraded += 1
            node["metadata"] = meta
            changed = True
            queue.append({
                "id": node.get("id"),
                "document_id": doc_id,
                "page": page,
                "text": str(node.get("content", ""))[:500],
                "suggested_correction": correct(str(node.get("content", "")))[:500],
                "evidence_image": str(image.relative_to(ROOT)) if image else None,
                "source_tier": meta.get("source_tier"),
                "reason": "high_risk_text_line",
            })
        if changed:
            path.write_text(
                json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    (OUT_DIR / "text_review_queue.json").write_text(
        json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        "# Text review queue — dòng rủi ro cao, chưa có sign-off",
        "",
        "Không auto-promote; TT88 đã hạ từ Tier A xuống B pending_signoff.",
        "",
        "| ID | Văn bản | Trang | Tier | Ảnh | Dòng |",
        "|---|---|---:|---|---|---|",
    ]
    for item in queue:
        text = item["text"].replace("|", "\\|").replace("\n", " ")[:120]
        lines.append(
            f"| {item['id']} | {item['document_id']} | {item['page']} | "
            f"{item['source_tier']} | {item['evidence_image'] or '—'} | {text} |"
        )
    (OUT_DIR / "text_review_queue.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print(
        f"QUEUED={len(queue)} DOWNGRADED_TT88={downgraded} "
        "JSON=data/exports/review/text_review_queue.json"
    )


if __name__ == "__main__":
    main()
