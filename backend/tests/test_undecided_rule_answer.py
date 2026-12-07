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
