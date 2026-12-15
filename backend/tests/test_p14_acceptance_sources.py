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
QUERY_AC61 = "Công dân cận thị từ -3D đến dưới -4D và BMI 17,9 thì sao?"
QUERY_AC63 = "Tăng huyết áp độ 2 hơn độ 1 bao nhiêu điểm?"
QUERY_AC64 = (
    "Công dân nam và nữ nhập ngũ được tuyển chọn theo sức khỏe loại mấy?"
)
QUERY_AC77 = "Thông tư 105/2023/TT-BQP được ban hành ngày nào?"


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
    # "thị lực" comes from the table row itself, not from the model.  The
    # check is case-insensitive because heading casing differs between the
    # canonical-DOCX row ("thị lực", current corpus) and the VL block
    # ("Thị lực", P57 attempt rolled back); provenance (tier A, page 23)
    # is unchanged either way.
    assert "thị lực" in answer.lower()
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


def test_ac61_decision_answer_citation_matches_answer_text():
    service = _service_with_runtime_corpus()
    answer, doc_id, doc_name, page = service._deterministic_decision_answer(QUERY_AC61)
    assert answer is not None
    assert "không gọi nhập ngũ" in answer
    assert "BMI" in answer
    assert "[Hướng dẫn Cục quân y, Trang 2]" in answer
    assert doc_id == "hướng_dẫn_cục_quân_y"
    assert doc_name == "Hướng dẫn Cục quân y"
    assert page == 2


def test_ac63_comparative_query_skips_single_row_and_differences_grades():
    service = _service_with_runtime_corpus()
    assert service._medical_row_answer(QUERY_AC63) is None
    chunks = service.hybrid_searcher.bm25_searcher.corpus_chunks
    answer, doc_id, doc_name, page = service._candidate_score_answer(QUERY_AC63, chunks)
    assert answer is not None
    assert "hơn độ 1" in answer
    assert "1 điểm" in answer
    assert doc_id == "thông_tư_105"
    assert page == 37


def test_ac64_enlistment_answer_uses_current_circular_chunk():
    service = _service_with_runtime_corpus()
    chunks = service.hybrid_searcher.bm25_searcher.corpus_chunks
    answer, doc_id, doc_name, page = service._document_rule_answer(QUERY_AC64, chunks)
    assert answer is not None
    assert "loại 1" in answer and "loại 2" in answer and "loại 3" in answer
    assert doc_id == "hướng_dẫn_cục_quân_y"
    assert page == 1


def test_ac77_issuance_answer_uses_page1_place_date_via_corpus_fallback():
    service = _service_with_runtime_corpus()
    answer, doc_id, doc_name, page = service._document_rule_answer(QUERY_AC77, [])
    assert answer is not None
    assert "06 tháng 12 năm 2023" in answer
    assert doc_id == "thông_tư_105"
    assert page == 1


def _synthetic_vl_candidates():
    return [
        {
            "id": "thong_tu_105_table_p23_w2",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "content": (
                "| 2 | Cận thị: |  |\n"
                "|  | - Cận thị từ - 4D đến dưới - 5D | 5 |\n"
            ),
        },
        {
            "id": "thong_tu_105_table_p23_w4",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "content": (
                "| 4 | Loạn thị: | - |\n"
                "|  | Sinh lý hoặc < 1D | 2 |\n"
                "|  | ≥ 1D | 3 |\n"
            ),
        },
    ]


def test_compound_diopter_query_answers_each_condition():
    """Owner test Q1 shape: two conditions in one question must both be
    answered with their own band scores instead of one invented total."""
    service = _service_with_runtime_corpus()
    result = service._candidate_score_answer(
        "Cận thị -4,5 độ và loạn thị 2D: mỗi tật mấy điểm?",
        _synthetic_vl_candidates(),
    )
    assert result is not None
    answer, doc_id, doc_name, page = result
    assert "5 điểm" in answer and "3 điểm" in answer
    assert doc_id == "thông_tư_105" and page == 23


def test_compound_two_astigmatism_values_answer_each_threshold():
    service = _service_with_runtime_corpus()
    result = service._candidate_score_answer(
        "Loạn thị sinh lý 0,9D khác loạn thị đúng 1D bao nhiêu điểm?",
        _synthetic_vl_candidates(),
    )
    assert result is not None
    answer, doc_id, doc_name, page = result
    assert "2 điểm" in answer and "3 điểm" in answer


def test_build_citations_dedupes_windows_of_one_node():
    service = _service_with_runtime_corpus()
    chunks = [
        {"id": "thong_tu_105_chunk_0863_w1", "document_id": "thông_tư_105",
         "document_name": "Thông tư 105", "breadcrumb": "TT105 > Bảng",
         "page_number": 23, "is_table": True, "rerank_score": 2.1,
         "content": "Cận thị đã phẫu thuật"},
        {"id": "thong_tu_105_chunk_0863_w2", "document_id": "thông_tư_105",
         "document_name": "Thông tư 105", "breadcrumb": "TT105 > Bảng",
         "page_number": 23, "is_table": True, "rerank_score": 2.0,
         "content": "Viễn thị đã phẫu thuật"},
        {"id": "thong_tu_106_chunk_0145", "document_id": "thông_tư_106",
         "document_name": "Thông tư 106", "breadcrumb": "TT106 > Điều 1",
         "page_number": 5, "is_table": False,
         "content": "Thị lực không kính"},
    ]
    citations = service._build_citations(chunks)
    assert [c["id"] for c in citations] == [
        "thong_tu_105_chunk_0863_w1",
        "thong_tu_106_chunk_0145",
    ]
    assert citations[0]["rerank_score"] == 2.1
    assert citations[1]["rerank_score"] is None  # deterministic: no fake 0.00
