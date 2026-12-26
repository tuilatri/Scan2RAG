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


def test_band_difference_states_both_scores_and_the_gap():
    """Difference questions must state both band scores and the difference.

    Measured on hard-set v2 N1: the range branch listed bands but never
    subtracted; the answer also lacked the spaced corpus label tokens.
    """
    answer = answer_diopter_band(
        "Cận thị từ -5D trở lên nhiều hơn cận thị từ -3D đến dưới -4D bao nhiêu điểm?"
    )
    assert answer is not None
    text = answer[0]
    assert "- 5D" in text and "- 3D" in text
    assert "được 6 điểm" in text and "được 4 điểm" in text
    assert "chênh lệch 2 điểm" in text
    assert answer[1] == "thông_tư_105"


def test_the_corpus_abbreviation_diop_is_understood():
    """The documents write "1,5 diop"; requiring "diopt" made the rule defer.

    Measured 2026-12-23 on the hard-question set: "Người cận thị 5,5 diop …"
    fell through to the model, which answered 5 points where the canonical row
    gives 6.
    """
    answer = answer_diopter_band(
        "Người cận thị 5,5 diop được tính mấy điểm và căn cứ vào dải nào trong bảng phụ lục?"
    )
    assert answer is not None
    assert "6 điểm" in answer[0]
    assert answer[1] == "thông_tư_105"
    assert answer[3] == 23


def test_diopter_spellings_all_reach_the_same_band():
    for query in (
        "Cận thị 5,5D được mấy điểm?",
        "Cận thị 5,5 độ được mấy điểm?",
        "Cận thị 5,5 diop được mấy điểm?",
        "Cận thị 5,5 diopter được mấy điểm?",
    ):
        answer = answer_diopter_band(query)
        assert answer is not None, query
        assert "6 điểm" in answer[0], query


def test_hypertension_questions_with_do_are_not_treated_as_dioptres():
    """AC-56/57/63 phrasing: "độ 1/2" is a blood-pressure grade, not a lens power."""
    for query in (
        "Tăng huyết áp độ 1 được mấy điểm?",
        "Tăng huyết áp độ 2 hơn độ 1 bao nhiêu điểm?",
    ):
        assert answer_diopter_band(query) is None


def test_a_number_followed_by_an_unrelated_word_is_not_a_dioptre():
    # "mùa đông" (AC-50) must not look like a lens power.
    assert answer_diopter_band("Bạn có thể viết bài thơ về mùa đông không?") is None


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


def test_concrete_value_naming_tt105_is_answered_deterministically():
    """Boundary probes BP-01..06 (2026-12-26): the natural "theo Thông tư 105"
    phrasing of a concrete-value myopia question used to defer unconditionally
    and measurably timed out on the LLM path into the refusal template. The
    band rows ARE TT105 p23 rows, so naming TT105 makes the citation correct."""
    for query, token in (
        ("Người cận thị 3 diop được tính mấy điểm theo Thông tư 105?", "4"),
        ("Người cận thị 3,5 diop được tính mấy điểm theo Thông tư 105?", "4"),
        ("Người cận thị 4 diop được tính mấy điểm theo Thông tư 105?", "5"),
        ("Người cận thị 5,5 diop được tính mấy điểm theo Thông tư 105?", "6"),
    ):
        answer = answer_diopter_band(query)
        assert answer is not None, query
        _text, doc, _name, page = answer
        assert (doc, page) == ("thông_tư_105", 23), query
        assert token in _text, query


def test_document_namings_other_than_tt105_stay_deferred():
    """The frozen AC-11/12/13 citation expectations (VBHN-88 -> TT88 p29) and
    the TT106/multi-document shapes must keep deferring to retrieval+LLM."""
    assert answer_diopter_band("Người cận thị 3 diop theo văn bản hợp nhất 88 được mấy điểm?") is None
    assert answer_diopter_band("Người cận thị 3 diop theo Thông tư 106 được mấy điểm?") is None
    assert answer_diopter_band("Cận thị 3 diop giữa Thông tư 105 và Thông tư 106 mấy điểm?") is None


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
