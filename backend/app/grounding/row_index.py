"""Generic canonical score-row lookup from Tier A processed tables.

Synonym-aware, but not disease-specific: it indexes real corpus rows and
never invents a score. Query wording like "mất", "thiếu", "không có",
"một bên", or "1 bên" must resolve to the same corpus row when possible.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.paths import ROOT

PROCESSED = ROOT / "data" / "processed"
EXPECTED_SOURCE_TIER = "A"


def _fold(text: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKD", str(text).lower())
        if not unicodedata.combining(char)
    )


def _numbers(text: str) -> set[str]:
    """Numeric/vision-ratio signature with leading + or - kept."""
    source = re.sub(r"([+-])\s+(\d)", r"\1\2", str(text))
    out: set[str] = set()
    for match in re.finditer(
        r"\d+(?:[.,]\d+)?(?:/\d+(?:[.,]\d+)?)?", source
    ):
        value = match.group().replace(",", ".")
        start = match.start()
        if start > 0 and source[start - 1] in "+-":
            sign = source[start - 1]
            # A hyphen next to a slash-ratio is a range separator, not a sign.
            if not (sign == "-" and "/" in value):
                value = sign + value
        out.add(value)
    return out


def display_condition(condition: str) -> str:
    """Make an OCR row label human-readable without changing its numbers."""
    from app.ingestion.vietnamese_corrector import correct

    text = correct(str(condition).strip().lstrip("-")).strip()
    replacements = (
        (r"viễn\s+thịi\s+tù", "viễn thị từ"),
        (r"cận\s+thịi\s+tù", "cận thị từ"),
        (r"cân\s+thi\s+tù", "cận thị từ"),
        (r"thịi", "thị"),
        (r"tù\b", "từ"),
        (r"đên", "đến"),
        (r"dui", "dưới"),
        (r"tr\s+lên", "trở lên"),
    )
    for pattern, replacement in replacements:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text.strip()


def _has_numeric_match(row_text: str, query_text: str) -> bool:
    row_numbers = _numbers(row_text)
    query_numbers = _numbers(query_text)
    return len(row_numbers) >= 2 and row_numbers == query_numbers


def _normalize_label(text: str) -> str:
    """Fold a corpus row label but do not reinterpret legitimate words."""
    folded = _fold(text)
    # Mirror normalize_query's synonym folding so rows containing these words
    # stay reachable by queries phrased with them. The folding used to be
    # asymmetric (query side: khong/mat/mot folded; row side: only thiu),
    # which made rows like "Khong anh huong den thi luc" unreachable - and
    # worse, let a sibling row WITHOUT the word win with a different score
    # (measured by the coverage map: value 2 answered as 4). Same order as
    # normalize_query so both sides land on the same tokens.
    folded = re.sub(r"\bkhong co\b", "thieu", folded)
    folded = re.sub(r"\bmat\b", "thieu", folded)
    folded = re.sub(r"\bthiu\b", "thieu", folded)
    folded = re.sub(r"\bmot\b", "1", folded)
    folded = re.sub(r"\bkhong\b", "thieu", folded)
    return folded


def normalize_query(query: str) -> str:
    """Fold diacritics and normalize common Vietnamese medical synonyms."""
    text = " ".join(str(query).lower().split())
    folded = _fold(text)
    replacements = (
        (r"\bkhong co\b", "thieu"),
        (r"\bmat\b", "thieu"),
        (r"\bthiu\b", "thieu"),
        (r"\bmot\b", "1"),
        (r"\bkhong\b", "thieu"),
        (r"\bthieu\b", "thieu"),
    )
    for pattern, replacement in replacements:
        folded = re.sub(pattern, replacement, folded)
    return folded


@lru_cache(maxsize=1)
def _rows() -> list[dict[str, Any]]:
    from app.ingestion.table_structure import extract_score_rows

    rows: list[dict[str, Any]] = []
    for path in sorted(PROCESSED.glob("*.json")):
        doc_id = path.stem
        document = _load_json(path)
        for node in document.get("nodes", []):
            if node.get("level") != "TABLE":
                continue
            meta = node.get("metadata") or {}
            if str(meta.get("source_tier", "")).upper() != EXPECTED_SOURCE_TIER:
                continue
            page = int(node.get("page_number") or 0)
            for condition, value in extract_score_rows(str(node.get("content", ""))):
                normalized = _normalize_label(condition).strip(" -")
                tokens = [
            token.strip(",.-") for token in normalized.split()
            if token.strip(",.-")
        ]
                if len(normalized) < 6 or len(tokens) < 2:
                    continue
                rows.append({
                    "condition": condition,
                    "normalized": normalized,
                    "value": float(value),
                    "document_id": doc_id,
                    "page": page,
                    "source_tier": EXPECTED_SOURCE_TIER,
                })
    return rows


def _load_json(path: Path) -> dict[str, Any]:
    import json

    return json.loads(path.read_text(encoding="utf-8"))


_ARTIFACT_CHARS = " \t\r\n+-\u00a0\u2002\u2003\u200b.,;:!?\"'`^~"


def _is_signal_token(token: str) -> bool:
    """True when a folded label token can actually discriminate a row.

    Table cells carry OCR artifacts - lone '+', a leading ' E', stray single
    letters, range symbols - that never appear in clean user wording. The
    subset check used to require them, so a clean query missed its own row
    (measured 2026-12-26 by the multi-turn probe: the clean phrasing of a
    maxillofacial-tumor row whose label starts with an ' E' artifact fell to
    the LLM, while the artifact-carrying phrasing matched). A token carries
    signal when its artifact-free core has at least 2 characters or is a
    digit; digits stay because numeric bands discriminate rows.
    """
    core = token.strip(_ARTIFACT_CHARS)
    return len(core) >= 2 or core.isdigit()


_FRAGMENT_PREFIXES = ("+", "•", "*")


def _is_fragment_row(row: dict[str, Any]) -> bool:
    """Table continuation cells ('+ Đã điều trị ổn định', '+ Hoàn toàn', ...).

    A fragment label only means something under its parent disease row, so a
    standalone query must not be answered from it - measured 2026-12-26: the
    legal question 'Văn bản hợp nhất 88 thay thế HOÀN TOÀN Thông tư 105 phải
    không?' subset-matched the fragment '+ Hoàn toàn' once the artifact-token
    filter removed its '+' blocker, and the frozen gate caught the wrong
    score answer (AC-44). The coverage map already classifies these rows as
    fragments; this enforces the same boundary in the matcher. The exact
    substring branch is untouched, so artifact-carrying probes (which contain
    the '+' itself) still resolve.
    """
    return str(row.get("condition") or "").lstrip().startswith(_FRAGMENT_PREFIXES)


def _match(row: dict[str, Any], normalized_query: str) -> bool:
    if _has_numeric_match(row["condition"], normalized_query):
        return True
    query_tokens = set(normalized_query.split())
    row_variants = {row["normalized"]}

    # Expand row wording toward natural user wording, not the reverse.
    row_variants.update({
        row["normalized"].replace("thieu", "mat"),
        row["normalized"].replace("thieu", "khong co"),
        row["normalized"].replace("1", "mot"),
    })
    if any(variant in normalized_query for variant in row_variants):
        return True

    if _is_fragment_row(row):
        # Continuation cells never answer a standalone query via token subset.
        return False

    row_tokens = {
        token for token in row["normalized"].split()
        if token not in {"va", "hoac"} and _is_signal_token(token)
    }
    return len(row_tokens) >= 2 and row_tokens.issubset(query_tokens)


def find_canonical_row(query: str) -> dict[str, Any] | None:
    normalized = normalize_query(query)
    rows = _rows()
    exact = [row for row in rows if row["normalized"] in normalized]
    if exact:
        # A query naming a specific row also contains the shorter labels of
        # its parents/siblings ("block nhi that do II" contains the label of
        # the grade-I row), and first-match used to answer with the SHORTER
        # row's score - confidently wrong (measured by the coverage map:
        # grade II answered 4 instead of 5; a cured-valve continuation row
        # answered 3 instead of 2). Most specific (longest) label wins.
        return max(exact, key=lambda row: len(row["normalized"]))
    matched = [row for row in rows if _match(row, normalized)]
    if not matched:
        return None
    # Token-subset matches: prefer the row carrying the most content, same
    # specificity principle as the exact branch.
    return max(matched, key=lambda row: len(row["normalized"].split()))
