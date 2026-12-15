"""Fidelity gate: only authority-tiered evidence may support an answer.

Tier A = canonical DOCX / consolidated VBHN / rebuilt rule.
Tier B = official text pending sign-off (usable, but caveated when needed).
Tier C = OCR candidate, Tier D = unverified/superseded — never a sole source.
"""

from __future__ import annotations

import re
from typing import Any

FIDELITY_REFUSAL_MESSAGE = (
    "Câu hỏi này hiện chỉ có nguồn OCR/chưa đối soát trong corpus. "
    "Tôi chưa thể trả lời bằng nguồn đã kiểm chứng; vui lòng đối soát với "
    "bản gốc/VBHN hoặc đưa vào hàng đợi review."
)
FIDELITY_CAVEAT_MESSAGE = (
    "Lưu ý: một số ý trong câu trả lời chưa được đối chiếu trực tiếp trong "
    "đoạn trích đã kiểm chứng; anh/chị vui lòng kiểm tra lại trích dẫn "
    "trước khi sử dụng."
)


def strip_embedded_scope_refusal(answer: str) -> str:
    """Drop a scope-refusal sentence the model appended after answering.

    The prompt tells the model to refuse out-of-scope questions with this
    exact sentence; on partially in-scope questions it sometimes answers
    and then appends the refusal anyway, producing a self-contradictory
    reply.  A whole-answer refusal is left untouched.
    """
    from app.guards.scope_guard import SCOPE_REFUSAL_MESSAGE

    text = str(answer or "").strip()
    if SCOPE_REFUSAL_MESSAGE in text and text != SCOPE_REFUSAL_MESSAGE:
        text = text.replace(SCOPE_REFUSAL_MESSAGE, "").strip()
        text = re.sub(r"\n{3,}", "\n\n", text)
    return text

_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")
_SCORE_CLAIM_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*điểm", re.IGNORECASE)
_DOC_CLAIM_RE = re.compile(r"Thông tư\s*(\d+)", re.IGNORECASE)


def _number(value: str) -> str:
    return re.sub(r"(\d+),(\d+)", r"\1.\2", value)


def tier_of(chunk: dict[str, Any]) -> str:
    return str(chunk.get("source_tier") or "D").upper()


def usable_chunks(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        chunk for chunk in chunks
        if tier_of(chunk) in {"A", "B"}
        and not chunk.get("is_superseded")
        and not str(chunk.get("verification_status", "")).startswith("superseded")
    ]


def gate_context(query: str, chunks: list[dict[str, Any]]) -> dict[str, object]:
    usable = usable_chunks(chunks)
    if not usable:
        return {
            "passed": False,
            "reason": "no_authoritative_source",
            "usable": 0,
            "total": len(chunks),
        }
    return {"passed": True, "reason": "", "usable": len(usable), "total": len(chunks)}


def _evidence_text(chunks: list[dict[str, Any]]) -> str:
    return " ".join(
        " ".join(
            str(chunk.get(key, ""))
            for key in ("content", "breadcrumb", "document_name")
        )
        for chunk in chunks
    ).lower()


def _number_supported(number: str, evidence: str) -> bool:
    needle = _number(number)
    return re.search(
        r"(?<![\d.])" + re.escape(needle) + r"(?![\d.])", evidence
    ) is not None


def gate_answer(answer: str, chunks: list[dict[str, Any]]) -> dict[str, object]:
    usable = usable_chunks(chunks)
    if not usable:
        return {
            "passed": False,
            "reason": "no_authoritative_source",
            "missing": [],
            "checked": 0,
        }
    evidence = _evidence_text(usable)
    missing: list[str] = []
    checked = 0
    for match in _SCORE_CLAIM_RE.finditer(answer):
        checked += 1
        if not _number_supported(match.group(1), evidence):
            missing.append(match.group(0))
    for match in _DOC_CLAIM_RE.finditer(answer):
        checked += 1
        if match.group(1) not in evidence:
            missing.append(match.group(0))
    if missing:
        return {
            "passed": False,
            "reason": "unsupported_high_stakes_claim",
            "missing": sorted(set(missing)),
            "checked": checked,
        }
    return {"passed": True, "reason": "", "missing": [], "checked": checked}
