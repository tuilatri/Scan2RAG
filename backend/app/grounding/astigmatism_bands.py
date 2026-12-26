"""Astigmatism band score lookup (canonical (2b), owner-approved 2026-12-26).

The canonical docx store carried ZERO matchable astigmatism facts: the
"sinh lý hoặc < 1D" row existed but without the section label (matchers
filter on "loạn thị"), and the "≥ 1D | 3" row had been dropped by the docx
importer (its slot 014 was filled by a pterygium row). The exact-match
branch in ``decide_multi`` could therefore never decide, and concrete-value
questions fell through to the section listing, which shows BOTH bands
without concluding (measured 2026-12-26: probe ASTH05 "loạn thị 0,5 độ"
answered with two sentences listing "< 1D ... 2 điểm" and "≥ 1D ... 3 điểm").

The two signed facts carry the band boundaries in their condition text; this
module answers a concrete diopter value with the single band that holds it -
mirroring ``diopter_bands``: scores always come from the signed canonical
facts, never hardcoded, and a value outside every band defers instead of
guessing.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from app.grounding.row_index import normalize_query

# Same unit alternation as the diopter rule (the corpus writes "1D"/"độ";
# "diop" is kept for user phrasings even though the corpus abbreviation is
# myopia-specific - the score-intent and "loạn thị" gates above keep it safe).
_VALUE_IN_QUERY = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(?:D\b|độ\b|đô\b|diop(?:t(?:er)?)?\b)",
    re.IGNORECASE,
)
_BAND_IN_CONDITION = re.compile(r"([<>≤≥])\s*(\d+(?:[.,]\d+)?)\s*D", re.IGNORECASE)
_SCORE_INTENT = (
    "may diem",
    "bao nhieu diem",
    "cham may",
    "cham bao nhieu",
    "cho may diem",
    "tinh diem gi",
)
# Mirrors the diopter rule's document guard: the signed facts are TT105 p23
# rows, so a question naming another document (VBHN-88/TT88/TT106, or several
# documents) has no grounded citation here and must keep the LLM path.
_DOCUMENT_MENTION = re.compile(r"(thong\s*tu|thông\s*tư|vbhn|hop\s*nhat|hợp\s*nhất)")
_TT105_MENTION = re.compile(r"thong[\s_]*tu[\s_]*105", re.IGNORECASE)
_OTHER_DOC_MENTION = re.compile(
    r"thong[\s_]*tu[\s_]*(?:88|106)|vbhn|hop[\s_]*nhat", re.IGNORECASE
)


def _magnitude(raw: str) -> float:
    return float(raw.replace(",", "."))


@lru_cache(maxsize=1)
def astigmatism_bands() -> tuple[dict[str, Any], ...]:
    """Signed astigmatism bands parsed from the canonical store (cached)."""
    from app.graph.eligibility_graph import EligibilityGraph

    graph = EligibilityGraph.build()
    out: list[dict[str, Any]] = []
    for fact in graph.facts:
        condition = str(fact.get("condition") or "")
        if "loạn thị" not in condition.lower():
            continue
        value = fact.get("value")
        if value is None:
            continue
        match = _BAND_IN_CONDITION.search(condition)
        if match is None:
            continue
        out.append(
            {
                "op": match.group(1),
                "bound": _magnitude(match.group(2)),
                "score": int(float(value)),
                "fact_id": str(fact.get("id") or ""),
                "document_id": str(fact.get("document_id") or ""),
                "page": int(fact.get("page") or 0),
                "condition": condition,
            }
        )
    out.sort(key=lambda band: band["bound"])
    return tuple(out)


def clear_band_cache() -> None:
    """Test hook: the canonical store is static per process, but tests may
    rebuild it; drop the memo so the next call re-reads the store."""
    astigmatism_bands.cache_clear()


def band_for(value: float, bands: tuple[dict[str, Any], ...] | list[dict[str, Any]]) -> dict[str, Any] | None:
    """The band whose interval holds ``value`` (first match in bound order)."""
    for band in bands:
        bound = band["bound"]
        op = band["op"]
        if op in ("<", "≤"):
            if value < bound or (op == "≤" and value == bound):
                return band
        else:  # "≥" / ">"
            if value > bound or (op == "≥" and value == bound):
                return band
    return None


def band_label(band: dict[str, Any]) -> str:
    """Clean Vietnamese label rebuilt from the band numbers, not the raw row."""
    text = f"{band['bound']:g}".replace(".", ",")
    op = band["op"]
    if op == "<":
        return f"loạn thị dưới {text}D (sinh lý)"
    if op == "≤":
        return f"loạn thị nhiều nhất {text}D"
    if op == ">":
        return f"loạn thị lớn hơn {text}D"
    return f"loạn thị từ {text}D trở lên"  # "≥"


def answer_astigmatism_band(query: str) -> tuple[str, str, str, int] | None:
    """Deterministic answer for an astigmatism score question, else ``None``.

    Returns the ``(answer, document_id, document_name, page)`` tuple the
    caller (:meth:`GroundedQAService._medical_row_answer`) already expects,
    so it wires in exactly where ``answer_diopter_band`` sits.
    """
    folded = normalize_query(query).replace("đ", "d")
    if "loan thi" not in folded:
        return None
    if _DOCUMENT_MENTION.search(folded) or _DOCUMENT_MENTION.search(str(query)):
        if _OTHER_DOC_MENTION.search(folded) or not _TT105_MENTION.search(folded):
            return None
    if not any(token in folded for token in _SCORE_INTENT):
        return None

    values = [_magnitude(raw) for raw in _VALUE_IN_QUERY.findall(str(query))]
    if not values:
        return None

    bands = astigmatism_bands()
    if not bands:
        return None

    hits: list[tuple[dict[str, Any], float]] = []
    unique: list[dict[str, Any]] = []
    for value in values:
        band = band_for(value, bands)
        if band is None:
            # Outside every signed band: no grounded answer exists, defer.
            return None
        hits.append((band, value))
        if band not in unique:
            unique.append(band)

    row_doc = str(unique[0]["document_id"])
    row_page = int(unique[0]["page"])
    if any(
        str(band["document_id"]) != row_doc or int(band["page"]) != row_page
        for band in unique
    ):
        # One citation per band would be needed; the caller's contract carries
        # a single citation, so defer to the LLM path instead.
        return None

    if len(unique) == 1:
        band = unique[0]
        answer = (
            f"Theo bảng điểm tiêu chuẩn sức khỏe, {band_label(band)} được "
            f"{band['score']} điểm. Kết luận đi hay không cần xem tổng phân "
            "loại sức khỏe."
        )
    else:
        parts = [
            f"loạn thị {_magnitude(value):g}".replace(".", ",") + f"D nằm trong {band_label(band)} được {band['score']} điểm"
            for band, value in hits
        ]
        answer = (
            "Theo bảng điểm tiêu chuẩn sức khỏe, các mức hỏi thuộc nhiều dải: "
            + "; ".join(parts)
            + ". Kết luận đi hay không cần xem tổng phân loại sức khỏe."
        )

    from app.services.qa_service import _document_name

    return answer, row_doc, _document_name(row_doc), row_page


__all__ = [
    "answer_astigmatism_band",
    "astigmatism_bands",
    "band_for",
    "band_label",
    "clear_band_cache",
]
