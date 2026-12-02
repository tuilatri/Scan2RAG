"""Report honest canonical coverage across the 111 corpus tables."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
DOCX_FACTS = ROOT / "data" / "canonical" / "medical_scores_docx.json"
OCR_FACTS = ROOT / "data" / "canonical" / "medical_scores.json"
OUT = ROOT / "data" / "exports" / "review" / "canonical" / "coverage_report.json"


def load_facts(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return list(payload.get("facts", []))


def main() -> int:
    tables: list[dict] = []
    for path in sorted(PROCESSED.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        for node in document.get("nodes", []):
            if node.get("is_table") or "table" in str(node.get("id", "")):
                tables.append({
                    "document_id": document.get("document_id", path.stem),
                    "id": node.get("id"),
                    "page": node.get("page_number"),
                })

    docx_facts = load_facts(DOCX_FACTS)
    ocr_facts = load_facts(OCR_FACTS)
    docx_pairs = {(f["document_id"], f["page"]) for f in docx_facts}
    ocr_pairs = {(f["document_id"], f["page"]) for f in ocr_facts}

    covered_docx = sum(1 for t in tables if (t["document_id"], t["page"]) in docx_pairs)
    covered_ocr = sum(1 for t in tables if (t["document_id"], t["page"]) in ocr_pairs)

    report = {
        "tables_total": len(tables),
        "tables_with_docx_fact_rows": covered_docx,
        "tables_with_ocr_fact_rows": covered_ocr,
        "tables_without_any_facts": sum(
            1 for t in tables
            if (t["document_id"], t["page"]) not in docx_pairs
            and (t["document_id"], t["page"]) not in ocr_pairs
        ),
        "docx_facts": len(docx_facts),
        "ocr_facts": len(ocr_facts),
        "by_document": dict(Counter(t["document_id"] for t in tables)),
        "uncovered_examples": [
            t for t in tables
            if (t["document_id"], t["page"]) not in docx_pairs
            and (t["document_id"], t["page"]) not in ocr_pairs
        ][:20],
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "uncovered_examples"}, ensure_ascii=False, indent=2))
    print(f"Report: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
