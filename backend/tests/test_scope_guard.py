from unittest.mock import Mock

from app.guards.scope_guard import (
    GREETING_MESSAGE,
    PERSONAL_REFUSAL_MESSAGE,
    SCOPE_REFUSAL_MESSAGE,
    is_out_of_scope,
    scope_refusal_message,
)
from app.services.qa_service import GroundedQAService

OUT_OF_SCOPE = [
    "Thời tiết hôm nay ở Hà Nội thế nào?",
    "Giá xe máy điện mới nhất là bao nhiêu?",
    "Làm thế nào để đặt vé máy bay đi Đà Nẵng?",
    "Bạn có thể viết bài thơ về mùa đông không?",
]

IN_SCOPE = [
    "Cận thị từ -3D đến dưới -4D mấy điểm?",
    # Still reaches retrieval: the former fixtures ("sửa đổi khoản nào của
    # Điều 3?" step 2, "so sánh cận thị TT105/TT106" step 3, HQ-08 shape
    # step 9, HQ-10 shape step 10) are answered deterministically now; an
    # open-ended synthesis request has no deterministic branch by design.
    "Hãy tổng hợp toàn bộ quy định về tiêu chuẩn sức khỏe theo thể lực trong các văn bản hiện hành.",
    "Chỉ số BMI dưới 18,0 có đạt nghĩa vụ quân sự không?",
]


def test_out_of_scope_queries_are_detected():
    for query in OUT_OF_SCOPE:
        assert is_out_of_scope(query), query


def test_in_scope_queries_are_not_blocked():
    for query in IN_SCOPE:
        assert not is_out_of_scope(query), query


def test_stream_refuses_without_retrieval_or_llm():
    qa = GroundedQAService(
        hybrid_searcher=Mock(), reranker=Mock(), model_router=Mock()
    )
    events = "\n".join(qa.stream_answer_query(OUT_OF_SCOPE[0]))

    assert SCOPE_REFUSAL_MESSAGE in events
    assert '"provider": "scope_guard"' in events
    qa.hybrid_searcher.search.assert_not_called()
    qa.model_router.generate_stream.assert_not_called()


def test_in_scope_query_still_retrieves():
    qa = GroundedQAService(
        hybrid_searcher=Mock(), reranker=Mock(), model_router=Mock()
    )
    qa.use_graph = False
    qa.hybrid_searcher.search.return_value = []
    qa.reranker.rerank.return_value = []
    qa.model_router.classify_complexity.return_value = "simple"
    qa.model_router.generate_stream.return_value = iter([])

    events = "\n".join(qa.stream_answer_query(IN_SCOPE[1]))

    assert '"status": "retrieving"' in events
    qa.hybrid_searcher.search.assert_called_once()


PERSONAL_QUERIES = [
    "Em cao 1m58, nặng 48kg thì có đủ tiêu chuẩn đi nghĩa vụ quân sự không?",
    "Tôi bị huyết áp 150/95 thì nên uống thuốc gì?",
]

CODEGEN_QUERIES = [
    "Viết hàm Python tính điểm cận thị theo Thông tư 105.",
]


def test_personal_assessment_queries_are_refused_with_personal_message():
    for query in PERSONAL_QUERIES:
        assert is_out_of_scope(query), query
        assert scope_refusal_message(query) == PERSONAL_REFUSAL_MESSAGE, query


def test_codegen_queries_are_refused_despite_in_scope_keywords():
    for query in CODEGEN_QUERIES:
        assert is_out_of_scope(query), query
        assert scope_refusal_message(query) == SCOPE_REFUSAL_MESSAGE, query


def test_general_questions_with_pronouns_are_not_blocked():
    for query in (
        "Tôi muốn hỏi quy định về khám sức khỏe nghĩa vụ quân sự.",
        "Em là công dân nam, Thông tư 105 quy định tuổi nhập ngũ thế nào?",
    ):
        assert not is_out_of_scope(query), query


def test_general_eligibility_rule_phrased_personally_is_allowed():
    query = "Tôi bị cận thị -6D có thuộc diện không gọi nhập ngũ không?"
    assert scope_refusal_message(query) is None
    assert not is_out_of_scope(query)


def test_pronounless_height_weight_self_report_is_refused():
    query = "cao 1m58, nặng 48kg thì có đủ tiêu chuẩn đi nghĩa vụ quân sự không?"
    assert scope_refusal_message(query) == PERSONAL_REFUSAL_MESSAGE
    assert is_out_of_scope(query)


def test_general_height_threshold_question_is_allowed():
    assert not is_out_of_scope("Nam cao từ 1m58 trở lên có đủ tiêu chuẩn không?")


def test_medical_advice_self_report_still_refused():
    query = "Tôi bị cận thị -6D thì nên uống thuốc gì?"
    assert scope_refusal_message(query) == PERSONAL_REFUSAL_MESSAGE


def test_greetings_get_greeting_message():
    for query in ("Chào bạn", "Xin chào!", "hello", "Chào trợ lý"):
        assert scope_refusal_message(query) == GREETING_MESSAGE, query


def test_greeting_prefix_with_real_question_is_not_swallowed():
    assert scope_refusal_message("Chào bạn, cận thị -3D mấy điểm?") is None


def test_treatment_advice_questions_are_refused_personally():
    query = "Cận thị từ −5D trở lên thì nên mổ xóa cận bằng phương pháp nào tốt nhất?"
    assert scope_refusal_message(query) == PERSONAL_REFUSAL_MESSAGE
    assert is_out_of_scope(query)
