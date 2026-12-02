"""Claim extraction and evidence checks for grounded answers."""

from __future__ import annotations

import re
from typing import Any

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")
DOC_RE = re.compile(r"(?:Thông tư|VBHN)\s*(\d+)", re.IGNORECASE)


def _normalize_decimals(text: str) -> str:
    return re.sub(r"(\d+),(\d+)", r"\1.\2", str(text))


def verify_claims(answer: str, required_claims: list[str]) -> dict[str, object]:
    lowered = _normalize_decimals(answer).lower()
    missing = [
        claim for claim in required_claims
        if _normalize_decimals(claim).lower() not in lowered
    ]
    return {
        "passed": not missing,
        "checked": len(required_claims),
        "missing": missing,
    }


def extract_claims(answer: str) -> list[str]:
    """Return normalized numeric and document-reference claims from an answer."""
    normalized = _normalize_decimals(answer)
    doc_values = set(DOC_RE.findall(normalized)) | set(
        re.findall(r"\bTT\s*(\d+)", normalized, re.IGNORECASE)
    )
    claims = {
        match.group(0) for match in NUMBER_RE.finditer(normalized)
        if match.group(0) not in doc_values
    }
    claims.update(f"TT{value}" for value in doc_values)
    return sorted(claims)


def verify_evidence_claims(answer: str, chunks: list[dict[str, Any]]) -> dict[str, object]:
    """Check every extracted claim against the cited chunk text/metadata."""
    evidence = " ".join(
        " ".join(str(chunk.get(key, "")) for key in ("content", "breadcrumb", "document_name"))
        for chunk in chunks
    )
    evidence_numbers = set(extract_claims(_normalize_decimals(evidence)))
    answer_numbers = set(extract_claims(answer))
    missing = sorted(answer_numbers - evidence_numbers)
    return {
        "passed": not missing,
        "checked": len(answer_numbers),
        "missing": missing,
    }
