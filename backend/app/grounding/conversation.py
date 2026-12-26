"""Rule-based conversational query resolution (multi-turn, step 7).

The frozen cascade answers STANDALONE questions (coverage map: 100% of the
Tier-A score table, both shapes). Follow-ups are elliptical ("vậy 1,4 diop
thì sao?", "còn của Thông tư 88?", "bệnh đó có được gọi nhập ngũ không?")
and the stateless API receives them without context: measured baseline
1/9 = 11.1% raw follow-up correctness (multiturn_probes, 2026-12-26).

This module resolves an elliptical follow-up into a standalone question
using ONLY the previous user turn. Design rules (all measured, none guessed):

* Rule-based only - no LLM, no retrieval; the resolved question then goes
  through the SAME deterministic cascade, so a resolved question is answered
  by the machinery the coverage map proved (100%).
* Defer by default - every pattern must match exactly; anything uncertain
  returns (raw_query, False) and the system behaves exactly as before.
* No history = (query, False) immediately: the single-turn path is
  byte-identical to today (the frozen gate proves it).
* Resolving is not the same as answering: a resolved question with no
  deterministic branch (e.g. the VBHN effective-date carry-over, S6-T2)
  still falls to the LLM - the resolver never invents grounding.

Patterns (validated against the 8 probe sequences):
  P1 value substitution   "vậy 1,4 diop thì sao?"      -> prev query, value swapped
  P2 document topic swap  "còn của Thông tư 88?"       -> prev query, doc swapped
  P3 possessive reference "bệnh đó có được gọi..."     -> possessive replaced by subject
  P4 basis carry-over     "căn cứ khoản nào?"          -> prev query + basis clause
"""

from __future__ import annotations

import re
from typing import Any

# --- value patterns ---------------------------------------------------------
_UNIT_VALUE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(diop|độ)\b", re.IGNORECASE)
_DEGREE_N_RE = re.compile(r"\bđộ\s*(\d+(?:[.,]\d+)?)", re.IGNORECASE)
# The gap between "tổng" and its fraction may contain digits ("tổng thị lực
# 2 mắt 19/10"), so the lazy gap cannot exclude digits - it just stays short.
_TOTAL_FRACTION_RE = re.compile(r"tổng.{0,30}?(\d+(?:[.,]\d+)?)\s*/\s*10", re.IGNORECASE)

# --- document patterns ------------------------------------------------------
_DOC_RE = re.compile(
    r"(thông\s*tư\s*\d+(?:/\d{4}/tt-bqp)?|văn\s*bản\s*hợp\s*nhất(?:\s*số)?\s*\d+(?:/\w+(?:-\w+)?)?|vbhn-?bqp)",
    re.IGNORECASE,
)

# --- possessive patterns ----------------------------------------------------
_POSSESSIVE_RE = re.compile(
    r"\b(bệnh đó|bệnh này|bệnh trên|bệnh nói trên|văn bản đó|văn bản này|tài liệu đó)\b",
    re.IGNORECASE,
)
_SCORE_SUBJECT_RE = re.compile(
    r"^(.+?)\s+(?:được tính mấy điểm|được mấy điểm|tính mấy điểm|cho mấy điểm)\b",
    re.IGNORECASE,
)
_ELIGIBILITY_SUBJECT_RE = re.compile(r"^(.+?)\s+(?:có được gọi nhập ngũ|có bị loại)\b", re.IGNORECASE)
_DOC_SUBJECT_RE = re.compile(r"^((?:thông\s*tư\s*\d+|văn\s*bản\s*hợp\s*nhất[^,?.]*)(?:\s*(?:có|thì|còn)\b.*)?)", re.IGNORECASE)

_SUBSTITUTION_SHAPE_RE = re.compile(
    r"^(vậy|va|còn|con|thế|the)\b|\b(thì sao\?|thi sao\?|thì\?|thi\?)$",
    re.IGNORECASE,
)
_BASIS_RE = re.compile(r"^(căn cứ[^?]*nào\?|khoản nào\?|điều khoản nào\?)$", re.IGNORECASE)


def _previous_user_query(history: list[dict[str, Any]]) -> str | None:
    for message in reversed(history):
        if str(message.get("role") or "") == "user":
            content = str(message.get("content") or "").strip()
            if content:
                return content
    return None


def _resolve_value_substitution(query: str, prev: str) -> str | None:
    """P1: same topic, new numeric value ("vậy 1,4 diop thì sao?")."""
    lowered = query.lower()
    if not _SUBSTITUTION_SHAPE_RE.search(lowered):
        return None

    # (a) "độ N thì?" - grade substitution.
    m = _DEGREE_N_RE.search(lowered)
    if m and "độ" in prev.lower():
        new_value = m.group(1)
        old = _DEGREE_N_RE.search(prev.lower())
        if old and old.group(1) != new_value:
            resolved = re.sub(
                r"(độ\s*)" + re.escape(old.group(1)),
                r"\g<1>" + new_value,
                prev,
                count=1,
                flags=re.IGNORECASE,
            )
            if resolved != prev:
                return resolved
        return None

    # (b) "tổng X/10" - acuity total substitution (only the fraction after
    #     "tổng"; the right-eye fraction must stay untouched).
    m = _TOTAL_FRACTION_RE.search(lowered)
    if m:
        new_fraction = m.group(1)
        prev_total = _TOTAL_FRACTION_RE.search(prev)
        if prev_total and prev_total.group(1) != new_fraction:
            # Replace only the fraction captured in the "tổng ... X/10" context.
            start = prev_total.start(1)
            end = prev_total.end(1)
            resolved = prev[:start] + new_fraction + prev[end:]
            if resolved != prev:
                return resolved
        return None

    # (c) "{n} {unit}" with a matching unit in prev ("1,4 diop" <-> "1,6 diop").
    m = _UNIT_VALUE_RE.search(lowered)
    if m:
        new_value, unit = m.group(1), m.group(2)
        prev_match = re.search(
            r"(\d+(?:[.,]\d+)?)\s*" + re.escape(unit), prev, re.IGNORECASE
        )
        if prev_match and prev_match.group(1) != new_value:
            start, end = prev_match.span(1)
            resolved = prev[:start] + new_value + prev[end:]
            if resolved != prev:
                return resolved
    return None


def _resolve_doc_topic(query: str, prev: str) -> str | None:
    """P2: swap the named document ("còn của Thông tư 88?")."""
    lowered = query.lower()
    if not _SUBSTITUTION_SHAPE_RE.search(lowered):
        return None
    new_docs = _DOC_RE.findall(query)
    if not new_docs:
        return None
    new_doc = new_docs[0]
    prev_docs = _DOC_RE.findall(prev)
    if not prev_docs:
        return None
    old_doc = prev_docs[0]
    if old_doc.lower() == new_doc.lower():
        return None
    resolved = prev.replace(old_doc, new_doc, 1)
    return resolved if resolved != prev else None


def _resolve_possessive(query: str, prev: str) -> str | None:
    """P3: replace 'bệnh đó'/'văn bản đó' with the previous subject."""
    if not _POSSESSIVE_RE.search(query):
        return None
    subject = None
    for pattern in (_SCORE_SUBJECT_RE, _ELIGIBILITY_SUBJECT_RE, _DOC_SUBJECT_RE):
        m = pattern.match(prev.strip())
        if m:
            candidate = m.group(1).strip()
            if candidate:
                subject = candidate
                break
    if subject is None:
        return None
    resolved = _POSSESSIVE_RE.sub(subject, query, count=1)
    return resolved if resolved != query else None


def _resolve_basis_carryover(query: str, prev: str) -> str | None:
    """P4: 'căn cứ khoản nào?' -> prev question + basis clause."""
    if not _BASIS_RE.match(query.strip()):
        return None
    # Keep the previous question intact and append the basis clause.
    resolved = f"{prev.rstrip('.!?')} theo căn cứ khoản nào?"
    return resolved if resolved != prev else None


_RESOLVERS = (
    _resolve_value_substitution,
    _resolve_doc_topic,
    _resolve_possessive,
    _resolve_basis_carryover,
)


def resolve_conversational_query(
    query: str, history: list[dict[str, Any]] | None
) -> tuple[str, bool]:
    """Resolve an elliptical follow-up against the conversation history.

    Returns ``(resolved_query, was_resolved)``. Without history - or without
    an exact pattern match - the raw query is returned with ``False``: the
    single-turn behaviour is unchanged by construction.
    """
    if not history:
        return query, False
    prev = _previous_user_query(history)
    if not prev:
        return query, False
    stripped = query.strip()
    if not stripped:
        return query, False
    for resolver in _RESOLVERS:
        try:
            resolved = resolver(stripped, prev)
        except Exception:
            resolved = None
        if resolved and resolved.strip() and resolved.strip() != stripped:
            return resolved.strip(), True
    return query, False


__all__ = ["resolve_conversational_query"]
