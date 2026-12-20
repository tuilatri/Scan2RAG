"""Diopter-band score rule (evidence: chat CLI probe, 2026-12-20).

Before this rule a question phrased with a concrete diopter value fell through
to the local model, which answered one confident score and cited the
*visual-acuity* appendix (TT88 p29) instead of the myopia bands in the
canonical table (TT105 p23). The tests pin the grounded behaviour and the
questions that must keep falling through.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.grounding.diopter_bands import answer_diopter_band  # noqa: E402


def test_single_value_inside_a_band_is_answered_from_the_corpus():
    answer = answer_diopter_band("Cận thị -4,5D mấy điểm?")
    assert answer is not None
    text, doc_id, doc_name, page = answer
    assert "-4D" in text and "-5D" in text
    assert "5 điểm" in text
    assert doc_id == "thông_tư_105"
    assert doc_name == "Thông tư 105"
    assert page == 23


def test_open_ended_band_includes_its_lower_bound():
    answer = answer_diopter_band("Cận thị -5D mấy điểm?")
    assert answer is not None
    assert "trở lên" in answer[0]
    assert "6 điểm" in answer[0]


def test_first_band_is_answered_at_its_lower_bound():
    answer = answer_diopter_band("Cận thị -3D mấy điểm?")
    assert answer is not None
    assert "4 điểm" in answer[0]


def test_range_crossing_a_band_boundary_reports_both_bands():
    answer = answer_diopter_band("Cận thị -4,5D đến dưới -5,5D mấy điểm?")
    assert answer is not None
    text, doc_id, _doc_name, page = answer
    assert "5 điểm" in text and "6 điểm" in text
    assert "vượt qua nhiều mức" in text
    assert doc_id == "thông_tư_105" and page == 23


def test_value_below_every_band_defers_instead_of_guessing():
    assert answer_diopter_band("Cận thị dưới -2,5D mấy điểm?") is None


def test_question_without_score_intent_defers():
    # AC-23 style: eligibility, not a score.
    assert answer_diopter_band("Cận thị lớn hơn 1,5 diopter có được tuyển chọn không?") is None


def test_question_about_the_table_section_defers():
    # AC-04 style: asks which section, not a score.
    assert answer_diopter_band("Cận thị dưới -3D được tính điểm theo mục nào?") is None


def test_question_without_diopter_values_defers():
    assert answer_diopter_band("Cận thị đã phẫu thuật tính điểm thế nào?") is None


def test_every_frozen_band_question_has_a_grounded_deterministic_answer():
    """Additive property: canonical row first, band rule as the safety net."""
    from app.grounding.row_index import find_canonical_row

    for query in (
        "Cận thị từ -3D đến dưới -4D khám nghĩa vụ quân sự mấy điểm?",
        "Cận thị từ -4D đến dưới -5D được mấy điểm?",
        "Cận thị từ -5D trở lên chấm mấy điểm?",
    ):
        canonical = find_canonical_row(query)
        band = answer_diopter_band(query)
        assert canonical is not None or band is not None, query
        # The band rule never contradicts the canonical row it falls back to.
        if canonical is not None and band is not None:
            assert str(int(float(canonical["value"]))) in band[0]


def test_frozen_questions_that_must_stay_out_of_the_rule():
    """AC-04 / AC-23 wording must keep falling through to the existing paths."""
    assert answer_diopter_band("Cận thị dưới -3D được tính điểm theo mục nào?") is None
    assert answer_diopter_band("Cận thị lớn hơn 1,5 diopter có được tuyển chọn không?") is None


def test_range_named_as_one_band_is_not_split_in_two():
    """AC-11/AC-12 phrasing: "từ -3D đến dưới -4D" is a single band, not two values."""
    from app.grounding.row_index import find_canonical_row

    query = "Cận thị từ -4D đến dưới -5D trong văn bản hợp nhất 88 được mấy điểm?"
    assert answer_diopter_band(query) is None  # names a document -> deferred
    assert find_canonical_row("Cận thị từ -4D đến dưới -5D được mấy điểm?") is not None


def test_question_naming_a_document_is_deferred():
    """AC-13 expects the VBHN-88 citation, so a TT105 answer would be wrong."""
    assert answer_diopter_band("Cận thị từ -5D trở lên theo văn bản hợp nhất 88 mấy điểm?") is None


def test_frozen_band_questions_the_rule_makes_deterministic():
    """AC-03 and AC-78 keep their frozen citations (TT105 p23) deterministically."""
    frozen = {
        "Cận thị từ -5D trở lên chấm mấy điểm?": ("thông_tư_105", 23, "6"),
        "Cận thị -4,5 độ được mấy điểm?": ("thông_tư_105", 23, "5"),
    }
    for query, (doc_id, page, token) in frozen.items():
        answer = answer_diopter_band(query)
        assert answer is not None, query
        _text, got_doc, _name, got_page = answer
        assert (got_doc, got_page) == (doc_id, page)
        assert token in answer[0]
