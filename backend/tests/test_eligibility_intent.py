from unittest.mock import Mock

from app.graph.eligibility_graph import EligibilityGraph
from app.services.qa_service import GroundedQAService


def _service():
    return GroundedQAService(
        hybrid_searcher=Mock(), reranker=Mock(), model_router=Mock(), corpus_graph=Mock()
    )


def test_eligibility_intent_detection():
    assert GroundedQAService._has_eligibility_intent("viễn thị có phải đi nghĩa vụ quân sự không")
    assert GroundedQAService._has_eligibility_intent("loạn thị có được tạm hoãn không")
    assert not GroundedQAService._has_eligibility_intent("cận thị -3D đến -4D mấy điểm")


def test_bmi_classification_is_eligibility_intent():
    assert GroundedQAService._has_eligibility_intent("BMI trên 29,9 bị xếp loại mấy?")
    assert GroundedQAService._has_eligibility_intent(
        "Chỉ số BMI lớn hơn 29,9 có đạt tiêu chuẩn không?"
    )


def test_visual_acuity_query_reaches_canonical_refraction_facts():
    query = "Thị lực mắt phải 10/10, tổng thị lực 2 mắt 18/10 được mấy điểm?"
    assert EligibilityGraph.condition_kind(query) == "refraction"
    assert EligibilityGraph.build().supporting_facts(query)


def test_sanitize_chunks_repairs_ocr_before_prompt():
    chunks = GroundedQAService._sanitize_chunks([{
        "content": "ThềElực 2 mắt 18/10; khỏng đạt",
        "breadcrumb": "bềExếp loại",
    }])
    assert "thị lực 2 mắt 18/10" in chunks[0]["content"]
    assert "không đạt" in chunks[0]["content"]
    assert chunks[0]["breadcrumb"] == "bị xếp loại"


def test_repair_answer_fixes_mojibake_but_keeps_numbers():
    result = GroundedQAService._repair_answer(
        "ChềEsềE BMI trên 29,9 bềEsửa đổi; khỏng đạt 18/10"
    )
    assert "chỉ số BMI" in result
    assert "bị sửa đổi" in result
    assert "không đạt" in result
    assert "29,9" in result and "18/10" in result


def test_visual_acuity_fact_matches_canonical_row():
    qa = _service()
    fact = qa._visual_acuity_fact(
        "Thị lực mắt phải 10/10, tổng thị lực 2 mắt 18/10 được mấy điểm?"
    )
    assert fact is not None
    assert int(float(fact["value"])) == 2


def test_deterministic_multi_condition_answer_does_not_invent_loi_thi():
    qa = _service()
    query = "thế cận thị 3 độ và loạn thị 3 độ và BMI hơn 30 thì sao?"
    answer, doc_id, _doc_name, page = qa._deterministic_decision_answer(query)
    assert "không gọi nhập ngũ" in answer
    assert "cận thị 3 độ" in answer
    assert "BMI" in answer and "30" in answer
    # Wording changed 2026-12-24 (step 2a): no internal layer names.
    # 2026-12-26 (canonical 2b): the astigmatism facts are signed, so the
    # compound answer no longer carries the "undetermined score" note for a
    # level the system can now grade. The anti-invention invariant stands:
    # the answer concludes the disqualification and never states an invented
    # astigmatism score (scored decisions stay out of the eligibility note).
    assert "chưa xác định được mức điểm" not in answer
    assert "loạn thị" not in answer.lower()
    assert "canonical" not in answer.lower()
    assert "không cho điểm" not in answer
    assert page == 2
    assert doc_id == "hướng_dẫn_cục_quân_y"


def test_deterministic_decision_answer_is_one_line_with_page():
    qa = _service()
    answer = qa._deterministic_decision_answer(
        "viễn thị có phải đi nghĩa vụ quân sự không"
    )
    assert answer is not None
    answer, _doc_id, _doc_name, page = answer
    assert "không gọi nhập ngũ" in answer
    assert "Trang 2" in answer
    assert page == 2


def test_cited_chunks_keep_only_referenced_document_and_page():
    answer = "Không gọi nhập ngũ [Hướng dẫn Cục quân y, Trang 2]."
    chunks = [
        {"document_name": "Hướng dẫn Cục quân y", "page_number": 2},
        {"document_name": "Hướng dẫn Cục quân y", "page_number": 4},
        {"document_name": "Thông tư 105", "page_number": 23},
    ]
    cited = GroundedQAService._cited_chunks(answer, chunks)
    assert len(cited) == 1
    assert cited[0]["page_number"] == 2


def test_graph_candidates_show_official_document_name_not_source_tool():
    qa = _service()
    qa.corpus_graph.supporting_chunks.return_value = []
    chunks = qa._graph_candidates(
        "Thị lực mắt phải 10/10, tổng thị lực 2 mắt 18/10 được mấy điểm?"
    )
    assert any(chunk["document_name"] == "Thông tư 105" for chunk in chunks)
    assert all("VietNamOCR" not in str(chunk["document_name"]) for chunk in chunks)
    assert all("Canonical DOCX" not in str(chunk["breadcrumb"]) for chunk in chunks)


def test_visual_acuity_deterministic_answer_uses_canonical_value():
    qa = _service()
    result = qa._visual_acuity_answer(
        "Thị lực mắt phải 10/10, tổng thị lực 2 mắt 18/10 được mấy điểm?"
    )
    assert result is not None
    assert "= 2 điểm" in result[0]


def test_deterministic_document_answers():
    first = GroundedQAService._deterministic_document_answer(
        "Hướng dẫn cục quân y ban hành kèm theo văn bản nào?"
    )
    assert first is not None
    assert "88/VBHN-BQP" in first[0] and "Thông tư 88" in first[0]
    second = GroundedQAService._deterministic_document_answer(
        "Chỉ số BMI được quy định trong văn bản nào?"
    )
    assert second is not None
    assert "Hướng dẫn Cục quân y" in second[0]


def test_bmi_value_question_answers_not_scored():
    """Step 17: the bare value question 'BMI mấy điểm' now gets the grounded
    'không được chấm điểm' answer (HD Cục Quân y p4: BMI is a separate
    criterion, never scored) instead of falling through to the LLM."""
    result = GroundedQAService._deterministic_document_answer(
        "BMI 25 được tính mấy điểm?"
    )
    assert result is not None
    assert "không được chấm điểm" in result[0]


def test_bmi_narrowed_fix_does_not_touch_ac21():
    """Negative pin: AC-21 ('BMI nhỏ hơn 18,0 bị loại hay được chấm điểm?')
    uses 'chấm điểm', not a value-ask word, so the narrowed BMI branch must
    NOT fire on it - its route stays owned by the eligibility path. This is
    the collision the narrowed (value-ask-only) fix was designed to avoid."""
    result = GroundedQAService._deterministic_document_answer(
        "Chỉ số BMI nhỏ hơn 18,0 bị loại hay được chấm điểm?"
    )
    if result is not None:
        assert "không được chấm điểm trong bảng phân loại" not in result[0]


def test_augment_keeps_canonical_decision_evidence():
    qa = _service()
    qa.hybrid_searcher.search.return_value = [{"id": "extra"}]
    qa.reranker.rerank.return_value = [{"id": "extra"}]
    top = [{"id": "decision-bmi"}] + [{"id": f"t{i}"} for i in range(5)]
    result = qa._augment_with_normalized_query("q", "normalized", top, 15, 5)
    assert any(chunk["id"] == "decision-bmi" for chunk in result)


def test_graph_candidates_normalize_payload():
    qa = _service()
    qa.corpus_graph.supporting_chunks.return_value = [
        {
            "chunk_id": "rule-p2",
            "content": "Không gọi nhập ngũ",
            "document_id": "hướng_dẫn_cục_quân_y",
            "document_name": "Hướng dẫn Cục quân y",
            "breadcrumb": "Trang 2",
            "page_numbers": [2],
        }
    ]
    chunks = qa._graph_candidates("viễn thị có phải đi không")
    rule_chunk = next(chunk for chunk in chunks if chunk["id"] == "rule-p2")
    assert rule_chunk["page_number"] == 2
    assert any(str(chunk["id"]).startswith("decision-") for chunk in chunks)
    qa.corpus_graph.supporting_chunks.assert_called_once()


def test_score_intent_detection():
    assert GroundedQAService._has_score_intent("cận thị -3D đến -4D mấy điểm")
    assert not GroundedQAService._has_score_intent("cận thị có phải đi không")


def test_graph_candidates_include_canonical_fact_and_decision():
    qa = _service()
    qa.corpus_graph.supporting_chunks.return_value = []
    qa.eligibility_graph = Mock()
    qa.eligibility_graph.supporting_facts.return_value = [{
        "id": "docx_f1", "condition": "Viễn thị +3D", "value": 5,
        "document_id": "thông_tư_105", "document_name": "TT105", "page": 23,
    }]
    qa.eligibility_graph.decide.return_value = {
        "decided": True, "condition": "refraction",
        "conclusion": "không gọi nhập ngũ", "reason": "viễn thị các mức độ",
        "version_note": "VBHN 88 ưu tiên",
    }
    chunks = qa._graph_candidates("viễn thị có phải đi không")
    ids = [chunk["id"] for chunk in chunks]
    assert "docx_f1" in ids
    assert any(item.startswith("decision-") for item in ids)
    assert any(chunk["page_number"] == 2 for chunk in chunks)


def test_chain_summary_appends_canonical_docx_graph():
    qa = _service()
    qa.corpus_graph.summaries_for.return_value = []
    qa.eligibility_graph = Mock()
    qa.eligibility_graph.summary.return_value = "CANONICAL RULE CHAIN (DOCX source): - rule"
    result = qa._with_chain_summary("BASE", "viễn thị có phải đi không")
    assert "CANONICAL RULE CHAIN (DOCX source)" in result
    assert result.startswith("BASE")


def test_merge_graph_chunks_dedups():
    top = [{"id": "a"}, {"id": "b"}]
    graph = [{"id": "b"}, {"id": "c"}]
    merged = GroundedQAService._merge_graph_chunks(top, graph)
    assert [chunk["id"] for chunk in merged] == ["a", "b", "c"]
