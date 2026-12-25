"""Deterministic eligibility answers must show the rule they applied.

Measured 2026-12-23 on the owner-approved hard-question set: the boundary
questions (1,6 diop, BMI 17,9, BMI 30,0) were answered CORRECTLY by the
deterministic path but never quoted the threshold, so the answer could not be
checked against the document - while the LLM path (the mirror question, 1,4
diop) did quote it. The eligibility graph already computed the reason
("cận thị lớn hơn 1,5 diop", the BMI band); the answer template dropped it.

These tests pin the reason into the answer without touching the conclusion or
the citation, which is what keeps the change additive.
"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import Mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.qa_service import GroundedQAService  # noqa: E402


def _service() -> GroundedQAService:
    return GroundedQAService(Mock(), Mock(), Mock())


def test_myopia_answer_quotes_the_threshold():
    answer = _service()._deterministic_decision_answer("Cận thị 1,6 diop có được gọi nhập ngũ không?")
    assert answer is not None
    text = answer[0]
    assert "Không gọi nhập ngũ" in text
    assert "1,5" in text, "the rule basis must name the threshold"
    assert "Hướng dẫn Cục quân y" in text


def test_bmi_answer_quotes_the_band():
    for query, token in (
        ("BMI 17,9 có được gọi nhập ngũ không?", "18,0"),
        ("BMI 30,0 có được gọi nhập ngũ không?", "29,9"),
    ):
        answer = _service()._deterministic_decision_answer(query)
        assert answer is not None, query
        assert token in answer[0], query


def test_conclusion_and_citation_are_unchanged_by_the_reason():
    answer = _service()._deterministic_decision_answer("Cận thị 1,6 diop có được gọi nhập ngũ không?")
    assert answer is not None
    _text, doc_id, doc_name, page = answer
    assert doc_id == "hướng_dẫn_cục_quân_y"
    assert doc_name == "Hướng dẫn Cục quân y"
    assert page == 2


def test_a_condition_that_does_not_disqualify_gets_the_not_disqualified_answer():
    # 1,4 diop is below the threshold: it must NOT get the disqualifying answer.
    # Before the boundary fix (2026-12-25) it returned None and fell to the LLM;
    # it is now answered by the scoped not-disqualified path. The point of this
    # test is unchanged: a sub-threshold condition never receives the
    # "Không gọi nhập ngũ ..." disqualifying answer.
    answer = _service()._deterministic_decision_answer(
        "Cận thị 1,4 diop có thuộc trường hợp không được gọi nhập ngũ vì tật khúc xạ không?"
    )
    assert answer is not None
    text = answer[0]
    assert not text.startswith("Không gọi nhập ngũ")
    assert "không có tiêu chí nào thuộc trường hợp không gọi nhập ngũ" in text


def test_reason_is_not_duplicated_when_several_conditions_share_it():
    answer = _service()._deterministic_decision_answer(
        "Cận thị 2 diop và BMI 31 có được gọi nhập ngũ không?"
    )
    if answer is not None:
        text = answer[0]
        assert text.count("Căn cứ:") == 1
        assert text.count("1,5") >= 1
