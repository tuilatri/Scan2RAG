"""Read-only endpoint for the clean VL-1.8 transcription of a PDF page.

Used by the web UI as a side-by-side comparison panel. It never feeds the
answer prompt and does not replace the original corpus/citations.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.security import verify_api_key
from app.grounding.vl18_evidence import EVIDENCE_ROOT

router = APIRouter(prefix="/api/v1/evidence", tags=["Evidence"])


class EvidenceResponse(BaseModel):
    document_id: str
    page: int
    content: str
    source: str


def allowed_documents() -> set[str]:
    if not EVIDENCE_ROOT.is_dir():
        return set()
    return {p.name for p in EVIDENCE_ROOT.iterdir() if p.is_dir()}


def read_evidence(document_id: str, page: int) -> dict[str, Any] | None:
    """Return the clean text of one document page, or None when absent."""
    if document_id not in allowed_documents() or not isinstance(page, int):
        return None
    if not 1 <= page <= 999:
        return None
    path = EVIDENCE_ROOT / document_id / f"p{page:03d}.md"
    if not path.is_file():
        return None
    content = path.read_text(encoding="utf-8", errors="replace").strip()
    if not content:
        return None
    return {
        "document_id": document_id,
        "page": page,
        "content": content,
        "source": f"data/vl18_evidence/{document_id}/p{page:03d}.md",
    }


@router.get(
    "/{document_id}/{page}",
    response_model=EvidenceResponse,
    dependencies=[Depends(verify_api_key)],
)
def get_evidence(
    document_id: str,
    page: int,
) -> EvidenceResponse:
    result = read_evidence(document_id, page)
    if result is None:
        raise HTTPException(status_code=404, detail="VL-1.8 evidence not found for this document/page")
    return EvidenceResponse(**result)
