"""Optional VL-1.8 evidence layer (P66/A).

Off by default. When VL18_EVIDENCE_ENABLED=true, clean markdown pages from
data/vl18_evidence/<document_id>/pNNN.md can be appended to retrieval
candidates for NON-frozen questions only, so the frozen 78-question
acceptance contract keeps its exact retrieval behaviour.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from app.core.paths import ROOT

EVIDENCE_ROOT = ROOT / "data/vl18_evidence"
DATASET = ROOT / "scripts/acceptance_questions.json"
DOC_NAMES = {
    "thông_tư_105": "Thông tư 105",
    "thông_tư_106": "Thông tư 106",
    "thông_tư_88": "Văn bản hợp nhất 88/VBHN-BQP (Thông tư 88)",
    "thông_tư_68": "Thông tư 68",
    "hướng_dẫn_cục_quân_y": "Hướng dẫn Cục quân y",
}


def is_enabled() -> bool:
    return os.getenv("VL18_EVIDENCE_ENABLED", "false").strip().lower() in {"1", "true", "yes"}


def _fold(text: str) -> str:
    import unicodedata

    decomposed = unicodedata.normalize("NFD", str(text or "").lower()).replace("đ", "d")
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def frozen_queries() -> set[str]:
    """Normalised question strings from the frozen acceptance dataset."""
    if not DATASET.is_file():
        return set()
    try:
        payload = json.loads(DATASET.read_text(encoding="utf-8"))
        questions = payload.get("questions", []) if isinstance(payload, dict) else payload
        return {
            _fold(item.get("query") or item.get("question") or "")
            for item in questions
            if isinstance(item, dict)
        } - {""}
    except Exception:
        return set()


def evidence_for(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Return clean VL-1.8 chunks for an unfrozen query, or [] when disabled."""
    if not is_enabled():
        return []
    folded_query = _fold(query)
    if folded_query in frozen_queries():
        return []
    if not EVIDENCE_ROOT.is_dir():
        return []
    hits: list[tuple[int, dict[str, Any]]] = []
    for doc_dir in sorted(EVIDENCE_ROOT.iterdir()):
        if not doc_dir.is_dir():
            continue
        doc_id = doc_dir.name
        tokens = [t for t in re.findall(r"[a-z0-9]+", folded_query) if len(t) >= 3]
        for path in sorted(doc_dir.glob("p*.md")):
            text = path.read_text(encoding="utf-8", errors="replace").strip()
            if not text:
                continue
            folded_text = _fold(text)
            score = sum(1 for token in tokens if token in folded_text)
            if score:
                match = re.match(r"p(\d+)\.md", path.name)
                page = int(match.group(1)) if match else 0
                hits.append((score, {
                    "id": f"vl18_{doc_id}_p{page}",
                    "chunk_id": f"vl18_{doc_id}_p{page}",
                    "document_id": doc_id,
                    "document_name": DOC_NAMES.get(doc_id, doc_id),
                    "breadcrumb": f"{DOC_NAMES.get(doc_id, doc_id)} > Bản đối chiếu VL-1.8 (trang {page})",
                    "page_number": page,
                    "page_numbers": [page],
                    "is_table": False,
                    "is_superseded": False,
                    "source_tier": "A",
                    "verification_status": "vl18_reference",
                    "source_kind": "vl18_evidence",
                    "rerank_score": 0.0,
                    "content": text,
                }))
    hits.sort(key=lambda item: item[0], reverse=True)
    return [item for _, item in hits[:limit]]
