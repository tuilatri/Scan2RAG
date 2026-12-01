"""Full text-fidelity audit from primary ground truth (not just tables)."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.ingestion.vietnamese_corrector import correct  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
CANONICAL = ROOT / "data" / "canonical"
IMAGES = ROOT / "data" / "exports" / "review"
OUT = ROOT / "data" / "exports" / "reverify"

CORRUPTION_MARKERS = (
    "ềE", "khỏng", "bềE", "thềE", "viềE", "chềEsềE", "vềE", "đềE",
)
PROTECTED_PHRASES = (
    "không gọi nhập ngũ",
    "viễn thị các mức độ",
    "không cho điểm để phân loại sức khỏe",
)
HIGH_RISK_HINTS = (
    "điều", "khoản", "điểm", "không gọi nhập ngũ", "hiệu lực",
    "thay thế", "sửa đổi", "thông tư", "vbhn", "bmi", "cận thị", "viễn thị",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def meta_verified(node: dict) -> bool:
    meta = node.get("metadata") or {}
    return (
        meta.get("verification_status") == "owner_manual_verified"
        and meta.get("review_result") == "pass"
        and meta.get("reviewer") == "owner"
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    docx_facts = json.loads((CANONICAL / "medical_scores_docx.json").read_text(encoding="utf-8"))
    rules = json.loads((CANONICAL / "medical_scores.json").read_text(encoding="utf-8"))
    images = sorted(IMAGES.glob("*.png"))

    manifest = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "canonical_docx_facts": len(docx_facts.get("facts", [])),
        "canonical_docx_sha256": _sha256(CANONICAL / "medical_scores_docx.json"),
        "canonical_rules": len(rules.get("rules", [])),
        "canonical_rules_sha256": _sha256(CANONICAL / "medical_scores.json"),
        "page_images": len(images),
        "processed_files": len(list(PROCESSED.glob("*.json"))),
        "note": "Ground truth = canonical DOCX + rule text + page images; OCR text is candidate only.",
    }
    (OUT / "ground_truth_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    corrupted: list[dict] = []
    protected_hits: Counter[str] = Counter()
    high_risk: list[dict] = []
    totals = Counter()
    for path in sorted(PROCESSED.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        doc_id = str(document.get("document_id") or path.stem)
        for node in document.get("nodes", []):
            totals["nodes"] += 1
            level = node.get("level")
            if level == "TABLE":
                totals["tables"] += 1
                continue
            totals["text_nodes"] += 1
            content = str(node.get("content", ""))
            lowered = content.lower()
            markers = [m for m in CORRUPTION_MARKERS if m.lower() in lowered]
            if markers:
                totals["corrupted_nodes"] += 1
                corrupted.append({
                    "id": node.get("id"), "document_id": doc_id,
                    "page": node.get("page_number"),
                    "markers": markers,
                    "suggested": correct(content)[:300],
                })
            for phrase in PROTECTED_PHRASES:
                if phrase in lowered:
                    protected_hits[phrase] += 1
            if any(hint in lowered for hint in HIGH_RISK_HINTS):
                totals["high_risk_lines"] += 1
                if meta_verified(node):
                    totals["owner_verified_lines"] += 1
                high_risk.append({
                    "id": node.get("id"), "document_id": doc_id,
                    "page": node.get("page_number"), "text": content[:240],
                    "has_corruption": bool(markers),
                })
            if level not in ("DOCUMENT", "CHAPTER") and not node.get("parent_id"):
                totals["hierarchy_orphans"] += 1
            meta = node.get("metadata") or {}
            if meta.get("is_superseded"):
                totals["superseded"] += 1
            if meta.get("is_consolidated"):
                totals["consolidated"] += 1

    report = {
        "generated_at": manifest["generated_at"],
        "snapshot": "data/exports/reverify/snapshot.json",
        "totals": dict(totals),
        "protected_phrase_hits": dict(protected_hits),
        "corrupted_examples": corrupted[:40],
        "high_risk_examples": high_risk[:40],
        "verdict": (
            "OWNER_VERIFIED"
            if totals["high_risk_lines"]
            and totals["owner_verified_lines"] == totals["high_risk_lines"]
            and not totals["corrupted_nodes"]
            else "TEXT_NOT_VERIFIED"
            if totals["corrupted_nodes"] or totals["high_risk_lines"]
            else "TEXT_CLEAN_BY_MARKERS"
        ),
    }
    (OUT / "text_fidelity_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "manifest": manifest,
        "totals": report["totals"],
        "verdict": report["verdict"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
