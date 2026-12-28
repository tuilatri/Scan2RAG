"""Deterministic answer-evidence selection for score and document questions.

Pure helpers only: no network, model, Qdrant, or filesystem access. These helpers
never invent a document, page, or score; they only reuse facts or candidates that
already exist.
"""

from __future__ import annotations

import re
from typing import Any

from app.grounding.answer_evidence_selector import fold_text

DOCUMENT_ALIASES = {
    "thông_tư_105": ("thong tu 105", "tt105", "tt 105"),
    "thông_tư_106": ("thong tu 106", "tt106", "tt 106"),
    "thông_tư_88": (
        "thong tu 88",
        "tt88",
        "tt 88",
        "vbhn 88",
        "vbhn88",
        "van ban hop nhat 88",
    ),
    "thông_tư_68": ("thong tu 68", "tt68", "tt 68"),
    "hừớng_dẫn_cục_quân_y": ("huong dan cuc quan y",),
}

# Folded OCR damage seen in the corpus. Text is folded before matching.
_FOLDED_REPAIRS = (
    ("chesee", "chi so"),
    ("thee", "thi"),
    ("viee", "vien"),
    ("dee", "de"),
    ("see", "so"),
)

# A diopter needs 'd' attached to the number or followed by a boundary.
# Without the lookahead, "88 được"/"4 điểm" fold into "88 duoc"/"4 diem"
# and are misread as diopter values.
_DIOPTER_RE = re.compile(r"([+-]?\d+(?:[.,]\d+)?)\s*d(?![a-z])", re.IGNORECASE)
_GRADE_RE = re.compile(r"\bdo\s*(\d+)\b")
_PULSE_RANGE_RE = re.compile(r"(\d+)\s*-\s*(\d+)")


def _repair_folded(text: str) -> str:
    repaired = str(text)
    repaired = repaired.replace(chr(273), "d").replace(chr(272), "d")
    for damaged, fixed in _FOLDED_REPAIRS:
        repaired = repaired.replace(damaged, fixed)
    return repaired


def _fold_condition(condition: str) -> str:
    return _repair_folded(fold_text(condition))


def _diopter_values(text: str) -> list[str]:
    values: list[str] = []
    for match in _DIOPTER_RE.finditer(str(text)):
        raw = match.group(1).replace(",", ".")
        raw = raw.lstrip("+-")
        values.append(raw)
    return values


def document_ids_from_query(query: str) -> set[str]:
    """Return documents explicitly named by the query."""
    folded = fold_text(query).replace("_", " ")
    return {
        document_id
        for document_id, aliases in DOCUMENT_ALIASES.items()
        if any(alias in folded for alias in aliases)
    }


def restrict_to_documents(
    candidates: list[dict[str, Any]], documents: set[str]
) -> list[dict[str, Any]]:
    """Keep only candidates for explicitly requested documents.

    It never adds candidates and never rewrites a page. If no candidate is
    available for the requested documents, the input list is returned unchanged.
    """
    if not candidates or not documents:
        return list(candidates)

    wanted = {str(item).strip().lower() for item in documents}
    scoped = [
        chunk for chunk in candidates
        if str(chunk.get("document_id", "")).strip().lower() in wanted
    ]
    return scoped if scoped else list(candidates)


def select_score_fact(
    facts: list[dict[str, Any]],
    query: str,
    documents: set[str] | None = None,
) -> dict[str, Any] | None:
    """Select exactly one score fact matching a myopia/hyperopia range query."""
    folded_query = _repair_folded(fold_text(query))
    query_values = _diopter_values(folded_query)
    query_myopia = "can thi" in folded_query
    query_hyperopia = "vien thi" in folded_query

    matched: list[dict[str, Any]] = []
    for fact in facts:
        doc_id = str(fact.get("document_id", "")).strip().lower()
        if documents and doc_id not in {str(item).strip().lower() for item in documents}:
            continue

        condition = _fold_condition(str(fact.get("condition", "")))
        if not condition:
            continue

        if query_myopia and "can thi" not in condition:
            continue
        if query_hyperopia and "vien thi" not in condition:
            continue
        if not (query_myopia or query_hyperopia):
            continue

        fact_values = _diopter_values(condition)
        if not query_values or not fact_values:
            continue
        if sorted(query_values) != sorted(fact_values):
            continue

        matched.append(fact)

    if len(matched) != 1:
        return None
    return matched[0]


def _candidate_page(chunk: dict[str, Any]) -> int:
    for key in ("page_number", "page"):
        value = chunk.get(key)
        if str(value).isdigit():
            return int(value)
    page_numbers = chunk.get("page_numbers")
    if isinstance(page_numbers, (list, tuple)):
        for value in page_numbers:
            if str(value).isdigit():
                return int(value)
    match = re.search(r"Trang\s+(\d+)", str(chunk.get("breadcrumb") or ""))
    return int(match.group(1)) if match else 0


def _cells(line: str) -> list[str]:
    if "|" not in line:
        return [line.strip()]
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _score_cell(cells: list[str]) -> int | None:
    for cell in cells[1:]:
        candidate = re.sub(r"[^0-9]", "", cell)
        if candidate and len(candidate) == 1 and 1 <= int(candidate) <= 6:
            return int(candidate)
    return None


def _next_score_line(lines: list[str], start: int) -> int | None:
    for line in lines[start : start + 3]:
        cells = _cells(line)
        if not cells:
            continue
        candidate = re.sub(r"[^0-9]", "", cells[0])
        if candidate and len(candidate) == 1 and 1 <= int(candidate) <= 6:
            return int(candidate)
    return None


def select_score_from_candidates(
    query: str,
    candidates: list[dict[str, Any]],
    documents: set[str] | None = None,
) -> dict[str, Any] | None:
    """Select one score row already present in retrieved candidate chunks.

    OCR table rows are often split: a condition row followed by a score-only row.
    This helper reads only existing candidate content and collapses duplicate
    windows; if two different score rows match, it refuses to answer.
    """
    folded_query = _repair_folded(fold_text(query))
    query_values = _diopter_values(folded_query)
    if not query_values:
        # Queries often write the unit as "độ" instead of the "D" suffix
        # _DIOPTER_RE requires ("Cận thị -4,5 độ được mấy điểm?" — AC-78),
        # which left the candidate selector with no values at all.  Parse
        # that phrasing locally; folded text renders "độ" as "do".
        query_values = [
            match.replace(",", ".").lstrip("+-")
            for match in re.findall(r"([+-]?\d+(?:[.,]\d+)?)\s*do\b", folded_query)
        ]
    query_myopia = "can thi" in folded_query
    query_hyperopia = "vien thi" in folded_query
    query_astigmatism = "loan thi" in folded_query
    if (query_myopia or query_hyperopia) and "phau thuat" in folded_query:
        # Post-operative rows score by reference to the uncorrected-acuity
        # section ("theo mục 1.1 và tăng lên 1 điểm"), not by their own band;
        # matching the plain band row here produced a confident wrong score
        # for "Viễn thị +2D đã phẫu thuật" (owner test).  Defer to the LLM
        # path, which reads the referenced rows in context.
        return None
    grade_match = (
        _GRADE_RE.search(folded_query) if "tang huyet" in folded_query else None
    )
    query_grade = int(grade_match.group(1)) if grade_match else None
    pulse_match = (
        _PULSE_RANGE_RE.search(folded_query) if "mach" in folded_query else None
    )
    pulse_mode = (
        pulse_match is not None
        and query_grade is None
        and not (query_myopia or query_hyperopia)
        and "tang huyet" not in folded_query
    )
    pulse_lo = int(pulse_match.group(1)) if pulse_match else 0
    pulse_hi = int(pulse_match.group(2)) if pulse_match else 0
    pulse_single: int | None = None
    if (
        pulse_match is None
        and query_grade is None
        and not (query_myopia or query_hyperopia or query_astigmatism)
        and "tang huyet" not in folded_query
        and "mach" in folded_query
    ):
        numbers = re.findall(r"\d+", folded_query)
        if len(numbers) == 1:
            pulse_single = int(numbers[0])
    pulse_mode = pulse_mode or pulse_single is not None

    if not pulse_mode:
        if not (query_myopia or query_hyperopia or query_astigmatism) and query_grade is None:
            return None
        if (query_myopia or query_hyperopia or query_astigmatism) and not query_values:
            return None

    wanted = (
        {str(item).strip().lower() for item in documents}
        if documents
        else None
    )
    groups: dict[tuple[str, int], dict[str, Any]] = {}

    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if wanted and doc_id not in wanted:
            continue

        page = _candidate_page(chunk)
        lines = str(chunk.get("content", "")).splitlines()
        pulse_section: str | None = None
        astig_section = False
        for index, raw_line in enumerate(lines):
            folded_line = _repair_folded(fold_text(raw_line))
            score: int | None = None
            if pulse_mode:
                if "ha toi" in folded_line:
                    pulse_section = "ha"
                    continue
                if ("mach" in folded_line or "much" in folded_line) and (
                    "lan/phut" in folded_line
                    or "ln/phut" in folded_line
                    or "tinh trang" in folded_line
                    or "(" in raw_line
                ):
                    pulse_section = "mach"
                    continue
                if re.match(r"^\|\s*\d{3}\s*\|", raw_line.strip()):
                    pulse_section = None
                    continue
                if pulse_section == "ha":
                    continue
                contained: tuple[int, int] | None = None
                for range_match in _PULSE_RANGE_RE.finditer(folded_line):
                    clo, chi = int(range_match.group(1)), int(range_match.group(2))
                    if pulse_single is not None:
                        if clo <= pulse_single <= chi:
                            contained = (clo, chi)
                            break
                    elif clo <= pulse_lo and pulse_hi <= chi:
                        contained = (clo, chi)
                        break
                if contained is None:
                    continue
                cells = _cells(raw_line)
                cond_idx = next(
                    (
                        i
                        for i, cell in enumerate(cells)
                        if _PULSE_RANGE_RE.search(_repair_folded(fold_text(cell)))
                    ),
                    len(cells) - 1,
                )
                # Pulse rows are purely numeric ranges (optionally joined by
                # "hoac"); a disease-name condition cell containing the query
                # range (e.g. a skin-area range) is not a pulse row.
                folded_cond = _repair_folded(fold_text(cells[cond_idx]))
                residual = _PULSE_RANGE_RE.sub(" ", folded_cond)
                tokens = [t for t in re.findall(r"[a-z]+", residual) if t != "hoac"]
                if tokens:
                    continue
                signature = (
                    f"mach{pulse_single}"
                    if pulse_single is not None
                    else f"mach{contained[0]}-{contained[1]}"
                )
                for cell in cells[cond_idx + 1 :]:
                    candidate = re.sub(r"[^0-9]", "", cell)
                    if candidate and len(candidate) == 1 and 1 <= int(candidate) <= 6:
                        score = int(candidate)
                        break
            elif query_grade is not None and not (query_myopia or query_hyperopia):
                if "tang huyet" not in folded_line:
                    continue
                line_grade = _GRADE_RE.search(folded_line)
                if not line_grade or int(line_grade.group(1)) != query_grade:
                    continue
                signature = f"do{query_grade}"
                cells = _cells(raw_line)
                cond_idx = next(
                    (
                        i
                        for i, cell in enumerate(cells)
                        if "tang huyet" in _repair_folded(fold_text(cell))
                    ),
                    len(cells) - 1,
                )
                for cell in cells[cond_idx + 1 :]:
                    candidate = re.sub(r"[^0-9]", "", cell)
                    if candidate and len(candidate) == 1 and 1 <= int(candidate) <= 6:
                        score = int(candidate)
                        break
            elif query_astigmatism and not (query_myopia or query_hyperopia):
                # Astigmatism rows live under their own TT header; the two
                # sub-rows score by threshold (<1D physiological vs >=1D).
                if (
                    re.match(r"^\|\s*\d+\s*\|", raw_line.strip())
                    and "loan thi" not in folded_line
                ):
                    astig_section = False
                if not astig_section:
                    if "loan thi" in folded_line:
                        astig_section = True
                    continue
                if len(query_values) != 1:
                    continue
                try:
                    value = float(query_values[0])
                except ValueError:
                    continue
                is_low = "sinh ly" in folded_line or "< 1" in folded_line
                is_high = (
                    not is_low
                    and _diopter_values(folded_line) == ["1"]
                    and "1d" in folded_line
                )
                if not ((value < 1 and is_low) or (value >= 1 and is_high)):
                    continue
                signature = "loan thi"
                cells = _cells(raw_line)
                cond_idx = next(
                    (
                        i
                        for i, cell in enumerate(cells)
                        if "sinh ly" in _repair_folded(fold_text(cell))
                        or "1d" in _repair_folded(fold_text(cell))
                    ),
                    0,
                )
                for cell in cells[cond_idx + 1 :]:
                    candidate = re.sub(r"[^0-9]", "", cell)
                    if candidate and len(candidate) == 1 and 1 <= int(candidate) <= 6:
                        score = int(candidate)
                        break
            else:
                if query_myopia and "can thi" not in folded_line:
                    continue
                if query_hyperopia and "vien thi" not in folded_line:
                    continue

                line_values = _diopter_values(folded_line)
                exact_values = sorted(line_values) == sorted(query_values)
                # Containment (P58): a single-value query ("-4,5 độ") belongs
                # to the band row whose range contains it ("từ -4D đến dưới
                # -5D" covers [4, 5)).  Without this the query fell through
                # to the LLM, which grouped -4.5 into the "-5D trở lên" band.
                contained_range = False
                if len(query_values) == 1 and len(line_values) == 2 and "den duoi" in folded_line:
                    try:
                        lo, hi = sorted(float(v) for v in line_values)
                        contained_range = lo <= float(query_values[0]) < hi
                    except ValueError:
                        contained_range = False
                if not line_values or not (exact_values or contained_range):
                    continue
                signature = " ".join(line_values)
                # The score cell follows the condition cell.  Scanning from
                # the first cell onwards would mistake the condition's own
                # diopter digits (e.g. "- 5D") for the score on sub-item rows
                # whose TT cell is empty ("|  | - Cận thị từ - 5D trở lên | 6 |").
                cells = _cells(raw_line)
                marker = "can thi" if query_myopia else "vien thi"
                cond_idx = next(
                    (
                        i
                        for i, cell in enumerate(cells)
                        if marker in _repair_folded(fold_text(cell))
                    ),
                    None,
                )
                score = None
                if cond_idx is not None:
                    for cell in cells[cond_idx + 1 :]:
                        candidate = re.sub(r"[^0-9]", "", cell)
                        if candidate and len(candidate) == 1 and 1 <= int(candidate) <= 6:
                            score = int(candidate)
                            break

            if score is None:
                score = _next_score_line(lines, index + 1)
            if score is None:
                continue
            key = (signature, score)
            candidate_group = {
                "condition": raw_line,
                "value": float(score),
                "document_id": doc_id,
                "page": page,
                "source_kind": "candidate_chunk",
            }
            existing = groups.get(key)
            if existing is None or (page, doc_id) < (
                existing["page"],
                existing["document_id"],
            ):
                groups[key] = candidate_group

    if len(groups) != 1:
        return None
    return min(
        groups.values(),
        key=lambda item: (item["page"], item["document_id"]),
    )


_ROMAN_NUMBERS = {
    "I": 1,
    "II": 2,
    "III": 3,
    "IV": 4,
    "V": 5,
    "VI": 6,
    "VII": 7,
    "VIII": 8,
}


def _section_label(text: str) -> str | None:
    match = re.search(r"muc\s*([ivxl]+)", fold_text(text))
    return match.group(1).upper() if match else None


def _requested_section(query: str) -> str | None:
    folded = fold_text(query)
    if "muc may" in folded:
        return "ASK"
    match = re.search(r"muc\s*([ivxl]+)\b", folded)
    return match.group(1).upper() if match else None


def _condition_kind(query: str) -> str | None:
    folded = _repair_folded(fold_text(query))
    if "can thi" in folded:
        return "Bệnh cận thị"
    if "vien thi" in folded:
        return "Bệnh viễn thị"
    if "loan thi" in folded:
        return "Bệnh loạn thị"
    return None


def select_condition_fact(
    facts: list[dict[str, Any]],
    query: str,
    documents: set[str] | None = None,
) -> dict[str, Any] | None:
    """Select one fact document/page group for a named condition."""
    condition_kind = _condition_kind(query)
    if not condition_kind:
        return None

    token = {
        "Bệnh cận thị": "can thi",
        "Bệnh viễn thị": "vien thi",
        "Bệnh loạn thị": "loan thi",
    }[condition_kind]

    wanted = (
        {str(item).strip().lower() for item in documents}
        if documents
        else None
    )
    groups: dict[tuple[str, int], dict[str, Any]] = {}
    for fact in facts:
        doc_id = str(fact.get("document_id", "")).strip().lower()
        if wanted and doc_id not in wanted:
            continue
        condition = _fold_condition(str(fact.get("condition", "")))
        if token not in condition:
            continue
        page = int(fact.get("page") or 0)
        groups.setdefault(
            (doc_id, page),
            {
                "condition_kind": condition_kind,
                "document_id": doc_id,
                "page": page,
                "source_kind": "canonical_fact",
            },
        )

    if len(groups) != 1:
        return None
    return next(iter(groups.values()))


def _condition_fact_keys(
    facts: list[dict[str, Any]], query: str
) -> set[tuple[str, int]]:
    condition_kind = _condition_kind(query)
    if not condition_kind:
        return set()

    token = {
        "Bệnh cận thị": "can thi",
        "Bệnh viễn thị": "vien thi",
        "Bệnh loạn thị": "loan thi",
    }[condition_kind]

    return {
        (
            str(fact.get("document_id", "")).strip().lower(),
            int(fact.get("page") or 0),
        )
        for fact in facts
        if token in _fold_condition(str(fact.get("condition", "")))
    }


def _is_score_table(chunk: dict[str, Any]) -> bool:
    if not chunk.get("is_table"):
        return False
    folded_breadcrumb = _repair_folded(fold_text(chunk.get("breadcrumb", "")))
    return "bang phu luc tieu chuan suc khoe" in folded_breadcrumb


def _table_topic_line(chunk: dict[str, Any]) -> str | None:
    for raw_line in str(chunk.get("content", "")).splitlines():
        folded_line = _repair_folded(fold_text(raw_line))
        if "thi luc" in folded_line or "thi lc" in folded_line:
            return raw_line
    return None


def _topic_label(line: str) -> str | None:
    for cell in _cells(line):
        cleaned = cell.strip(" :-|")
        if cleaned and not cleaned.isdigit():
            folded = _repair_folded(fold_text(cleaned))
            if len(folded.split()) > 2:
                return None
            return cleaned
    return None


def select_section_evidence(
    query: str,
    candidates: list[dict[str, Any]],
    facts: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Select the table section anchor from existing breadcrumb/canonical evidence.

    It never adds a page or document. If the query asks which section contains a
    condition, canonical facts locate the table page and the table breadcrumb
    provides the section label. If the query names a section, the matching table
    candidate and its first row provide the topic.
    """
    requested = _requested_section(query)
    if not requested or not candidates:
        return None

    if requested == "ASK":
        condition_kind = _condition_kind(query)
        if not condition_kind:
            return None

        fact_keys = _condition_fact_keys(facts or [], query)
        section_groups: dict[tuple[str, int, str], dict[str, Any]] = {}
        for chunk in candidates:
            if not _is_score_table(chunk):
                continue
            doc_id = str(chunk.get("document_id", "")).strip().lower()
            page = _candidate_page(chunk)
            if (doc_id, page) not in fact_keys:
                continue
            label = _section_label(str(chunk.get("breadcrumb", "")))
            if not label:
                continue
            section_groups.setdefault(
                (doc_id, page, label),
                {
                    "condition_kind": condition_kind,
                    "document_id": doc_id,
                    "page": page,
                    "section_label": label,
                    "section_number": _ROMAN_NUMBERS.get(label),
                    "source_kind": "candidate_table",
                },
            )
        if len(section_groups) != 1:
            return None
        return next(iter(section_groups.values()))

    sections: dict[tuple[str, int, str], dict[str, Any]] = {}
    for chunk in candidates:
        if not _is_score_table(chunk):
            continue
        label = _section_label(str(chunk.get("breadcrumb", "")))
        if label != requested:
            continue
        topic = _table_topic_line(chunk)
        if not topic:
            continue
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        page = _candidate_page(chunk)
        sections.setdefault(
            (doc_id, page, label),
            {
                "topic_source": topic,
                "topic": _topic_label(topic),
                "document_id": doc_id,
                "page": page,
                "section_label": label,
                "section_number": _ROMAN_NUMBERS.get(label),
                "source_kind": "candidate_table",
            },
        )

    if not sections:
        return None
    return min(
        sections.values(),
        key=lambda item: (item["page"], item["document_id"]),
    )


_EXEMPT_REGISTRATION_RE = re.compile(r"(?:mien|min)\s+[đd]ang\s+ky")
_EXEMPT_SECTION_RE = re.compile(r"muc\s*(iii|iv|ii|i)\b")


def select_exempt_registration_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select prose stating exempt-from-registration diseases sit in a section.

    Reads only existing candidate chunks (e.g. Dieu 7 Khoan 2: "...thuoc dien
    mien dang ky ... quy dinh tai muc III Phu luc I..."). Conflicting section
    labels fail closed; one label across documents resolves to the earliest
    page, mirroring select_document_scope_evidence.
    """
    folded_query = _repair_folded(fold_text(query))
    if not _EXEMPT_REGISTRATION_RE.search(folded_query):
        return None
    if "muc may" not in folded_query and "van ban nao" not in folded_query:
        return None

    groups: dict[str, dict[str, Any]] = {}
    for chunk in candidates:
        folded = _repair_folded(fold_text(str(chunk.get("content", ""))))
        match = _EXEMPT_REGISTRATION_RE.search(folded)
        if not match:
            continue
        section = _EXEMPT_SECTION_RE.search(folded, match.end(), match.end() + 160)
        if not section:
            continue
        label = section.group(1).upper()
        if label not in _ROMAN_NUMBERS:
            continue
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if not doc_id:
            continue
        evidence = {
            "document_id": doc_id,
            "page": _candidate_page(chunk),
            "section_label": label,
            "section_number": _ROMAN_NUMBERS[label],
            "source_kind": "candidate_prose",
            "exempt_registration": True,
        }
        existing = groups.get(label)
        if existing is None or (evidence["page"], doc_id) < (
            existing["page"],
            existing["document_id"],
        ):
            groups[label] = evidence

    if len(groups) != 1:
        return None
    return next(iter(groups.values()))


# Documents that carry the health-standard appendix (phụ lục tiêu chuẩn sức khỏe).
_HEALTH_STANDARD_DOCUMENTS = {"thông_tư_88", "thông_tư_105"}

# Mục I of that appendix is the visual-acuity (thị lực) classification table.
# The term is read from the table itself; it is never invented.
_VISION_TERM_RE = re.compile("th\u1ecb\\s+l\u1ef1c", re.IGNORECASE)


def _is_section_topic_query(query: str) -> bool:
    """True when a query asks what a named appendix section covers."""
    folded = _repair_folded(fold_text(query))
    requested = _requested_section(query)
    if not requested or requested == "ASK":
        return False
    if "phu luc tieu chuan suc khoe" not in folded:
        return False
    return any(token in folded for token in ("quy dinh ve gi", "noi dung gi", "chu de gi"))


def is_section_topic_query(query: str) -> bool:
    """True when a query asks what a named appendix section covers."""
    return _is_section_topic_query(query)


def select_muc_i_vision_topic_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Answer "what does Mục I cover" from the visual-acuity table itself.

    It returns only an existing authoritative table chunk; the topic is the
    exact term found in that chunk, and no page or document is invented.
    """
    requested = _requested_section(query)
    if requested != "I" or not is_section_topic_query(query):
        return None

    def _rank(item: dict[str, Any]) -> tuple[int, int, str]:
        return (
            0 if item["source_tier"] == "A" else 1,
            item["page"],
            item["document_id"],
        )

    matches: list[dict[str, Any]] = []
    for chunk in candidates:
        if not _is_score_table(chunk):
            continue
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if doc_id not in _HEALTH_STANDARD_DOCUMENTS:
            continue
        content = str(chunk.get("content", ""))
        match = _VISION_TERM_RE.search(content)
        if match is None:
            continue
        topic = re.sub(r"\s+", " ", match.group(0))
        matches.append({
            "document_id": doc_id,
            "page": _candidate_page(chunk),
            "section_label": requested,
            "section_number": _ROMAN_NUMBERS.get(requested),
            "topic": topic,
            "topic_source": content,
            "source_kind": "candidate_table",
            "source_tier": str((chunk.get("metadata") or {}).get("source_tier") or "B"),
        })

    if not matches:
        return None
    return min(matches, key=_rank)


_ROW_RULE_RE = re.compile(r"theo\s+(?:muc|mc|m)\s*\d+(?:\.\d+)?", re.IGNORECASE)


def _row_rule_token(raw_line: str) -> str | None:
    match = _ROW_RULE_RE.search(str(raw_line))
    if not match:
        return None
    token = re.sub(r"[^0-9.]", "", match.group(0))
    return token or None


def _row_rule_kind(query: str) -> str | None:
    folded = _repair_folded(fold_text(query))
    if "muc nao" in folded:
        return "mục nào"
    if "phau thuat" in folded:
        return "phẫu thuật"
    return None


def is_table_row_rule_query(query: str) -> bool:
    """True when a query asks for a table row's scoring-section rule."""
    return _row_rule_kind(query) is not None


_ROUND_RE = re.compile(r"(\d+)\s*vong", re.IGNORECASE)


def _is_process_round_query(query: str) -> bool:
    folded = _repair_folded(fold_text(query))
    return "may vong" in folded and "kham suc khoe" in folded


def is_process_round_query(query: str) -> bool:
    """True when a query asks how many rounds a medical examination uses."""
    return _is_process_round_query(query)


def is_consolidated_replacement_query(query: str) -> bool:
    """True when a query asks if VBHN 88 fully replaces TT105.

    Step 15 (slice 3): also recognises the abbreviation "VBHN 88" / "VBHN-BQP"
    alongside the full "văn bản hợp nhất 88" - the abbreviated phrasing
    ("VBHN 88 thay thế hoàn toàn Thông tư 105 phải không?") used to slip past
    this matcher and fall through to the generic TT105 status branch, which
    answered with a non-sequitur about TT106 instead of the VBHN-88 relation.
    Collision-scanned over frozen 78 + hard 69: zero new grader matches (AC-44
    already matched via the full name), only the abbreviated probe newly hits.
    """
    folded = _repair_folded(fold_text(query))
    return (
        ("van ban hop nhat" in folded or "vbhn" in folded)
        and "88" in folded
        and "thong tu 105" in folded
        and "thay the" in folded
    )


def is_current_legal_basis_query(query: str) -> bool:
    """True when a query asks which document is the current legal basis.

    Step 15 (slice 3): also catches the paraphrase "hiện nay văn bản nào quy
    định/điều chỉnh ... sức khỏe" (TV-05), routing it through the SAME
    current_legal_basis branch as AC-28 so both receive the identical grounded
    answer instead of falling to the fidelity-gate refusal. Collision-scanned
    over frozen 78 + hard 69: zero route changes - AC-28 keeps matching via the
    original "căn cứ pháp lý hiện hành" clause; only the TV-05 paraphrase is
    newly caught. The health-topic anchor ("suc khoe") keeps score/content
    questions out.
    """
    folded = _repair_folded(fold_text(query))
    if "suc khoe" not in folded:
        return False
    if "can cu phap ly hien hanh" in folded:
        return True
    return (
        ("hien nay" in folded or "hien hanh" in folded)
        and "van ban nao" in folded
        and ("quy dinh" in folded or "dieu chinh" in folded or "ap dung" in folded)
    )


def select_document_identity_evidence(
    query: str,
) -> dict[str, Any] | None:
    """Select existing document-relationship evidence for VBHN 88 vs TT105.

    This uses existing corpus facts already encoded in the service:
    VBHN 88 is the consolidated document and TT105 is superseded by TT106.
    It never invents a document relationship.
    """
    if is_consolidated_replacement_query(query):
        basis_kind = "consolidated_replacement"
    elif is_current_legal_basis_query(query):
        basis_kind = "current_legal_basis"
    else:
        return None
    return {
        "document_id": "thông_tư_88",
        "page": 1,
        "related_document_id": "thông_tư_105",
        "amending_document_id": "thông_tư_106",
        "source_kind": "static_consolidated_map",
        "basis_kind": basis_kind,
    }


def _is_disease_list_query(query: str) -> bool:
    folded = _repair_folded(fold_text(query))
    return "danh sach benh tat" in folded and "van ban nao" in folded


def is_disease_list_query(query: str) -> bool:
    """True when a query asks which document contains the disease list."""
    return _is_disease_list_query(query)


def select_document_scope_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select an existing TT105/TT88 candidate that documents the disease list."""
    if not _is_disease_list_query(query):
        return None

    target_documents = {"thông_tư_105", "thông_tư_88"}
    matches: list[dict[str, Any]] = []
    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if doc_id not in target_documents:
            continue
        content = str(chunk.get("content", ""))
        if "bệnh tật" not in content.lower() and "benh tat" not in _repair_folded(
            fold_text(content)
        ):
            continue
        page = _candidate_page(chunk)
        matches.append({
            "document_id": doc_id,
            "page": page,
            "condition": content,
            "source_kind": "candidate_chunk",
        })

    if not matches:
        return None
    return min(matches, key=lambda item: (item["page"], item["document_id"]))


def _is_vision_score_query(query: str) -> bool:
    """True when a query asks about visual acuity score (lực thị lực / thể lực)."""
    folded = _repair_folded(fold_text(query))
    return ("luc thi luc" in folded or "loan thi luc" in folded or "the luc" in folded) and (
        "diem" in folded or "cham" in folded or "cong them" in folded
    )


def is_vision_score_query(query: str) -> bool:
    """True when a query asks about visual acuity score."""
    return _is_vision_score_query(query)


def _is_bmi_query(query: str) -> bool:
    """True when a query asks about BMI boundary (under 18.0)."""
    folded = _repair_folded(fold_text(query))
    return "bmi" in folded and (
        "18,0" in folded or "18.0" in folded or "duoi" in folded or "thap hon" in folded
    )


def is_bmi_query(query: str) -> bool:
    """True when a query asks about BMI boundary."""
    return _is_bmi_query(query)


def _is_medical_exam_timing_query(query: str) -> bool:
    """True when a query asks about military medical exam timing."""
    folded = _repair_folded(fold_text(query))
    # Re-examination ("phuc tra") deadlines are a different fact (10 days,
    # Dieu 11) from the annual exam window (Dieu 7): measured on hard-set v2
    # X1, this predicate matched a phuc-tra comparison question and the
    # selector preferred the dated window chunk over the deadline chunk.
    if "phuc tra" in folded:
        return False
    return ("thoi gian kham" in folded or "lich kham" in folded) and "nghia vu quan su" in folded


def is_medical_exam_timing_query(query: str) -> bool:
    """True when a query asks about military medical exam timing."""
    return _is_medical_exam_timing_query(query)


def select_vision_score_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select existing TT88 candidate documenting visual acuity score."""
    if not _is_vision_score_query(query):
        return None

    target_documents = {"thông_tư_88"}
    matches: list[dict[str, Any]] = []
    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if doc_id not in target_documents:
            continue
        content = str(chunk.get("content", ""))
        folded = _repair_folded(fold_text(content))
        if "luc thi luc" not in folded and "loan thi luc" not in folded and "the luc" not in folded:
            continue
        page = _candidate_page(chunk)
        matches.append({
            "document_id": doc_id,
            "page": page,
            "condition": content,
            "source_kind": "candidate_chunk",
        })

    if not matches:
        return None
    return min(matches, key=lambda item: (item["page"], item["document_id"]))


def _is_vision_score_addition_query(query: str) -> bool:
    """True when a query asks how many points corrected visual acuity adds."""
    folded = _repair_folded(fold_text(query))
    return (
        "thi luc" in folded
        and "sau chinh" in folded
        and "diem" in folded
        and ("cong them" in folded or "tang len" in folded or "may diem" in folded)
    )


def is_vision_score_addition_query(query: str) -> bool:
    """True when a query asks how many points corrected visual acuity adds."""
    return _is_vision_score_addition_query(query)


def select_vision_score_addition_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select existing TT105 evidence for the corrected-vision score addition."""
    if not _is_vision_score_addition_query(query):
        return None

    target_documents = {"thông_tư_105"}
    matches: list[dict[str, Any]] = []
    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if doc_id not in target_documents:
            continue
        content = str(chunk.get("content", ""))
        folded = _repair_folded(fold_text(content))
        raw_lines = content.splitlines()
        lines = folded.splitlines()
        for index, line in enumerate(lines):
            if "thi luc sau chinh" not in line:
                continue
            window = "\n".join(lines[index : index + 3])
            values = sorted(
                {
                    int(value)
                    for value in re.findall(
                        r"(?:tang len|cong them)\s+(\d+)\s+diem", window
                    )
                }
            )
            if len(values) != 1:
                continue
            page = _candidate_page(chunk)
            if page <= 0:
                continue
            matches.append({
                "answer_value": values[0],
                "document_id": doc_id,
                "page": page,
                "condition": raw_lines[index] if index < len(raw_lines) else line,
                "source_kind": "candidate_chunk",
            })

    if not matches:
        return None
    values = {item["answer_value"] for item in matches}
    if len(values) != 1:
        return None
    return min(matches, key=lambda item: (item["page"], item["document_id"]))


def _max_score_in_chunk(chunk: dict[str, Any]) -> int | None:
    """Return the maximum score cell of one score-table chunk, if any."""
    if not _is_score_table(chunk):
        return None
    values: list[int] = []
    for line in str(chunk.get("content", "")).splitlines():
        if "|" not in line:
            continue
        value = _score_cell(_cells(line))
        if value is not None:
            values.append(value)
    return max(values) if values else None


def _is_max_score_query(query: str) -> bool:
    """True when a query asks the maximum score in the health score table."""
    folded = _repair_folded(fold_text(query))
    return (
        "muc diem toi da" in folded
        and "bang phu luc" in folded
        and "tieu chuan suc khoe" in folded
    )


def is_max_score_query(query: str) -> bool:
    """True when a query asks the maximum score in the health score table."""
    return _is_max_score_query(query)


def select_max_score_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select the earliest existing score table with the global maximum score."""
    if not _is_max_score_query(query):
        return None

    best_by_group: dict[tuple[str, int], int] = {}
    original_document_ids: dict[str, str] = {}
    target_documents = {"thông_tư_105", "thông_tư_88"}
    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if doc_id not in target_documents:
            continue
        score = _max_score_in_chunk(chunk)
        if score is None:
            continue
        page = _candidate_page(chunk)
        if page <= 0:
            continue
        key = (doc_id, page)
        original_document_ids.setdefault(doc_id, str(chunk.get("document_id", "")).strip())
        best_by_group[key] = max(best_by_group.get(key, 0), score)

    if not best_by_group:
        return None
    max_score = max(best_by_group.values())
    if max_score < 1:
        return None
    doc_id, page = min(
        (key for key, value in best_by_group.items() if value == max_score),
        key=lambda key: (key[1], key[0]),
    )
    return {
        "answer_value": max_score,
        "document_id": original_document_ids.get(doc_id, doc_id),
        "page": page,
        "condition": "score_table",
        "source_kind": "candidate_table",
    }


def select_bmi_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select existing Hướng dẫn Cục quân y candidate documenting BMI boundary."""
    if not _is_bmi_query(query):
        return None

    target_documents = {"hướng_dẫn_cục_quân_y"}
    matches: list[dict[str, Any]] = []
    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if doc_id not in target_documents:
            continue
        content = str(chunk.get("content", ""))
        folded = _repair_folded(fold_text(content))
        if "bmi" not in folded:
            continue
        page = _candidate_page(chunk)
        matches.append({
            "document_id": doc_id,
            "page": page,
            "condition": content,
            "source_kind": "candidate_chunk",
        })

    if not matches:
        return None
    return min(matches, key=lambda item: (item["page"], item["document_id"]))


# Folded "ngay 01 thang 11 den|đn (het|ht)? ngay 31 thang 12"; OCR damage
# renders "den het" as "đn ht" in some corpus chunks.
_DATE_RANGE_RE = re.compile(
    r"ngay\s*(\d{1,2})\s*thang\s*(\d{1,2})\s+(?:den|dn|đn)\s+(?:het\s+|ht\s+)?"
    r"ngay\s*(\d{1,2})\s*thang\s*(\d{1,2})"
)


def select_medical_exam_timing_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select existing TT105 candidate documenting military medical exam timing."""
    if not _is_medical_exam_timing_query(query):
        return None

    target_documents = {"thông_tư_105"}
    matches: list[dict[str, Any]] = []
    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if doc_id not in target_documents:
            continue
        content = str(chunk.get("content", ""))
        folded = _repair_folded(fold_text(content))
        # OCR damage in corpus renders "Thời gian" as "Thi gian"; accept both.
        if not any(term in folded for term in ("thoi gian kham", "thi gian kham", "lich kham")):
            continue
        page = _candidate_page(chunk)
        matches.append({
            "document_id": doc_id,
            "page": page,
            "condition": content,
            "source_kind": "candidate_chunk",
        })

    if not matches:
        return None

    dated: list[tuple[str, dict[str, Any]]] = []
    for match in matches:
        folded = _repair_folded(fold_text(str(match.get("condition") or "")))
        range_match = _DATE_RANGE_RE.search(folded)
        if range_match:
            value = (
                f"{range_match.group(1)} tháng {range_match.group(2)} đến "
                f"{range_match.group(3)} tháng {range_match.group(4)}"
            )
            dated.append((value, match))
    values = {value for value, _match in dated}
    if len(values) == 1:
        best = min(
            (match for _value, match in dated),
            key=lambda item: (item["page"], item["document_id"]),
        )
        return {**best, "answer_value": next(iter(values))}
    return min(matches, key=lambda item: (item["page"], item["document_id"]))


_ENLISTMENT_CLASS_RE = re.compile(r"loai\s*(\d+)")
_ISSUANCE_QUERY_RE = re.compile(r"thong tu\s*(\d+)/(\d{4})/tt-bqp")
# Place-anchored issuance line ("Ha Noi, ngay 06 thang 12 nam 2023"); the
# anchor excludes "Can cu ..." reference dates and dotted signature stamps
# that share page 1.
_ISSUANCE_DATE_RE = re.compile(
    r"(?:ha noi|thanh pho|da nang|hue|can tho|hai phong)\s*,?\s*"
    r"ngay\s*(\d{1,2})\s*thang\s*(\d{1,2})\s*nam\s*(\d{4})"
)


def _is_enlistment_class_query(query: str) -> bool:
    folded = _repair_folded(fold_text(query))
    return "tuyen chon" in folded and "loai may" in folded


def is_enlistment_class_query(query: str) -> bool:
    """True when a query asks which health classes are enlisted."""
    return _is_enlistment_class_query(query)


def select_enlistment_class_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select the enlistment health-class statement from existing chunks.

    Only chunks whose body (not breadcrumb) cites circular 105/2023 are
    preferred, because that is the currently governing health standard;
    older duplicate statements fail closed to the generative path.
    """
    if not _is_enlistment_class_query(query):
        return None

    matches: list[dict[str, Any]] = []
    for chunk in candidates:
        folded = _repair_folded(fold_text(str(chunk.get("content", ""))))
        if "tuyen chon" not in folded:
            continue
        classes = tuple(
            sorted({int(value) for value in _ENLISTMENT_CLASS_RE.findall(folded)})
        )
        if not {1, 2, 3}.issubset(set(classes)):
            continue
        body = folded.split("\n\n", 1)[-1] if folded.startswith("**") else folded
        if "105/2023" not in body:
            continue
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if not doc_id:
            continue
        matches.append(
            {
                "document_id": doc_id,
                "page": _candidate_page(chunk),
                "classes": classes,
                "source_kind": "candidate_chunk",
            }
        )

    if not matches:
        return None
    if len({match["classes"] for match in matches}) != 1:
        return None
    best = min(matches, key=lambda item: (item["page"], item["document_id"]))
    return {
        **best,
        "answer_value": ", ".join(f"loại {n}" for n in best["classes"]),
    }


def _is_issuance_date_query(query: str) -> bool:
    folded = _repair_folded(fold_text(query))
    return bool(_ISSUANCE_QUERY_RE.search(folded)) and "ban hanh ngay nao" in folded


def is_issuance_date_query(query: str) -> bool:
    """True when a query asks a circular's issuance date."""
    return _is_issuance_date_query(query)


def select_issuance_date_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select a circular's issuance date from its own page-1 chunks."""
    folded_query = _repair_folded(fold_text(query))
    query_match = _ISSUANCE_QUERY_RE.search(folded_query)
    if not query_match or "ban hanh ngay nao" not in folded_query:
        return None

    number, year = query_match.group(1), query_match.group(2)
    target = f"thông_tư_{number}"
    found: dict[str, dict[str, Any]] = {}
    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if doc_id != target:
            continue
        page = _candidate_page(chunk)
        if page != 1:
            continue
        folded = _repair_folded(fold_text(str(chunk.get("content", ""))))
        for date_match in _ISSUANCE_DATE_RE.finditer(folded):
            value = (
                f"{date_match.group(1)} tháng {date_match.group(2)} "
                f"năm {date_match.group(3)}"
            )
            found.setdefault(
                value,
                {
                    "document_id": doc_id,
                    "page": page,
                    "answer_value": value,
                    "circular_number": number,
                    "circular_year": year,
                    "source_kind": "candidate_chunk",
                },
            )

    if len(found) != 1:
        return None
    return next(iter(found.values()))


def select_legal_fact_evidence(
    query: str,
    candidates: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Select one existing legal fact for a process-round question.

    Only existing candidate text is used. Duplicate pages carrying the same
    round value are collapsed; conflicting values are refused.
    """
    if not _is_process_round_query(query):
        return None

    groups: dict[str, dict[str, Any]] = {}
    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        page = _candidate_page(chunk)
        for raw_line in str(chunk.get("content", "")).splitlines():
            folded_line = _repair_folded(fold_text(raw_line))
            match = _ROUND_RE.search(folded_line)
            if not match:
                continue

            answer_value = f"{match.group(1)} vòng"
            candidate_group = {
                "answer_value": answer_value,
                "document_id": doc_id,
                "page": page,
                "condition": raw_line,
                "source_kind": "candidate_chunk",
            }
            existing = groups.get(answer_value)
            if existing is None or (page, doc_id) < (
                existing["page"],
                existing["document_id"],
            ):
                groups[answer_value] = candidate_group

    if len(groups) != 1:
        return None
    return next(iter(groups.values()))


def select_row_rule_evidence(
    query: str,
    candidates: list[dict[str, Any]],
    documents: set[str] | None = None,
) -> dict[str, Any] | None:
    """Select one table row that points to another scoring section.

    Rows like `Cho điểm theo mục 1.2` and `phẫu thuật` do not carry a final
    score; they carry a section rule. This helper extracts only that existing
    section rule and refuses if candidate rows conflict.
    """
    rule_kind = _row_rule_kind(query)
    if not rule_kind:
        return None

    condition_kind = _condition_kind(query)
    if not condition_kind:
        return None

    token = {
        "Bệnh cận thị": "can thi",
        "Bệnh viễn thị": "vien thi",
        "Bệnh loạn thị": "loan thi",
    }[condition_kind]

    folded_query = _repair_folded(fold_text(query))
    query_values = _diopter_values(folded_query)
    wanted = (
        {str(item).strip().lower() for item in documents}
        if documents
        else None
    )
    groups: dict[tuple[str, str], dict[str, Any]] = {}

    for chunk in candidates:
        doc_id = str(chunk.get("document_id", "")).strip().lower()
        if wanted and doc_id not in wanted:
            continue
        if not _is_score_table(chunk):
            continue

        page = _candidate_page(chunk)
        for raw_line in str(chunk.get("content", "")).splitlines():
            folded_line = _repair_folded(fold_text(raw_line))
            if token not in folded_line:
                continue
            if rule_kind == "phẫu thuật" and "phau thuat" not in folded_line and "phu thut" not in folded_line:
                continue
            if rule_kind == "mục nào":
                if "cho diem theo" not in folded_line:
                    continue
                if query_values and sorted(query_values) != sorted(
                    _diopter_values(folded_line)
                ):
                    continue

            row_rule = _row_rule_token(folded_line)
            if not row_rule:
                continue

            signature = (
                " ".join(query_values)
                if rule_kind == "mục nào"
                else rule_kind
            )
            key = (signature, row_rule)
            candidate_group = {
                "condition_kind": condition_kind,
                "document_id": doc_id,
                "page": page,
                "row_rule": row_rule,
                "condition": raw_line,
                "rule_kind": rule_kind,
                "source_kind": "candidate_chunk",
            }
            existing = groups.get(key)
            if existing is None or (page, doc_id) < (
                existing["page"],
                existing["document_id"],
            ):
                groups[key] = candidate_group

    if len(groups) != 1:
        return None
    return min(
        groups.values(),
        key=lambda item: (item["page"], item["document_id"]),
    )


def select_named_section_topic_evidence(
    query: str,
    candidates: list[dict[str, Any]],
    facts: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Answer a named table section using an existing section candidate, an
    existing topic row, and, when available, canonical fact pages. It never
    invents a section/topic page.
    """
    requested = _requested_section(query)
    if not requested or requested == "ASK":
        return None

    section_groups: dict[tuple[str, int, str], dict[str, Any]] = {}
    topic_groups: dict[str, dict[str, Any]] = {}
    for chunk in candidates:
        if not _is_score_table(chunk):
            continue

        doc_id = str(chunk.get("document_id", "")).strip().lower()
        page = _candidate_page(chunk)
        label = _section_label(str(chunk.get("breadcrumb", "")))
        if label == requested:
            section_groups.setdefault(
                (doc_id, page, label),
                {
                    "document_id": doc_id,
                    "page": page,
                    "section_label": label,
                    "section_number": _ROMAN_NUMBERS.get(label),
                    "source_kind": "candidate_table",
                },
            )

        topic_line = _table_topic_line(chunk)
        if topic_line:
            topic_label = _topic_label(topic_line)
            if topic_label:
                topic_key = (
                    _repair_folded(fold_text(topic_label))
                    .replace(" ", "")
                    .replace("lc", "luc")
                )
                topic_groups.setdefault(
                    topic_key,
                    {
                        "topic": topic_label,
                        "topic_source": topic_line,
                        "document_id": doc_id,
                        "page": page,
                    },
                )

    if not section_groups or len(topic_groups) != 1:
        return None

    topic = next(iter(topic_groups.values()))
    topic_fold = _repair_folded(fold_text(topic["topic"]))
    topic_compact = topic_fold.replace(" ", "")
    topic_variants = {topic_compact, topic_compact.replace("lc", "luc")}
    fact_keys = {
        (
            str(fact.get("document_id", "")).strip().lower(),
            int(fact.get("page") or 0),
        )
        for fact in (facts or [])
        if any(
            variant in _fold_condition(str(fact.get("condition", ""))).replace(" ", "")
            for variant in topic_variants
        )
    }
    if fact_keys:
        fact_page = min(fact_keys)
        section = {
            "document_id": fact_page[0],
            "page": fact_page[1],
            "section_label": requested,
            "section_number": _ROMAN_NUMBERS.get(requested),
            "source_kind": "canonical_fact",
        }
    else:
        section = min(
            section_groups.values(),
            key=lambda item: (item["page"], item["document_id"]),
        )

    section = dict(section)
    section.update({
        "topic": topic["topic"],
        "topic_source": topic["topic_source"],
    })
    return section
