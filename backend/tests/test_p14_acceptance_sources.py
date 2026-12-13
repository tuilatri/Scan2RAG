"""P14: deterministic source selection for AC-11, AC-28 and AC-35.

These tests exercise the real canonical store and the real BM25 corpus chunks
without booting models or the HTTP server.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

from app.core.paths import ROOT
from app.graph.eligibility_graph import EligibilityGraph
from app.services.qa_service import GroundedQAService

QUERY_AC11 = (
    "Cận thị từ -3D đến dưới -4D trong văn bản hợp nhất 88 được mấy điểm?"
)
QUERY_AC28 = (
    "Căn cứ pháp lý hiện hành cho tiêu chuẩn sức khỏe là văn bản nào?"
)
QUERY_AC35 = (
    "Mục I của phụ lục tiêu chuẩn sức khỏe quy định về gì?"
)
QUERY_AC75 = (
    "Danh sách bệnh thuộc diện miễn đăng ký NVQS nằm ở Mục mấy "
    "của Phụ lục Thông tư 105?"
)
QUERY_AC76 = "Bệnh thuộc diện miễn đăng ký NVQS được quy định trong văn bản nào?"
QUERY_AC67 = (
    "Theo thông_tư_105 trang 8, thời gian khám sức khỏe nghĩa vụ quân sự "
    "diễn ra trong khoảng nào hằng năm?"
)
QUERY_AC59 = "Mạch 86-89 lần/phút được mấy điểm?"


def _service_with_runtime_corpus() -> GroundedQAService:
    service = GroundedQAService.__new__(GroundedQAService)
    service.eligibility_graph = EligibilityGraph.build()
    index = json.loads((ROOT / "data" / "bm25_index.json").read_text(encoding="utf-8"))
    searcher = SimpleNamespace(
        bm25=object(),
        corpus_chunks=index["corpus_chunks"],
        load=lambda: True,
    )
    service.hybrid_searcher = SimpleNamespace(bm25_searcher=searcher)
    return service


def test_ac11_falls_back_to_approved_fact_from_thong_tu_105_page_23():
    service = _service_with_runtime_corpus()
    answer, doc_id, doc_name, page = service._authoritative_score_answer(QUERY_AC11)
    assert answer is not None
    assert "4 điểm" in answer
    assert doc_id == "thông_tư_105"
    assert page == 23


def test_ac28_identity_answer_names_thong_tu_88():
    service = _service_with_runtime_corpus()
    answer, doc_id, doc_name, page = service._document_rule_answer(QUERY_AC28, [])
    assert answer is not None
    assert "Thông tư 88" in answer
    assert "88" in answer
    assert doc_id == "thông_tư_88"


def test_ac35_muc_i_answer_uses_tier_a_vision_table():
    service = _service_with_runtime_corpus()
    answer, doc_id, doc_name, page, tier = service._section_answer(QUERY_AC35, [])
    assert answer is not None
    # "thị lực" comes from the table row itself, not from the model.
    assert "thị lực" in answer
    assert doc_id == "thông_tư_105"
    assert page == 23
    assert tier == "A"


def test_ac75_exempt_list_section_answer_names_muc_iii():
    service = _service_with_runtime_corpus()
    chunks = service.hybrid_searcher.bm25_searcher.corpus_chunks
    answer, doc_id, doc_name, page, tier = service._section_answer(QUERY_AC75, chunks)
    assert answer is not None
    assert "Mục III" in answer
    assert doc_id == "thông_tư_105"


def test_ac76_exempt_list_document_answer_names_thong_tu_105():
    service = _service_with_runtime_corpus()
    chunks = service.hybrid_searcher.bm25_searcher.corpus_chunks
    answer, doc_id, doc_name, page, tier = service._section_answer(QUERY_AC76, chunks)
    assert answer is not None
    assert "Thông tư số 105" in answer
    assert doc_id == "thông_tư_105"


def test_ac67_timing_answer_includes_date_range_from_chunk():
    service = _service_with_runtime_corpus()
    chunks = service.hybrid_searcher.bm25_searcher.corpus_chunks
    answer, doc_id, doc_name, page = service._document_rule_answer(QUERY_AC67, chunks)
    assert answer is not None
    assert "01 tháng 11" in answer
    assert "31 tháng 12" in answer
    assert doc_id == "thông_tư_105"
    assert page == 8


def test_ac59_pulse_range_answer_uses_tt105_mach_row():
    service = _service_with_runtime_corpus()
    chunks = service.hybrid_searcher.bm25_searcher.corpus_chunks
    answer, doc_id, doc_name, page = service._candidate_score_answer(QUERY_AC59, chunks)
    assert answer is not None
    assert "3 điểm" in answer
    assert doc_id == "thông_tư_105"
    assert page == 38
