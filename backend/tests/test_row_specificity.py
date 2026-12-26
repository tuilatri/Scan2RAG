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
