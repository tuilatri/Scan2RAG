"""Boundary-exactness eligibility fixes (measured 2026-12-25).

The boundary probe (B-01..B-08) found three real defects, all fixed here:

1. ``condition_parser`` mis-read "BMI nhỏ hơn 18,0" as direction "trên" - the
   greedy separator ate " nhỏ " and the bare "hơn" alternative won. So AC-21
   ("BMI nhỏ hơn 18,0 bị loại hay được chấm điểm?") was never disqualified by
   the graph and fell through to a stale BMI branch whose answer contradicted
   the corpus ("không bị loại mà được chấm điểm").
2. That stale branch said BMI under 18.0 is "not excluded but scored" - the
   opposite of HDCQY p2 ("không gọi nhập ngũ ... BMI nhỏ hơn 18,0 hoặc lớn hơn
   29,9") and p4 (BMI is a separate standard, not scored). It only passed AC-21
   because "bị loại" is a substring of "không bị loại".
3. There was no deterministic answer for a condition that is present, valued and
   simply under the threshold ("cận thị đúng 1,5 diop", "BMI đúng 29,9"), so
   those questions fell to the LLM - which hedged without concluding or, worse,
   asserted a disqualification the rule does not support ("cận thị 1,5 diop và
   loạn thị 0,5 độ ... không gọi nhập ngũ", measured wrong).
"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import Mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.graph.condition_parser import parse_conditions  # noqa: E402
from app.graph.eligibility_graph import EligibilityGraph  # noqa: E402
from app.services.qa_service import GroundedQAService  # noqa: E402


def _service() -> GroundedQAService:
    return GroundedQAService(Mock(), Mock(), Mock())


# --- 1. Parser direction normalisation -------------------------------------


def test_bmi_nho_hon_parses_as_duoi_not_tren():
    conds = parse_conditions("Chỉ số BMI nhỏ hơn 18,0 bị loại hay được chấm điểm?")
    bmi = [c for c in conds if c.kind == "bmi"]
    assert bmi, "BMI condition must parse"
    assert bmi[0].direction == "dưới", bmi[0].direction
    assert bmi[0].value == 18.0


def test_bmi_lon_hon_va_thap_hon_normalise():
    conds = parse_conditions("BMI lớn hơn 29,9 có đạt tiêu chuẩn không?")
    assert [c for c in conds if c.kind == "bmi"][0].direction == "trên"
    conds = parse_conditions("BMI thấp hơn 18 có sao không?")
    assert [c for c in conds if c.kind == "bmi"][0].direction == "dưới"


def test_bare_bmi_value_still_has_no_direction():
    conds = parse_conditions("BMI đúng bằng 18,0 có bị loại không?")
    bmi = [c for c in conds if c.kind == "bmi"][0]
    assert bmi.direction is None
    assert bmi.value == 18.0


# --- 2. The graph now disqualifies AC-21 -----------------------------------


def test_ac21_bmi_is_disqualified_by_the_graph():
    graph = EligibilityGraph.build()
    decision = graph.decide_multi(
        "Chỉ số BMI nhỏ hơn 18,0 bị loại hay được chấm điểm?"
    )
    assert decision.get("disqualified") is True


# --- 3. The "not disqualified" path ----------------------------------------


def test_not_disqualified_answers_boundary_values():
    service = _service()
    graph = service.eligibility_graph
    cases = {
        "Cận thị đúng 1,5 diop có thuộc trường hợp không được gọi nhập ngũ không?": "cận thị",
        "Cận thị 1,4 diop có thuộc trường hợp không được gọi nhập ngũ vì tật khúc xạ không?": "1,5",
        "BMI đúng bằng 18,0 có bị loại khỏi nghĩa vụ quân sự không?": "BMI",
        "BMI đúng 29,9 có bị gọi nhập ngũ không?": "BMI",
        "Cận thị 1,5 diop và loạn thị 0,5 độ có được gọi nhập ngũ không?": "cận thị",
    }
    for query, expected_fragment in cases.items():
        decision = graph.decide_multi(query)
        assert not decision.get("disqualified"), query
        answer = service._not_disqualified_answer(query, decision)
        assert answer is not None, query
        text = answer[0]
        assert "không có tiêu chí nào thuộc trường hợp không gọi nhập ngũ" in text, query
        assert expected_fragment in text, query
        # Hedged on everything the graph did not evaluate.
        assert "tổng phân loại sức khỏe" in text, query
        assert answer[1] == "hướng_dẫn_cục_quân_y"


def test_not_disqualified_defers_when_a_condition_has_no_value():
    service = _service()
    graph = service.eligibility_graph
    # Visual-acuity question carries no number: no safe conclusion.
    query = "Thị lực không kính 2 mắt đạt từ 19/10 trở lên thì cho điểm theo thị lực nào?"
    decision = graph.decide_multi(query)
    assert service._not_disqualified_answer(query, decision) is None


def test_not_disqualified_defers_without_eligibility_intent():
    service = _service()
    graph = service.eligibility_graph
    query = "BMI 25 thì sao?"
    decision = graph.decide_multi(query)
    assert not decision.get("disqualified")
    assert service._not_disqualified_answer(query, decision) is None


def test_real_disqualification_still_wins_over_not_disqualified():
    service = _service()
    answer = service._deterministic_decision_answer(
        "Cận thị 2 diop có được gọi nhập ngũ không?"
    )
    assert answer is not None
    assert "Không gọi nhập ngũ" in answer[0]


def test_boundary_myopia_routes_to_not_disqualified_end_to_end():
    """B-07 end to end: the severe case (LLM wrongly said 'không gọi nhập ngũ')."""
    service = _service()
    answer = service._deterministic_decision_answer(
        "Cận thị 1,5 diop và loạn thị 0,5 độ có được gọi nhập ngũ không?"
    )
    assert answer is not None, "B-07 must no longer fall through to the LLM"
    text = answer[0]
    assert "không có tiêu chí nào thuộc trường hợp không gọi nhập ngũ" in text
    assert "cận thị" in text and "loạn thị" in text
