from unittest.mock import Mock

from app.grounding.medical_rows import find_medical_row
from app.services.qa_service import GroundedQAService


def test_find_medical_row_synonym_matches_lost_testicle():
    row = find_medical_row("nếu bị mất 1 bên tinh hoàn thì có đi không?")
    assert row is not None
    assert row["value"] == 3.0
    assert row["document_id"] == "thông_tư_88"
    assert row["page"] == 50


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