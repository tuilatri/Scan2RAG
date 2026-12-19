"""P72 - context packing for the grounded prompt.

The retrieval pipeline hands the local LLM the reranked chunks verbatim.  A
single medical score table window can add thousands of characters, which
slows the local model down until the request times out (P71: 11.3 s ->
105.5 s, the answer then became the "cannot connect" refusal).

``pack_context`` keeps the **evidence** intact and only bounds what is sent
to the model:

* the chunk list is never reordered and no chunk is dropped;
* a table window is compacted to its header, the rows that match the query
  and a marker that points to the page;
* every other chunk is cut on a word boundary;
* the original text is preserved in ``original_content`` so the citation
  shown to the user is always the verbatim source.

The function is pure and deterministic: the same input always produces the
same output.
"""

from __future__ import annotations

import os
import re
import unicodedata
from typing import Any

DEFAULT_MAX_TOTAL_CHARS = 6000
DEFAULT_MAX_CHUNK_CHARS = 1200
DEFAULT_MAX_TABLE_CHARS = 800

_FOLD_DIACRITICS = re.compile(r"[̀-ͯ]")
_WORD_RE = re.compile(r"\S+")


def _fold(text: str) -> str:
    """Lowercase, strip Vietnamese diacritics, collapse the whitespace."""
    normalized = unicodedata.normalize("NFD", text.lower())
    without_marks = "".join(
        char for char in normalized if not unicodedata.combining(char)
    )
    without_marks = without_marks.replace("đ", "d").replace("Đ", "d")
    return _FOLD_DIACRITICS.sub("", without_marks)


def _query_tokens(query: str) -> list[str]:
    tokens = {
        token
        for token in _WORD_RE.findall(_fold(query))
        if len(token) > 2 and not token.isdigit()
    }
    return sorted(tokens)


def _is_table_chunk(chunk: dict[str, Any]) -> bool:
    if chunk.get("is_table"):
        return True
    return bool(re.search(r"_w\d+$", str(chunk.get("id") or "")))


def _cut(text: str, limit: int) -> str:
    """Cut the text on a word boundary and mark the cut."""
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    marker = " […]"
    head = text[: max(0, limit - len(marker))]
    space = head.rfind(" ")
    if space > limit // 2:
        head = head[:space]
    return head.rstrip() + marker


def _compact_table(text: str, tokens: list[str], limit: int, page: Any) -> str:
    """Keep the header, the query-matching rows and a pointer to the page.

    The table is only compacted when it exceeds ``limit`` - a table that fits
    is returned untouched.  When **no** row matches the query the leading rows
    are kept: a header-only table removes the evidence and makes the model
    invent a row (measured in P72.C: 7 questions answered with the same
    hallucinated score row).
    """
    if limit <= 0 or len(text) <= limit:
        return text
    lines = [line for line in text.splitlines()]
    if not lines:
        return _cut(text, limit)

    header: list[str] = []
    body: list[str] = list(lines)
    if body:
        header.append(body.pop(0))
        if body and re.fullmatch(r"[\s|:-]+", body[0]):
            header.append(body.pop(0))

    kept: list[str] = []
    for line in body:
        folded = _fold(line)
        if tokens and any(token in folded for token in tokens):
            kept.append(line)
    if not kept:
        # No row matches the query: keep the leading rows so the model still
        # sees real data instead of an empty table.
        kept = body[:2]

    omitted = max(0, len(body) - len(kept))
    marker = f"(…còn {omitted} dòng, xem trang {page})" if omitted else ""
    header_text = "\n".join(header)
    kept_text = "\n".join(kept)

    room = limit - len(header_text) - len(marker) - 2
    if room < 0:
        room = 0
    if len(kept_text) > room:
        kept_text = _cut(kept_text, room)

    parts = [part for part in (header_text, kept_text, marker) if part]
    return "\n".join(parts).strip()


def pack_context(
    chunks: list[dict[str, Any]],
    *,
    max_total_chars: int = DEFAULT_MAX_TOTAL_CHARS,
    max_chunk_chars: int = DEFAULT_MAX_CHUNK_CHARS,
    max_table_chars: int = DEFAULT_MAX_TABLE_CHARS,
    query: str = "",
    protect_tier_d: bool = False,
) -> list[dict[str, Any]]:
    """Bound the prompt context without losing a chunk or changing the order.

    Every returned chunk keeps all the original keys.  ``content`` is the text
    sent to the model, ``original_content`` is the verbatim source (used for
    the citations) and ``packed`` tells whether anything was cut.
    """
    tokens = _query_tokens(query)
    packed: list[dict[str, Any]] = []
    for chunk in chunks:
        item = dict(chunk)
        original = str(chunk.get("content") or "")
        item["original_content"] = original
        content = original
        is_table = _is_table_chunk(chunk)
        tier = str(chunk.get("source_tier") or "").upper()
        if is_table and not (protect_tier_d and tier == "D"):
            content = _compact_table(
                original, tokens, max_table_chars, chunk.get("page_number") or 0
            )
        elif max_chunk_chars > 0 and len(original) > max_chunk_chars:
            content = _cut(original, max_chunk_chars)
        item["content"] = content
        item["packed"] = content != original
        item["packed_chars"] = len(content)
        packed.append(item)

    total = sum(len(str(item.get("content") or "")) for item in packed)
    if max_total_chars > 0 and total > max_total_chars:
        packed = _shrink_to_budget(packed, max_total_chars)
    return packed


def _shrink_to_budget(
    chunks: list[dict[str, Any]], max_total_chars: int
) -> list[dict[str, Any]]:
    """Cut the chunks evenly, keeping the best-ranked ones first.

    The chunks are processed in rerank order: the first ones keep their
    content, the tail is cut (and finally emptied) until the total fits the
    budget.  No chunk is removed from the list.
    """
    budget = max_total_chars
    out: list[dict[str, Any]] = []
    for item in chunks:
        content = str(item.get("content") or "")
        original = str(item.get("original_content") or content)
        if len(content) > budget:
            content = _cut(content, max(0, budget))
            budget = 0
        else:
            budget -= len(content)
        new_item = dict(item)
        new_item["content"] = content
        new_item["packed"] = content != original
        new_item["packed_chars"] = len(content)
        out.append(new_item)
    return out


def context_budget_from_env() -> dict[str, int]:
    """Read the prompt budget from the environment (with the safe defaults)."""

    def _int(name: str, default: int) -> int:
        raw = os.getenv(name, "")
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return default
        return value if value > 0 else default

    return {
        "max_total_chars": _int("CONTEXT_MAX_TOTAL_CHARS", DEFAULT_MAX_TOTAL_CHARS),
        "max_chunk_chars": _int("CONTEXT_MAX_CHUNK_CHARS", DEFAULT_MAX_CHUNK_CHARS),
        "max_table_chars": _int("CONTEXT_MAX_TABLE_CHARS", DEFAULT_MAX_TABLE_CHARS),
    }


def retry_budget_from_env() -> dict[str, int]:
    """Budget of the timeout retry: half of the production context budget.

    The compacted retry keeps the same evidence but halves the room it may
    use, so the local model can answer inside ``LLM_LOCAL_TIMEOUT``.
    """
    budget = context_budget_from_env()

    def _int(name: str, default: int) -> int:
        raw = os.getenv(name, "")
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return default
        return value if value > 0 else default

    return {
        "max_total_chars": _int(
            "CONTEXT_RETRY_MAX_TOTAL_CHARS", max(1, budget["max_total_chars"] // 2)
        ),
        "max_chunk_chars": _int(
            "CONTEXT_RETRY_MAX_CHUNK_CHARS", max(1, budget["max_chunk_chars"] // 2)
        ),
        "max_table_chars": _int(
            "CONTEXT_RETRY_MAX_TABLE_CHARS", max(1, budget["max_table_chars"] // 2)
        ),
    }


def pack_compact_context(
    chunks: list[dict[str, Any]],
    *,
    query: str = "",
    protect_tier_d: bool = False,
    budget: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Re-pack an already packed context from the verbatim source.

    The timeout retry needs a smaller context than the production prompt but it
    must still quote the original text: ``pack_context`` keeps the verbatim
    source in ``original_content``, so the compact pass starts from there.
    """
    limits = budget or retry_budget_from_env()
    source: list[dict[str, Any]] = []
    for chunk in chunks:
        item = dict(chunk)
        item["content"] = str(chunk.get("original_content") or chunk.get("content") or "")
        source.append(item)
    return pack_context(
        source,
        max_total_chars=limits["max_total_chars"],
        max_chunk_chars=limits["max_chunk_chars"],
        max_table_chars=limits["max_table_chars"],
        query=query,
        protect_tier_d=protect_tier_d,
    )
