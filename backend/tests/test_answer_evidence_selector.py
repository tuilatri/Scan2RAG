from app.grounding.answer_evidence_selector import (
    apply_document_page_guard,
    apply_page_anchor_guard,
    has_table_intent,
    select_cited_evidence,
)

VDHN_88_CHUNK = {
    "id": "thông_tư_88_table_p29",
    "document_id": "thông_tư_88",
    "document_name": "Văn bản hợp nhất 88/VBHN-BQP (Thông tư 88)",
    "page_number": 29,
    "page_numbers": [29],
    "is_table": True,
    "source_tier": "A",
}

TT105_CHUNK = {
    "id": "thông_tư_105_table_p23",
    "document_id": "thông_tư_105",
    "document_name": "Thông tư 105",
    "page_number": 23,
    "page_numbers": [23],
    "is_table": True,
    "source_tier": "A",
}

GUIDANCE_CHUNK = {
    "id": "hướng_dẫn_cục_quân_y_rule_eligibility",
    "document_id": "hướng_dẫn_cục_quân_y",
    "document_name": "Hướng dẫn Cục quân y",
    "page_number": 1,
    "page_numbers": [1],
    "is_table": False,
    "source_tier": "A",
}


def test_selects_when_answer_uses_vbhn_alias():
    chunks = [TT105_CHUNK, VDHN_88_CHUNK]
    selected = select_cited_evidence(
        "Theo VBHN 88, Trang 29, cận thị từ -4D đến dưới -5D chấm 5 điểm.",
        chunks,
    )
    assert [chunk["id"] for chunk in selected] == [
        "thông_tư_88_table_p29"
    ]


def test_does_not_select_wrong_page_from_correct_document():
    selected = select_cited_evidence(
        "Theo VBHN 88, Trang 30, cận thị chấm 5 điểm.",
        [VDHN_88_CHUNK],
    )
    assert selected == []


def test_falls_back_to_one_chunk_when_answer_has_no_page():
    selected = select_cited_evidence(
        "Theo VBHN 88, cận thị từ -4D đến dưới -5D chấm 5 điểm.",
        [TT105_CHUNK, VDHN_88_CHUNK],
    )
    assert [chunk["id"] for chunk in selected] == [
        "thông_tư_88_table_p29"
    ]


def test_guard_reorders_explicitly_named_document_first():
    candidates = [TT105_CHUNK, VDHN_88_CHUNK]
    guarded = apply_document_page_guard(
        "Cận thị từ -4D đến dưới -5D theo TT 105 chấm mấy điểm?",
        candidates,
    )
    assert [chunk["id"] for chunk in guarded] == [
        "thông_tư_105_table_p23",
        "thông_tư_88_table_p29",
    ]


def test_guard_never_drops_chunks_without_document_token():
    candidates = [TT105_CHUNK, VDHN_88_CHUNK, GUIDANCE_CHUNK]
    guarded = apply_document_page_guard(
        "Bệnh cận thị nằm ở mục mấy của bảng phụ lục?",
        candidates,
    )
    assert {chunk["id"] for chunk in guarded} == {
        chunk["id"] for chunk in candidates
    }


def test_guard_keeps_expected_pages_when_query_has_no_document_token():
    candidates = [TT105_CHUNK, VDHN_88_CHUNK, GUIDANCE_CHUNK]
    queries = [
        "Bệnh cận thị nằm ở mục mấy của bảng phụ lục?",
        "Mục I của phụ lục tiêu chuẩn sức khỏe quy định về gì?",
        "loạn thị có phải đi nghĩa vụ quân sự không",
    ]
    for query in queries:
        guarded = apply_document_page_guard(query, candidates)
        assert {chunk["id"] for chunk in guarded} == {
            chunk["id"] for chunk in candidates
        }
        assert TT105_CHUNK in guarded
        assert VDHN_88_CHUNK in guarded


def test_guard_cannot_invent_missing_document():
    guarded = apply_document_page_guard(
        "Cận thị theo Thông tư 105 chấm mấy điểm?",
        [VDHN_88_CHUNK],
    )
    assert [chunk["id"] for chunk in guarded] == [
        "thông_tư_88_table_p29"
    ]


def test_table_intent_detection():
    assert has_table_intent("Bệnh cận thị nằm ở mục mấy của bảng phụ lục?")
    assert not has_table_intent("Thời tiết hôm nay thế nào?")


def test_page_anchor_guard_keeps_earliest_page():
    candidates = [
        {
            "id": "thông_tư_88_table_p48",
            "document_id": "thông_tư_88",
            "page_number": 48,
            "content": "Mức điểm tối đa là 6 (trang 48).",
        },
        {
            "id": "thông_tư_88_table_p23",
            "document_id": "thông_tư_88",
            "page_number": 23,
            "content": "Mức điểm tối đa là 6 (trang 23).",
        },
    ]
    guarded = apply_page_anchor_guard(
        "Mức điểm tối đa trong bảng phụ lục là bao nhiêu trang?", candidates
    )
    # Earliest page (23) should come first
    assert [chunk["id"] for chunk in guarded] == [
        "thông_tư_88_table_p23",
        "thông_tư_88_table_p48",
    ]


def test_page_anchor_guard_no_op_when_no_page_keyword():
    candidates = [
        {
            "id": "thông_tư_88_table_p48",
            "document_id": "thông_tư_88",
            "page_number": 48,
            "content": "Mức điểm tối đa là 6.",
        },
    ]
    guarded = apply_page_anchor_guard(
        "Thời tiết hôm nay thế nào?", candidates
    )
    assert [chunk["id"] for chunk in guarded] == ["thông_tư_88_table_p48"]


def test_page_anchor_guard_single_document_unchanged():
    candidates = [
        {
            "id": "thông_tư_88_table_p23",
            "document_id": "thông_tư_88",
            "page_number": 23,
            "content": "Mức điểm tối đa là 6 (trang 23).",
        },
    ]
    guarded = apply_page_anchor_guard(
        "Mức điểm tối đa trong bảng phụ lục là bao nhiêu trang?", candidates
    )
    assert [chunk["id"] for chunk in guarded] == ["thông_tư_88_table_p23"]
