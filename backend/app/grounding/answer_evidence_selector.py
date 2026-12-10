"""Select cited evidence and scope retrieval candidates deterministically.

Pure helpers only: no model calls, no Qdrant access, no data mutation. The
functions never invent a document, page, or score; they only reorder or keep
chunks that retrieval already returned.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

DOCUMENT_ALIASES = {
    "thông_tư_105": (
        "thong tu 105",
        "tt105",
        "tt 105",
        "thong tu 105/2023/tt-bqp",
    ),
    "thông_tư_106": (
        "thong tu 106",
        "tt106",
        "tt 106",
        "thong tu 106/2025/tt-bqp",
    ),
    "thông_tư_88": (
        "thong tu 88",
        "tt88",
        "tt 88",
        "vbhn 88",
        "vbhn88",
        "van ban hop nhat 88",
    ),
    "thông_tư_68": (
        "thong tu 68",
        "tt68",
        "tt 68",
    ),
    "hướng_dẫn_cục_quân_y": (
        "huong dan cuc quân y",
        "huong dan cuc quan y",
        "hướng dẫn cục quân y",
    ),
}

TABLE_INTENT_TOKENS = (
    "bang",
    "phu luc",
    "trang nao",
    "may diem",
    "bao nhieu diem",
    "muc may",
    "can thi",
    "vien thi",
    "loan thi",
    "bmi",
)

PAGE_PATTERN = re.compile(r"trang\s*(\d+)", re.IGNORECASE)


def fold_text(text: Any) -> str:
    """Lowercase, strip Vietnamese diacritics, and collapse whitespace."""

    normalized = unicodedata.normalize("NFKD", str(text or "").lower())
    no_marks = "".join(
        char for char in normalized if not unicodedata.combining(char)
    )
    return re.sub(r"\s+", " ", no_marks).strip()


def _chunk_document_id(chunk: dict[str, Any]) -> str:
    return str(chunk.get("document_id") or "").strip().lower()


def _chunk_key(chunk: dict[str, Any], index: int) -> str:
    return str(chunk.get("id") or f"index-{index}")


def _chunk_pages(chunk: dict[str, Any]) -> list[int]:
    raw = chunk.get("page_numbers")
    pages: list[int] = []
    if isinstance(raw, (list, tuple)):
        pages.extend(int(value) for value in raw if str(value).isdigit())
    page_number = chunk.get("page_number")
    if str(page_number).isdigit() and int(page_number) not in pages:
        pages.append(int(page_number))
    if not pages:
        match = re.search(r"Trang\s+(\d+)", str(chunk.get("breadcrumb") or ""))
        if match:
            pages.append(int(match.group(1)))
    return pages


def _is_authoritative(chunk: dict[str, Any]) -> bool:
    return str(chunk.get("source_tier") or "").upper() in {"A", "B"}


def _documents_from_text(text: Any) -> set[str]:
    folded = fold_text(text)
    return {
        document_id
        for document_id, aliases in DOCUMENT_ALIASES.items()
        if any(alias in folded for alias in aliases)
    }


def _cited_pages(answer: Any) -> set[int]:
    folded = fold_text(answer)
    return {int(value) for value in PAGE_PATTERN.findall(folded)}


def has_table_intent(query: str) -> bool:
    """Read-only duplicate of the deterministic pre-LLM intent check."""

    folded = fold_text(query)
    return any(token in folded for token in TABLE_INTENT_TOKENS)


def select_cited_evidence(
    answer: str, chunks: list[dict[str, Any]], limit: int = 3
) -> list[dict[str, Any]]:
    """Keep chunks whose document and page are cited in the answer.

    VBHN 88 and Thông tư 88 are folded to the same document id so a model that
    writes one alias cannot silently drop the chunk that used the other name.
    """

    documents = _documents_from_text(answer)
    pages = _cited_pages(answer)
    scored: list[tuple[int, int, dict[str, Any]]] = []
    for index, chunk in enumerate(chunks):
        if _chunk_document_id(chunk) not in documents:
            continue
        chunk_pages = _chunk_pages(chunk)
        if pages and not any(page in pages for page in chunk_pages):
            continue
        authority = 0 if _is_authoritative(chunk) else 1
        scored.append((authority, index, chunk))
    scored.sort(key=lambda item: (item[0], item[1]))
    return [chunk for _, _, chunk in scored[:limit]]


def apply_document_page_guard(
    query: str, candidates: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Scope candidates to documents explicitly named in the query.

    Table/medical questions often retrieve a superseded sibling document with
    more lexical overlap. This guard reorders existing candidates; it never
    removes a chunk that has no document filter, and never adds a new chunk.
    """

    if not candidates or not has_table_intent(query):
        return list(candidates)

    documents = _documents_from_text(query)
    if not documents:
        return list(candidates)

    scoped = [
        chunk for chunk in candidates if _chunk_document_id(chunk) in documents
    ]
    if not scoped:
        return list(candidates)

    scoped_keys = {_chunk_key(chunk, index) for index, chunk in enumerate(scoped)}
    rest = [
        chunk
        for index, chunk in enumerate(candidates)
        if _chunk_key(chunk, index) not in scoped_keys
    ]
    return scoped + rest


def apply_page_anchor_guard(
    query: str, candidates: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Anchor candidates to the earliest page of the document when the query asks for a page.

    Queries like "trang nao" or "muc diem toi da" often retrieve a later page of the same
    document. This guard reorders candidates so the earliest page of the matching document
    comes first; it never adds or removes chunks.
    """

    if not candidates:
        return list(candidates)

    folded = fold_text(query)
    if "trang" not in folded and "muc diem" not in folded and "bang phu luc" not in folded:
        return list(candidates)

    groups: dict[str, list[dict[str, Any]]] = {}
    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        groups.setdefault(doc_id, []).append(chunk)

    anchored: list[dict[str, Any]] = []
    rest: list[dict[str, Any]] = []
    for _doc_id, chunks in groups.items():
        pages = [p for chunk in chunks for p in _chunk_pages(chunk)]
        valid_pages = [p for p in pages if p > 0]
        if not valid_pages:
            rest.extend(chunks)
            continue
        earliest_page = min(valid_pages)
        for chunk in chunks:
            chunk_pages = _chunk_pages(chunk)
            if earliest_page in chunk_pages:
                anchored.append(chunk)
            else:
                rest.append(chunk)

    return anchored + rest
