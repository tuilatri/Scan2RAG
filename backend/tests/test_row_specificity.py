"""Row-matcher specificity fixes (coverage map step 5, 2026-12-26).

The coverage map (scripts/coverage_map.py) measured the whole Tier-A table and
found two latent wrong-answer classes that no graded question covered:

1. Substring/first-match confusion - a query naming a specific row also
   contains the shorter labels of its parents/siblings, and find_canonical_row
   returned the FIRST substring match: an AV-block grade-II row (5 points) was
   answered with the grade-I row's 4 points; a cured-valve continuation row
   (2 points) was answered with the parent row's 3 points. Fix: the most
   specific (longest) matching label wins.

2. Asymmetric synonym folding - normalize_query folded khong/mat/mot on the
   query side only, so rows containing those words were unreachable and a
   sibling row WITHOUT the word could win with a different score. Fix:
   _normalize_label mirrors the same folding.

Step 7 (multi-turn probes, 2026-12-26) added two more findings:

3. OCR artifact tokens ('+', leading ' E', stray single letters) were required
   by the subset check, so CLEAN user wording missed its own row. Fix:
   _is_signal_token filtering in _match - combined with a fragment boundary
   ('+'/'•'/'*' continuation cells never answer standalone queries), because
   dropping the '+' blocker alone let a legal question match the fragment
   '+ Hoàn toàn' (AC-44, caught by the frozen gate twice).
4. The appendix-page branch only matched 'vbhn 88'/'văn bản hợp nhất 88'
   naming; 'Thông tư 88' (the same consolidated document) fell to the LLM.
   Fix: branch extended in _deterministic_document_answer.

Rows are selected from the frozen corpus by keyword + score (never by hardcoded
garbled strings, which render differently across consoles), so the tests stay
tied to the data they protect.
"""

from app.grounding.row_index import _rows, display_condition, find_canonical_row


def _row_by(document: str, page: int, value: float, keyword: str) -> dict:
    for row in _rows():
        if (
            str(row.get("document_id")) == document
            and int(row.get("page")) == page
            and float(row.get("value")) == value
            and keyword in str(row.get("condition") or "")
        ):
            return row
    raise AssertionError(f"no row {document} p{page} value={value} containing {keyword!r}")


def _probe(row: dict) -> str:
    return f"{display_condition(row['condition'])} được tính mấy điểm?"


def test_roman_numeral_grade_answers_its_own_score():
    """Bug 1: a numbered grade must not inherit a sibling grade's score."""
    # TT105 p38 heart-block rows: grade I=4, II=5, III=6 (same keyword family).
    g1 = _row_by("thông_tư_105", 38, 4.0, "Block")
    g2 = _row_by("thông_tư_105", 38, 5.0, "Block")
    g3 = _row_by("thông_tư_105", 38, 6.0, "Block")
    for row, expected in ((g1, 4), (g2, 5), (g3, 6)):
        matched = find_canonical_row(_probe(row))
        assert matched is not None, row["condition"]
        assert int(float(matched["value"])) == expected, (
            f"{row['condition']!r} answered {matched['value']} (expected {expected})"
        )


def test_continuation_row_beats_its_parent():
    """Bug 1: the more specific (longer) label wins over the parent row."""
    parent = _row_by("thông_tư_88", 38, 3.0, "qun tr")
    child = _row_by("thông_tư_88", 38, 2.0, "qun tr")
    # The child's label extends the parent's; probing the child must not
    # inherit the parent's score.
    assert display_condition(child["condition"]).startswith(
        display_condition(parent["condition"]).strip()
    )
    matched = find_canonical_row(_probe(child))
    assert matched is not None
    assert int(float(matched["value"])) == 2, matched["condition"]
    # The parent alone still answers its own score.
    matched = find_canonical_row(_probe(parent))
    assert matched is not None
    assert int(float(matched["value"])) == 3, matched["condition"]


def test_rows_with_negation_words_stay_reachable():
    """Bug 2: a row containing 'không' must match its own query."""
    row = _row_by("thông_tư_105", 24, 2.0, "hưởng đến")
    matched = find_canonical_row(_probe(row))
    assert matched is not None, row["condition"]
    assert int(float(matched["value"])) == 2, matched["condition"]


def test_clean_user_wording_matches_rows_with_ocr_artifacts():
    """Step 7 probe finding (2026-12-26): table labels carry leading OCR
    artifacts (' E') that clean user wording never contains. The subset check
    used to require them, so the clean phrasing fell to the LLM while the
    artifact-carrying phrasing matched. Signal-token filtering fixes it
    without weakening numeric or word discrimination."""
    row = _row_by("thông_tư_88", 32, 6.0, "hàm mặt")
    # The raw label carries the ' E - ' artifact; the clean query does not.
    assert "hàm mặt" in str(row["condition"])
    matched = find_canonical_row("U ác tính vùng hàm mặt được tính mấy điểm?")
    assert matched is not None
    assert int(float(matched["value"])) == 6, matched["condition"]


def test_fragment_rows_do_not_answer_standalone_queries():
    """AC-44 regression guard (2026-12-26, frozen gate caught it twice):

    1. The legal question 'Văn bản hợp nhất 88 thay thế HOÀN TOÀN Thông tư
       105 phải không?' subset-matched the continuation fragment '+ Hoàn
       toàn' once the artifact-token filter removed its '+' blocker, and the
       score answer preempted the document-relationship answer (77/78, 3/3
       runs). Fragments only mean something under their parent disease row,
       so the subset branch now refuses them entirely.
    2. Colloquial eligibility questions about REAL rows must keep working -
       AC-54/55 ('nếu bị mất 1 bên tinh hoàn thì có đi không?' / '...thì
       sao?') carry no score/eligibility keyword, and an earlier intent-gate
       attempt broke them; the fragment boundary is the correct discriminator,
       not query wording.
    """
    ac44 = "Văn bản hợp nhất 88 thay thế hoàn toàn Thông tư 105 phải không?"
    assert find_canonical_row(ac44) is None
    # The colloquial eligibility shape still resolves to its real row.
    for q in (
        "nếu bị mất 1 bên tinh hoàn thì có đi không?",
        "nếu bị mất một bên tinh hoàn thì sao?",
    ):
        matched = find_canonical_row(q)
        assert matched is not None, q
        assert int(float(matched["value"])) == 3, matched["condition"]


def test_citation_snippet_clips_at_sentence_boundary():
    """Evidence-first UI (step 8): deterministic citations carry a short
    excerpt of the answer's own source text. The helper normalizes whitespace,
    repairs mojibake, and clips at a sentence boundary so the quote never
    ends mid-phrase."""
    from app.services.qa_service import GroundedQAService

    snippet = GroundedQAService._citation_snippet
    # Short text passes through unchanged (after normalization).
    assert snippet("  Nhiều   khoảng trắng\nvà\txuống dòng  ") == (
        "Nhiều khoảng trắng và xuống dòng"
    )
    # Long text clips at a sentence boundary, not mid-word.
    long_text = (
        "Thông tư 105 đã được Thông tư 106 sửa đổi, bổ sung. "
        "Văn bản hợp nhất số 88/VBHN-BQP là văn bản hợp nhất được ưu tiên. "
        "Thông tư 105 không còn hiệu lực độc lập từ ngày 30 tháng 9 năm 2025. "
        "Phần thừa này phải bị cắt bỏ khỏi trích đoạn bằng chứng ngắn gọn."
    )
    out = snippet(long_text, limit=120)
    assert len(out) <= 121
    assert out.endswith(".")
    assert "Phần thừa" not in out


def test_tt88_appendix_page_question_answers_deterministically():
    """Step 7 probe finding (S5-T2): the appendix-page branch only matched
    'vbhn 88'/'văn bản hợp nhất 88'; the 'Thông tư 88' naming (same document)
    fell to the LLM. Both namings answer the grounded p29."""
    from app.services.qa_service import GroundedQAService

    for naming in (
        "Bảng phụ lục tiêu chuẩn sức khỏe nằm ở trang nào của Thông tư 88?",
        "Bảng phụ lục tiêu chuẩn sức khỏe nằm ở trang nào của Văn bản hợp nhất 88/VBHN-BQP?",
    ):
        answer = GroundedQAService._deterministic_document_answer(naming)
        assert answer is not None, naming
        text, doc_id, _name, page = answer
        assert "29" in text and doc_id == "thông_tư_88" and page == 29, naming
