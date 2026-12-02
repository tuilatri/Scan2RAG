"""Build a human review queue for tables with no canonical fact rows.

Never promotes OCR text to authoritative and never writes reviewer:human.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app.ingestion.table_structure import extract_score_rows  # noqa: E402
from render_table_page import render_page  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
DOCX_FACTS = ROOT / "data" / "canonical" / "medical_scores_docx.json"
OCR_FACTS = ROOT / "data" / "canonical" / "medical_scores.json"
OUT_DIR = ROOT / "data" / "exports" / "review"


def _pairs(path: Path) -> set[tuple[str, int]]:
    facts = json.loads(path.read_text(encoding="utf-8")).get("facts", [])
    return {(str(f.get("document_id", "")), int(f.get("page") or 0)) for f in facts}


def main() -> None:
    docx_pairs = _pairs(DOCX_FACTS)
    ocr_pairs = _pairs(OCR_FACTS)
    queue: list[dict] = []

    for path in sorted(PROCESSED.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        doc_id = str(document.get("document_id") or path.stem)
        changed = False
        for node in document.get("nodes", []):
            is_table = node.get("is_table") or "table" in str(node.get("id", ""))
            if not is_table:
                continue
            page = int(node.get("page_number") or 0)
            if (doc_id, page) in docx_pairs or (doc_id, page) in ocr_pairs:
                continue
            image = OUT_DIR / f"{doc_id}_p{page}.png"
            if not image.exists():
                try:
                    image = render_page(doc_id, page, dpi=150)
                except (FileNotFoundError, IndexError):
                    image = None
            candidates = extract_score_rows(str(node.get("content", "")))
            meta = node.get("metadata") or {}
            meta["verification_status"] = "review_queue_created"
            meta["needs_human"] = True
            meta["review_reason"] = "missing_canonical_docx_fact"
            node["metadata"] = meta
            changed = True
            queue.append({
                "id": node.get("id"),
                "document_id": doc_id,
                "page": page,
                "evidence_image": str(image.relative_to(ROOT)) if image else None,
                "candidate_score_rows": [
                    {"condition": cond, "score": score} for cond, score in candidates
                ],
                "reason": "missing_canonical_docx_fact",
                "source_tier": "D",
            })
        if changed:
            path.write_text(
                json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "table_review_queue.json").write_text(
        json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        "# Table review queue — bảng thiếu canonical DOCX fact",
        "",
        "Không tự động nâng OCR lên authoritative; reviewer phải đối chiếu ảnh trang gốc.",
        "",
        "| ID | Văn bản | Trang | Ảnh | Candidate rows | Lý do |",
        "|---|---|---:|---|---:|---|",
    ]
    for item in queue:
        image = item["evidence_image"] or "—"
        lines.append(
            f"| {item['id']} | {item['document_id']} | {item['page']} | "
            f"{image} | {len(item['candidate_score_rows'])} | {item['reason']} |"
        )
    (OUT_DIR / "table_review_queue.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print(f"QUEUED={len(queue)} JSON=data/exports/review/table_review_queue.json")


if __name__ == "__main__":
    main()
