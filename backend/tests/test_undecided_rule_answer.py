from app.graph.eligibility_graph import EligibilityGraph
from app.services.qa_service import GroundedQAService


def _service() -> GroundedQAService:
    service = GroundedQAService.__new__(GroundedQAService)
    service.eligibility_graph = EligibilityGraph.build()
    return service


def test_undecided_rule_answer_repairs_mojibake_and_uses_existing_rule():
    service = _service()
    answer, doc_id, doc_name, page = service._undecided_rule_answer(
        "loạn thềEcó phải đi nghĩa vụ quân sự không"
    )

    assert "Loạn thị" in answer
    assert "2 điểm" in answer
    assert "1D" in answer
    assert "loại 1" in answer
    assert "Không gọi nhập ngũ" not in answer

    assert doc_id == "hướng_dẫn_cục_quân_y"
    assert doc_name == "Hướng dẫn Cục quân y"
    assert page == 1


def test_undecided_rule_answer_refuses_when_condition_not_recognized():
    service = _service()
    assert service._undecided_rule_answer("Thời tiết hôm nay thế nào?") is None


def test_undecided_answer_states_appendix_bands_without_internal_jargon():
    """Astigmatism wording must state the appendix bands, not internal layers.

    Measured 2026-12-24 (hard-set v2 R2 + owner cross-check): the previous
    template claimed "chưa đủ dữ liệu canonical" and "từ 1D trở lên chưa có
    dữ liệu" — false against TT105 Appendix I muc 4 (sinh ly/<1D = 2 diem;
    >=1D = 3 diem; post-surgical by muc 1.1 + 1).
    """
    service = _service()
    answer, *_rest = service._undecided_rule_answer(
        "loạn thị có phải đi nghĩa vụ quân sự không"
    )
    assert "canonical" not in answer.lower()
    assert "chưa có dữ liệu" not in answer.lower()
    assert "3 điểm" in answer


def test_score_questions_defer_before_undecided():
    """Pure score questions must reach the score path, not the undecided net.

    Measured on V2-R2: _deterministic_decision_answer consulted the
    undecided template before the score-intent check, so an astigmatism
    score question received the undecided answer instead of its points.
    """
    service = _service()
    assert service._deterministic_decision_answer(
        "Loạn thị từ 1 độ trở lên được tính mấy điểm?"
    ) is None
