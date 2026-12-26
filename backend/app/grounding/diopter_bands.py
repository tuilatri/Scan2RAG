"""Diopter-band score lookup for myopia questions.

The canonical tier-A table only stores myopia rows as *ranges*
(`Cận thị từ -4D đến dưới -5D` → 5 điểm, `Cận thị từ -5D trở lên` → 6 điểm).
A question phrased with a concrete value (`-4,5D`, `6D`) matches none of those
labels, so it used to fall through to the local model, which answers one
confident score and cites whatever table it likes (measured: "6 điểm" cited at
the *visual-acuity* appendix of Thông tư 88 — the wrong table).

This module answers such questions deterministically from the same corpus rows
`row_index` indexes: the band is derived from the numbers in the row label, so
no score is ever invented. A range crossing a band boundary is answered
honestly with both bands instead of silently picking one.
"""

from __future__ import annotations

import re
from typing import Any

from app.grounding.row_index import _rows, normalize_query

_MYOPIC_TOKEN = "can thi"
# "diop" is the abbreviation the corpus itself uses ("1,5 diop"); requiring the
# full "diopt" made the rule silently defer on those questions, and the model
# then answered a wrong score (measured: HQ-07, 5,5 diop answered 5 instead of 6).
# Word boundaries keep "đô" from matching inside unrelated words and keep the
# AC-23 eligibility question out (it has no score intent anyway).
_DIOPTER_IN_QUERY = re.compile(
    r"([+-]?)\s*(\d+(?:[.,]\d+)?)\s*(?:D\b|độ\b|đô\b|diop(?:t(?:er)?)?\b)",
    re.IGNORECASE,
)
_DIOPTER_IN_ROW = re.compile(r"([+-])\s*(\d+(?:[.,]\d+)?)\s*D", re.IGNORECASE)
_SCORE_INTENT = (
    "may diem",
    "bao nhieu diem",
    "cham may",
    "cham bao nhieu",
    "cho may diem",
    "tinh diem gi",
)
# A question that names a document must keep the retrieval/LLM path: the frozen
# set expects the VBHN-88 variant of a band question to cite Thông tư 88 p29,
# while the document-agnostic one cites Thông tư 105 p23 (measured on the
# acceptance dataset). Answering either from a hardcoded document would be wrong.
_DOCUMENT_MENTION = re.compile(r"(thong\s*tu|thông\s*tư|vbhn|hop\s*nhat|hợp\s*nhất)")
# Boundary probes BP-01..06 (2026-12-26) showed the blanket deferral above also
# blocks the natural "theo Thông tư 105" phrasing of a concrete-value question,
# which then timed out on the LLM path into the refusal template. The band rows
# this rule reads ARE Thông tư 105 p23 rows, so naming TT105 makes the citation
# correct: answer those deterministically. Any other naming (VBHN-88/TT88/TT106,
# or several documents at once) keeps the deferral.
_TT105_MENTION = re.compile(r"thong[\s_]*tu[\s_]*105", re.IGNORECASE)
_OTHER_DOC_MENTION = re.compile(
    r"thong[\s_]*tu[\s_]*(?:88|106)|vbhn|hop[\s_]*nhat", re.IGNORECASE
)


def _magnitude(raw: str) -> float:
    """Absolute diopter value; a band is identified by magnitude, not sign."""
    return abs(float(raw.replace(",", ".")))


def _bands() -> list[dict[str, Any]]:
    """Myopia score bands parsed from the corpus rows (no hardcoded score)."""
    out: list[dict[str, Any]] = []
    for row in _rows():
        normalized = str(row.get("normalized") or "")
        if _MYOPIC_TOKEN not in normalized:
            continue
        numbers = _DIOPTER_IN_ROW.findall(str(row.get("condition") or ""))
        if not numbers:
            continue
        magnitudes = sorted({_magnitude(raw) for _, raw in numbers})
        open_ended = len(magnitudes) == 1 or "tro len" in normalized
        out.append(
            {
                "row": row,
                "lower": magnitudes[0],
                "upper": None if open_ended else magnitudes[-1],
                "open_ended": open_ended,
            }
        )
    return out


def _band_for(magnitude: float, bands: list[dict[str, Any]]) -> dict[str, Any] | None:
    for band in bands:
        if magnitude < band["lower"]:
            continue
        if band["upper"] is None or magnitude < band["upper"]:
            return band
    return None


def _bands_overlapping(
    lower: float, upper: float | None, bands: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Bands whose interval intersects ``[lower, upper)`` (``None`` = open)."""
    out: list[dict[str, Any]] = []
    for band in bands:
        band_upper = band["upper"]
        if band_upper is None and band["open_ended"]:
            # Open-ended band: overlaps when it starts at or below the range.
            if band["lower"] < (upper if upper is not None else float("inf")):
                out.append(band)
            continue
        if band_upper is None:
            continue
        if upper is None:
            overlaps = band_upper > lower
        else:
            overlaps = band_upper > lower and band["lower"] < upper
        if overlaps:
            out.append(band)
    return out


def _format_magnitude(value: float) -> str:
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    if "." in text:
        text = text.replace(".", ",")
    return f"-{text}D"


def _band_label(band: dict[str, Any]) -> str:
    """Label rebuilt from the band numbers, not from garbled OCR text."""
    lower = _format_magnitude(band["lower"])
    if band["open_ended"] or band["upper"] is None:
        return f"Cận thị từ {lower} trở lên"
    return f"Cận thị từ {lower} đến dưới {_format_magnitude(band['upper'])}"


def _range_hits(
    bands: list[dict[str, Any]], values: list[float], all_bands: list[dict[str, Any]]
) -> list[tuple[dict[str, Any], float]]:
    """Pair each queried value with the band that actually holds it."""
    out: list[tuple[dict[str, Any], float]] = []
    for value in values:
        band = _band_for(value, all_bands)
        if band is None or band not in bands:
            continue
        out.append((band, value))
    return out


def answer_diopter_band(query: str) -> tuple[str, str, str, int] | None:
    """Deterministic answer for a myopia score question, else ``None``.

    Returns the ``(answer, document_id, document_name, page)`` tuple the caller
    (:meth:`GroundedQAService._medical_row_answer`) already expects, so every
    existing call site keeps working unchanged.
    """
    # normalize_query strips combining marks, but "đ" has none, so fold it
    # explicitly ("điểm" -> "diem") before matching the intent tokens.
    folded = normalize_query(query).replace("đ", "d")
    if _MYOPIC_TOKEN not in folded:
        return None
    tt105_named = False
    if _DOCUMENT_MENTION.search(folded) or _DOCUMENT_MENTION.search(str(query)):
        # Only the TT105-only naming may be answered here (see _TT105_MENTION
        # above); every other document naming keeps the retrieval/LLM path.
        if _OTHER_DOC_MENTION.search(folded) or not _TT105_MENTION.search(folded):
            return None
        tt105_named = True
    if not any(token in folded for token in _SCORE_INTENT):
        return None

    values = [_magnitude(raw) for _, raw in _DIOPTER_IN_QUERY.findall(str(query))]
    if not values:
        return None

    bands = _bands()
    if tt105_named:
        # Guarantee the citation: keep only the TT105 rows (the question names
        # TT105, so a TT88 row - if the index ever carries one - would cite the
        # wrong document).
        bands = [b for b in bands if str(b["row"].get("document_id")) == "thông_tư_105"]
    if not bands:
        return None

    # Band-difference questions ("tu -5D tro len nhieu hon tu -3D den duoi -4D
    # bao nhieu diem?", measured on hard-set v2 N1): state both band scores and
    # the difference instead of only listing bands. Patterns mirror the corpus
    # row labels; values come from the same rows, never hardcoded.
    if any(token in folded for token in ("nhieu hon", "it hon", "chenh lech")):
        open_match = re.search(r"tu\s*-\s*(\d+(?:[.,]\d+)?)d tro len", folded)
        range_match = re.search(
            r"tu\s*-\s*(\d+(?:[.,]\d+)?)d den duoi\s*-\s*(\d+(?:[.,]\d+)?)d", folded
        )
        if open_match and range_match:
            def _by_lower(raw: str) -> dict[str, Any] | None:
                mag = abs(float(raw.replace(",", ".")))
                return next((b for b in bands if b["lower"] == mag), None)

            band_a = _by_lower(open_match.group(1))
            band_b = _by_lower(range_match.group(1))
            if band_a is not None and band_b is not None:
                row_a, row_b = band_a["row"], band_b["row"]
                if str(row_a["document_id"]) == str(row_b["document_id"]) and int(
                    row_a["page"]
                ) == int(row_b["page"]):
                    value_a = int(float(row_a["value"]))
                    value_b = int(float(row_b["value"]))
                    from app.services.qa_service import _document_name

                    answer = (
                        "Theo bảng điểm tiêu chuẩn sức khỏe, cận thị từ "
                        f"- {open_match.group(1).replace('.', ',')}D trở lên được {value_a} điểm; "
                        f"cận thị từ - {range_match.group(1).replace('.', ',')}D đến dưới "
                        f"- {range_match.group(2).replace('.', ',')}D được {value_b} điểm; "
                        f"chênh lệch {abs(value_a - value_b)} điểm."
                    )
                    return (
                        answer,
                        str(row_a["document_id"]),
                        _document_name(str(row_a["document_id"])),
                        int(row_a["page"]),
                    )

    if len(values) >= 2 and "den" in folded:
        # "từ -4,5D đến dưới -5,5D": a range, not two separate questions - the
        # band(s) that intersect the range answer it.
        lower, upper = min(values), max(values)
        unique = _bands_overlapping(lower, upper, bands)
        if not unique:
            return None
        hits = [(band, value) for band, value in _range_hits(unique, values, bands)]
    else:
        hits = []
        for value in values:
            band = _band_for(value, bands)
            if band is None:
                # Outside every band (e.g. "dưới -3D" below the first row): no
                # grounded answer exists, so defer instead of guessing.
                return None
            hits.append((band, value))
        unique = []
        for band, _ in hits:
            if band not in unique:
                unique.append(band)

    row = unique[0]["row"]
    doc_id = str(row["document_id"])
    page = int(row["page"])
    if any(
        str(band["row"]["document_id"]) != doc_id or int(band["row"]["page"]) != page
        for band in unique
    ):
        # One citation per band would be needed; the caller's contract carries
        # a single citation, so defer to the LLM path instead.
        return None

    score = int(float(row["value"]))
    if len(unique) == 1:
        band = unique[0]
        answer = (
            f"Theo bảng điểm tiêu chuẩn sức khỏe, {_band_label(band)} được "
            f"{score} điểm. Kết luận đi hay không cần xem tổng phân loại sức khỏe."
        )
    else:
        parts = [
            f"mức {_format_magnitude(value)} nằm trong {_band_label(band)} được "
            f"{int(float(band['row']['value']))} điểm"
            for band, value in hits
        ]
        answer = (
            "Theo bảng điểm tiêu chuẩn sức khỏe, khoảng hỏi vượt qua nhiều mức: "
            + "; ".join(parts)
            + ". Kết luận đi hay không cần xem tổng phân loại sức khỏe."
        )

    from app.services.qa_service import _document_name

    return answer, doc_id, _document_name(doc_id), page


__all__ = ["answer_diopter_band"]
