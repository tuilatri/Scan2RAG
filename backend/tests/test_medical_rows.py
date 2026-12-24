from unittest.mock import Mock

from app.grounding.medical_rows import find_medical_row
from app.services.qa_service import GroundedQAService


def test_find_medical_row_synonym_matches_lost_testicle():
    row = find_medical_row("nếu bị mất 1 bên tinh hoàn thì có đi không?")
    assert row is not None
    assert row["value"] == 3.0
    assert row["document_id"] == "thông_tư_88"
    assert row["page"] == 50


def test_acuity_difference_states_both_pairs_and_the_gap():
    """Two-pair difference questions must state both values and the gap.

    Measured on hard-set v2 N2: the pair regex cannot span the digits/words
    between pairs, so only the first pair was answered. Pairs are now taken
    sequentially from every fraction in the query when a difference is asked.
    """
    service = GroundedQAService(
        hybrid_searcher=Mock(), reranker=Mock(), model_router=Mock(), corpus_graph=Mock()
    )
    result = service._medical_row_answer(
        "Thị lực không kính mắt phải 10/10, tổng 2 mắt 19/10 được mấy điểm? "
        "Ít hơn mức mắt phải 10/10 tổng 18/10 bao nhiêu điểm?"
    )
    assert result is not None
    answer, doc_id, _doc_name, page = result
    assert "19/10" in answer and "18/10" in answer
    assert "được 1 điểm" in answer and "được 2 điểm" in answer
    assert "Chênh lệch: 1 điểm" in answer
    assert doc_id == "thông_tư_105"
    assert page == 23


def test_medical_row_answer_cites_real_page_and_has_no_placeholder():
    service = GroundedQAService(
        hybrid_searcher=Mock(), reranker=Mock(), model_router=Mock(), corpus_graph=Mock()
    )
    result = service._medical_row_answer("nếu bị mất 1 bên tinh hoàn thì có đi không?")
    assert result is not None
    answer, doc_id, _doc_name, page = result
    assert "3 điểm" in answer
    assert "Trang 50" in answer
    assert "[Tên văn bản" not in answer
    assert doc_id == "thông_tư_88"
    assert page == 50