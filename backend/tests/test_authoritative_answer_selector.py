from app.grounding.authoritative_answer_selector import (
    _diopter_values,
    document_ids_from_query,
    is_bmi_query,
    is_consolidated_replacement_query,
    is_current_legal_basis_query,
    is_max_score_query,
    is_medical_exam_timing_query,
    is_section_topic_query,
    is_table_row_rule_query,
    is_vision_score_addition_query,
    is_vision_score_query,
    restrict_to_documents,
    select_bmi_evidence,
    select_condition_fact,
    select_document_identity_evidence,
    select_document_scope_evidence,
    select_enlistment_class_evidence,
    select_exempt_registration_evidence,
    select_issuance_date_evidence,
    select_legal_fact_evidence,
    select_max_score_evidence,
    select_medical_exam_timing_evidence,
    select_named_section_topic_evidence,
    select_row_rule_evidence,
    select_muc_i_vision_topic_evidence,
    select_score_fact,
    select_score_from_candidates,
    select_section_evidence,
    select_vision_score_addition_evidence,
    select_vision_score_evidence,
)

MYOPIA_FACT = {
    "id": "docx_tt105_p23_001",
    "document_id": "thông_tư_105",
    "page": 23,
    "condition": "- Cận thềEtừ - 4D đến dừới - 5D",
    "value": 5,
}

HYPEROPIA_FACT = {
    "id": "docx_tt105_p23_002",
    "document_id": "thông_tư_105",
    "page": 23,
    "condition": "- ViềE thềEtừ + 1,5D đến dừới + 3D",
    "value": 4,
}

TT88_CHUNK = {
    "id": "thông_tư_88_table_p29",
    "document_id": "thông_tư_88",
    "page_number": 29,
}

TT105_CHUNK = {
    "id": "thông_tư_105_table_p23",
    "document_id": "thông_tư_105",
    "page_number": 23,
}

TT105_P23_TABLE = {
    "id": "thông_tư_105_chunk_0863_w1",
    "document_id": "thông_tư_105",
    "page_number": 23,
    "is_table": True,
    "breadcrumb": "Thông tư 105 > Chương V > Mục II > Bảng phụ lục tiêu chuẩn sức khỏe (Trang 23)",
    "content": (
        "| TT | Bệnh tật | Điêm |\n"
        "| --- | --- | --- |\n"
        "| 1 | Thi luc: .: |  |\n"
        "| 1.1 | Thi luc (không kính): |  |\n"
        "| 10/10 | 19/10 | 1 |\n"
        "| 10/10 | 18/10 | 2 |\n"
        "| 9/10 | 17/10 | 3 |\n"
        "| 8/10 | 16/10 | 4 |\n"
        "| 6,7/10 | 13/10- 15/10 | 5 |\n"
        "| 1,2,3,4,5/10 | 6/10-12/10 | 6 |\n"
        "| 1.2 | Thi luc sau chinh kính | Cho điểm theo muc 1.1 |\n"
        "| và tǎng lên 1 điểm |  |  |"
    ),
}

TT105_P23_MAX_5_TABLE = {
    "id": "thông_tư_105_chunk_0863_w2",
    "document_id": "thông_tư_105",
    "page_number": 23,
    "is_table": True,
    "breadcrumb": "Thông tư 105 > Chương V > Mục II > Bảng phụ lục tiêu chuẩn sức khỏe (Trang 23)",
    "content": (
        "| TT | Bệnh tật | Điêm |\n"
        "| 10/10 | 19/10 | 1 |\n"
        "| 10/10 | 18/10 | 2 |\n"
        "| 9/10 | 17/10 | 3 |\n"
        "| 8/10 | 16/10 | 4 |\n"
        "| 6,7/10 | 13/10- 15/10 | 5 |\n"
    ),
}

TT88_P29_TABLE = {
    "id": "thông_tư_88_chunk_1101_w2",
    "document_id": "thông_tư_88",
    "page_number": 29,
    "is_table": True,
    "breadcrumb": "Thông tư 88 > Chương V > Mục I > Bảng phụ lục tiêu chuẩn sức khỏe (Trang 29)",
    "content": (
        "| 1.2 | Thi luc sau chinh kính | Cho điểm theo muc 1.1 |\n"
        "| và tǎng lên 1 điểm |  |  |"
    ),
}

TT88_P48_TABLE = {
    "id": "thông_tư_88_chunk_1151_w4",
    "document_id": "thông_tư_88",
    "page_number": 48,
    "is_table": True,
    "breadcrumb": "Thông tư 88 > Chương V > Mục I > Bảng phụ lục tiêu chuẩn sức khỏe (Trang 48)",
    "content": (
        "| 1 | Thi luc: .: |  |\n"
        "| 1,2,3,4,5/10 | 6/10-12/10 | 6 |\n"
    ),
}

NON_SCORE_TABLE = {
    "id": "thông_tư_88_chunk_disease",
    "document_id": "thông_tư_88",
    "page_number": 48,
    "is_table": True,
    "breadcrumb": "Thông tư 88 > Chương V > Mục I > Bệnh tật",
    "content": "| 1 | Bệnh tật | 6 |\n",
}

TT106_P8_FORM_TABLE = {
    "id": "thông_tư_106_chunk_0247_w1",
    "document_id": "thông_tư_106",
    "page_number": 8,
    "is_table": True,
    "breadcrumb": "Thông tư 106 > Điều 1 > Điều 2 > Điều 3 > Điều 4 > Bảng phụ lục tiêu chuẩn sức khỏe (Trang 8)",
    "content": (
        "| STT | NỘI DUNG | TÊN PHIẾU |\n"
        "| 1 | Mẫu 1 | Phiếu kiểm tra sức khỏe quân nhân dự bị |\n"
        "| 6 | Mẫu 6 | Phiếu sức khỏe tuyển sinh quân sự |\n"
    ),
}


def test_selects_exact_myopia_range():
    fact = select_score_fact(
        [MYOPIA_FACT, HYPEROPIA_FACT],
        "Cận thềEtừ -4D đến dừới -5D đừợc mấy điểm?",
    )
    assert fact == MYOPIA_FACT


def test_returns_none_when_document_not_requested_by_fact():
    fact = select_score_fact(
        [MYOPIA_FACT],
        "Cận thềEtừ -4D đến dừới -5D theo VBHN 88 chấm bao nhiêu điểm?",
        {"thông_tư_88"},
    )
    assert fact is None


def test_returns_none_when_facts_conflict():
    conflict_fact = {
        "id": "docx_conflict",
        "document_id": "thông_tư_105",
        "page": 23,
        "condition": "- Cận thềEtừ - 4D đến dừới - 5D",
        "value": 3,
    }
    fact = select_score_fact(
        [MYOPIA_FACT, conflict_fact],
        "Cận thềEtừ -4D đến dừới -5D đừợc mấy điểm?",
    )
    assert fact is None


def test_selects_condition_document_page_from_facts():
    group = select_condition_fact(
        [MYOPIA_FACT, HYPEROPIA_FACT],
        "Bệnh cận thềEnằm ềEmục mấy của bảng phụ lục?",
    )
    assert group is not None
    assert group["document_id"] == "thông_tư_105"
    assert group["page"] == 23


def test_condition_fact_returns_none_on_document_conflict():
    conflict = {
        "id": "docx_conflict_condition",
        "document_id": "thông_tư_88",
        "page": 29,
        "condition": "- Cận thềEtừ - 5D trở lên",
        "value": 6,
    }
    group = select_condition_fact(
        [MYOPIA_FACT, conflict],
        "Bệnh cận thềEnằm ềEmục mấy của bảng phụ lục?",
    )
    assert group is None


def test_section_anchor_uses_canonical_fact_page_and_breadcrumb():
    candidates = [
        {
            "id": "thông_tư_105_table_p23_w1",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "is_table": True,
            "breadcrumb": (
                "Thông từ 105 > Chừơng V > Mục II > "
                "Bảng phụ lục tiêu chuẩn sức khỏe (Trang 23)"
            ),
            "content": (
                "| TT | Bệnh tật | Điểm |\n"
                "| --- | --- | --- |\n"
                "| 2 | Cn thi: |  |\n"
                "| - Cn thi tù - 4D đn duói - 5D | 5 |  |\n"
            ),
        }
    ]
    evidence = select_section_evidence(
        "Bệnh cận thềEnằm ềEmục mấy của bảng phụ lục?",
        candidates,
        [MYOPIA_FACT, HYPEROPIA_FACT],
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 23
    assert evidence["section_label"] == "II"
    assert evidence["section_number"] == 2


def test_named_section_evidence_returns_topic_and_page():
    candidates = [
        {
            "id": "thông_tư_88_table_p29_w1",
            "document_id": "thông_tư_88",
            "page_number": 29,
            "is_table": True,
            "breadcrumb": (
                "Thông từ 88 > Chừơng V > Mục I > "
                "Bảng phụ lục tiêu chuẩn sức khỏe (Trang 29)"
            ),
            "content": (
                "| II. TIÊU CHUẨN |  |  |\n"
                "| --- | --- | --- |\n"
                "| 1 | Thi lực: |  |\n"
            ),
        }
    ]
    evidence = select_section_evidence(
        "Mục I của phụ lục tiêu chuẩn sức khỏe quy định về gì?",
        candidates,
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_88"
    assert evidence["page"] == 29
    assert evidence["section_label"] == "I"
    assert evidence["topic_source"] is not None


def test_section_evidence_joins_earliest_page_when_repeated():
    candidates = [
        {
            "id": "thông_tư_88_table_p30_w1",
            "document_id": "thông_tư_88",
            "page_number": 30,
            "is_table": True,
            "breadcrumb": (
                "Thông từ 88 > Chừơng V > Mục I > "
                "Bảng phụ lục tiêu chuẩn sức khỏe (Trang 30)"
            ),
            "content": "| 1 | Thi lực: |  |\n",
        },
        {
            "id": "thông_tư_88_table_p29_w1",
            "document_id": "thông_tư_88",
            "page_number": 29,
            "is_table": True,
            "breadcrumb": (
                "Thông từ 88 > Chừơng V > Mục I > "
                "Bảng phụ lục tiêu chuẩn sức khỏe (Trang 29)"
            ),
            "content": "| 1 | Thi lực: |  |\n",
        },
    ]
    evidence = select_section_evidence(
        "Mục I của phụ lục tiêu chuẩn sức khỏe quy định về gì?",
        candidates,
    )
    assert evidence is not None
    assert evidence["page"] == 29
    assert evidence["document_id"] == "thông_tư_88"


def test_document_token_detection():
    assert document_ids_from_query("theo VBHN 88") == {"thông_tư_88"}
    assert document_ids_from_query("theo Thông từ 105") == {"thông_tư_105"}
    # Dataset queries may name the document by its underscored id.
    assert document_ids_from_query("theo thông_tư_105 trang 2") == {"thông_tư_105"}
    assert document_ids_from_query("theo thông_tư_88 trang 2") == {"thông_tư_88"}


def test_is_table_row_rule_query_detects_pointer_questions():
    assert is_table_row_rule_query("Cận thềEdừới -3D đừợc tính điểm theo mục nào?")
    assert is_table_row_rule_query("ViềE thềEđã phẫu thuật tính điểm ra sao?")
    assert not is_table_row_rule_query("Thời tiết hôm nay thế nào?")


def test_selects_legal_fact_evidence_for_process_rounds():
    candidates = [
        {
            "id": "thông_tư_88_round_w1",
            "document_id": "thông_tư_88",
            "page_number": 9,
            "content": "này và thực hiện theo 2 vòng: Khám thềElực",
        },
        {
            "id": "thông_tư_105_round_w1",
            "document_id": "thông_tư_105",
            "page_number": 7,
            "content": "này và thực hiện theo 2 vòng: Khám thềElực",
        },
    ]
    evidence = select_legal_fact_evidence(
        "Khám sức khỏe nghĩa vụ quân sự thực hiện theo mấy vòng?",
        candidates,
    )
    assert evidence is not None
    assert evidence["answer_value"] == "2 vòng"
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 7


def test_legal_fact_evidence_returns_none_on_conflict():
    candidates = [
        {
            "id": "thông_tư_105_round_w1",
            "document_id": "thông_tư_105",
            "page_number": 7,
            "content": "thực hiện theo 2 vòng",
        },
        {
            "id": "thông_tư_105_round_w2",
            "document_id": "thông_tư_105",
            "page_number": 9,
            "content": "thực hiện theo 3 vòng",
        },
    ]
    assert select_legal_fact_evidence(
        "Khám sức khỏe nghĩa vụ quân sự thực hiện theo mấy vòng?",
        candidates,
    ) is None


def test_legal_fact_evidence_returns_none_when_not_round_query():
    assert select_legal_fact_evidence(
        "Thời tiết hôm nay thế nào?",
        [{"content": "2 vòng"}],
    ) is None


def test_selects_consolidated_document_identity_evidence():
    evidence = select_document_identity_evidence(
        "Văn bản hợp nhất 88 thay thế hoàn toàn Thông từ 105 phải không?"
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_88"
    assert evidence["page"] == 1
    assert evidence["related_document_id"] == "thông_tư_105"


def test_document_identity_evidence_refuses_unrelated_query():
    assert select_document_identity_evidence(
        "Thời tiết hôm nay thế nào?"
    ) is None


def test_diopter_values_ignore_words_starting_with_d():
    folded = (
        "can thi tu -3d den duoi -4d trong van ban hop nhat 88 duoc may diem"
    )
    assert _diopter_values(folded) == ["3", "4"]


def test_current_legal_basis_query_identity():
    query = (
        "Căn cứ pháp lý hiện hành cho tiêu chuẩn sức khỏe là văn bản nào?"
    )
    assert is_current_legal_basis_query(query)
    evidence = select_document_identity_evidence(query)
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_88"
    assert evidence["basis_kind"] == "current_legal_basis"


def test_current_legal_basis_query_does_not_match_article_question():
    query = "Căn cứ pháp lý hiện hành của Điều 3 là gì?"
    assert not is_current_legal_basis_query(query)
    assert select_document_identity_evidence(query) is None


# --- step 15 slice 3: temporal/validity gap fixes -------------------------


def test_consolidated_replacement_recognises_vbhn_abbreviation():
    """TV-04: the abbreviated 'VBHN 88' must hit the consolidated-replacement
    matcher (it used to slip through to the generic TT105 status branch and
    get a non-sequitur about TT106)."""
    assert is_consolidated_replacement_query(
        "VBHN 88 thay thế hoàn toàn Thông tư 105 phải không?"
    )
    assert is_consolidated_replacement_query(
        "VBHN-BQP 88 có thay thế Thông tư 105 không?"
    )


def test_consolidated_replacement_still_requires_replacement_shape():
    """Negative pin: 'vbhn' alone is not enough - the query must still ask
    about replacing TT105, or it must not be swallowed."""
    assert not is_consolidated_replacement_query("VBHN 88 là gì?")
    assert not is_consolidated_replacement_query("VBHN 88 ban hành ngày nào?")


def test_current_legal_basis_catches_governing_document_paraphrase():
    """TV-05: the 'hiện nay văn bản nào quy định ... sức khỏe' paraphrase is
    routed through the SAME current_legal_basis branch as AC-28."""
    query = "Hiện nay văn bản nào quy định tiêu chuẩn sức khỏe nghĩa vụ quân sự?"
    assert is_current_legal_basis_query(query)
    evidence = select_document_identity_evidence(query)
    assert evidence is not None
    assert evidence["basis_kind"] == "current_legal_basis"
    assert evidence["document_id"] == "thông_tư_88"


def test_current_legal_basis_paraphrase_does_not_swallow_score_questions():
    """Negative pin: the expansion is anchored on the health topic AND a
    'văn bản nào' governing-document shape - score/content questions stay out."""
    assert not is_current_legal_basis_query("Cận thị hiện nay được mấy điểm?")
    assert not is_current_legal_basis_query("BMI hiện hành tính mấy điểm?")
    assert not is_current_legal_basis_query("Khám sức khỏe hiện nay ở trang nào?")
    assert not is_current_legal_basis_query("Tiêu chuẩn sức khỏe hiện hành là gì?")


def test_section_topic_query_requires_appendix_and_section():
    assert is_section_topic_query(
        "Mục I của phụ lục tiêu chuẩn sức khỏe quy định về gì?"
    )
    assert not is_section_topic_query("Mục I quy định về gì?")
    assert not is_section_topic_query("Phụ lục tiêu chuẩn sức khỏe là gì?")


def _muc_i_table(doc_id: str, page: int, tier: str, marker: str) -> dict:
    return {
        "id": f"{doc_id}_chunk_table_{page}",
        "document_id": doc_id,
        "breadcrumb": f"Thông tư > Chương V > Bảng phụ lục tiêu chuẩn sức khỏe (Trang {page})",
        "page_number": page,
        "content": "| TT | Bệnh tật | Điểm |\n| 1.1 | " + marker + " (không kính): |  |",
        "metadata": {"source_tier": tier},
        "is_table": True,
    }


def test_muc_i_vision_topic_prefers_tier_a_table():
    candidates = [
        _muc_i_table("thông_tư_88", 29, "D", "thị lực"),
        _muc_i_table("thông_tư_105", 23, "A", "thị lực"),
    ]
    evidence = select_muc_i_vision_topic_evidence(
        "Mục I của phụ lục tiêu chuẩn sức khỏe quy định về gì?", candidates
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 23
    assert evidence["source_tier"] == "A"
    assert evidence["topic"] == "thị lực"


def test_muc_i_vision_topic_ignores_tables_without_the_term():
    candidates = [
        _muc_i_table("thông_tư_106", 32, "A", "Năm ......."),
        _muc_i_table("thông_tư_88", 29, "A", "Thi lc"),
    ]
    assert select_muc_i_vision_topic_evidence(
        "Mục I của phụ lục tiêu chuẩn sức khỏe quy định về gì?", candidates
    ) is None


def test_selects_document_scope_evidence_from_existing_chunk():
    candidates = [
        {
            "id": "ttft_105_p4",
            "document_id": "thông_tư_105",
            "page_number": 4,
            "content": "**Tiêu chuẩn phân loại theo Bệnh tật và các vấn đề sức khỏe**",
        }
    ]
    evidence = select_document_scope_evidence(
        "Danh sách bệnh tật loại trừ nghĩa vụ quân sự có trong văn bản nào?",
        candidates,
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 4


def test_document_scope_evidence_returns_none_without_document_chunk():
    assert select_document_scope_evidence(
        "Danh sách bệnh tật loại trừ nghĩa vụ quân sự có trong văn bản nào?",
        [{"content": "Bệnh tật", "document_id": "hừớng_dẫn_cục_quân_y"}],
    ) is None
    scoped = restrict_to_documents([TT105_CHUNK, TT88_CHUNK], {"thông_tư_88"})
    assert [chunk["id"] for chunk in scoped] == ["thông_tư_88_table_p29"]


def test_restrict_returns_original_when_named_document_missing():
    scoped = restrict_to_documents([TT105_CHUNK], {"thông_tư_88"})
    assert [chunk["id"] for chunk in scoped] == ["thông_tư_105_table_p23"]


def test_selects_score_from_malformed_vbhn_table():
    candidates = [
        {
            "id": "thông_tư_88_table_p29_w1",
            "document_id": "thông_tư_88",
            "page_number": 29,
            "content": (
                "| 2 | cận thềE |  |  |\n"
                "| - cận thềEduói - 3D | Cho điểm theo mc 1.2 |  |\n"
                "| - cận thềEtù - 3D đn duói - 4D | 4 |  |\n"
                "| - cận thềEtù - 4D đn duói - 5D | 5 |  |\n"
            ),
        }
    ]
    row = select_score_from_candidates(
        "Cận thềEtừ -4D đến dừới -5D theo VBHN 88 chấm bao nhiêu điểm?",
        candidates,
        {"thông_tư_88"},
    )
    assert row is not None
    assert row["document_id"] == "thông_tư_88"
    assert row["page"] == 29
    assert row["value"] == 5.0


def test_candidate_score_ignores_diopter_digits_in_condition_cell():
    """VL sub-item rows carry an empty TT cell ("|  | - Cận thị từ - 5D ...").

    The score must come from after the condition cell, not from the
    condition's own diopter digits (the "- 5D" would otherwise read as
    score 5 instead of the real score cell 6).
    """
    candidates = [
        {
            "id": "thong_tu_105_table_p23_w1",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "content": (
                "| TT | Bệnh tật | Điểm |\n"
                "| --- | --- | --- |\n"
                "| 2 | Cận thị: |  |\n"
                "|  | - Cận thị từ - 4D đến dưới - 5D | 5 |\n"
                "|  | - Cận thị từ - 5D trở lên | 6 |\n"
            ),
        }
    ]
    row = select_score_from_candidates(
        "Cận thị từ -5D trở lên chấm mấy điểm?",
        candidates,
        {"thông_tư_105"},
    )
    assert row is not None
    assert row["value"] == 6.0
    assert row["page"] == 23


def _vl_myopia_candidates():
    return [
        {
            "id": "thong_tu_105_table_p23_w2",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "content": (
                "| TT | Bệnh tật | Điểm |\n"
                "| --- | --- | --- |\n"
                "| 2 | Cận thị: |  |\n"
                "|  | - Cận thị từ - 3D đến dưới - 4D | 4 |\n"
                "|  | - Cận thị từ - 4D đến dưới - 5D | 5 |\n"
                "|  | - Cận thị từ - 5D trở lên | 6 |\n"
                "| 3 | Viễn thị: |  |\n"
                "|  | - Viễn thị từ + 1,5D đến dưới + 3D | 4 |\n"
                "|  | - Viễn thị từ + 3D đến dưới + 4D | 5 |\n"
            ),
        }
    ]


def test_candidate_score_containment_for_single_diopter_query():
    """AC-78 shape: "Cận thị -4,5 độ" (unit written as "độ", no band named).

    The value falls inside the [-4D, -5D) band, so the row's own score cell
    (5) must win — not the neighbouring "-5D trở lên" band (6) that the LLM
    grouped it into before this containment rule existed.
    """
    row = select_score_from_candidates(
        "Cận thị -4,5 độ được mấy điểm?",
        _vl_myopia_candidates(),
        {"thông_tư_105"},
    )
    assert row is not None
    assert row["value"] == 5.0
    assert row["page"] == 23


def test_candidate_score_containment_boundary_stays_exact():
    """The upper bound is exclusive: -5 độ belongs to the "-5D trở lên" row."""
    row = select_score_from_candidates(
        "Cận thị -5 độ được mấy điểm?",
        _vl_myopia_candidates(),
        {"thông_tư_105"},
    )
    assert row is not None
    assert row["value"] == 6.0


def test_candidate_score_containment_hyperopia():
    row = select_score_from_candidates(
        "Viễn thị +2 độ được mấy điểm?",
        _vl_myopia_candidates(),
        {"thông_tư_105"},
    )
    assert row is not None
    assert row["value"] == 4.0


def _vl_astigmatism_candidates():
    return [
        {
            "id": "thong_tu_105_table_p23_w4",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "content": (
                "| TT | Bệnh tật | Điểm |\n"
                "| --- | --- | --- |\n"
                "| 4 | Loạn thị: | - |\n"
                "|  | Sinh lý hoặc < 1D | 2 |\n"
                "|  | ≥ 1D | 3 |\n"
            ),
        }
    ]


def test_candidate_score_astigmatism_thresholds():
    low = select_score_from_candidates(
        "Loạn thị 0,9 độ được mấy điểm?",
        _vl_astigmatism_candidates(),
        {"thông_tư_105"},
    )
    assert low is not None and low["value"] == 2.0
    high = select_score_from_candidates(
        "Loạn thị 2D được mấy điểm?",
        _vl_astigmatism_candidates(),
        {"thông_tư_105"},
    )
    assert high is not None and high["value"] == 3.0
    boundary = select_score_from_candidates(
        "Loạn thị 1 độ được mấy điểm?",
        _vl_astigmatism_candidates(),
        {"thông_tư_105"},
    )
    assert boundary is not None and boundary["value"] == 3.0


def test_candidate_score_postop_query_defers_to_llm():
    """Post-op rows score by reference to another section; the numeric band
    matcher must not answer them (owner test: viễn +2D đã phẫu thuật)."""
    candidates = _vl_myopia_candidates()
    row = select_score_from_candidates(
        "Viễn thị +2D đã phẫu thuật được mấy điểm?",
        candidates,
        {"thông_tư_105"},
    )
    assert row is None


def _pulse_candidates():
    return [
        {
            "id": "thong_tu_105_table_p38_w1",
            "document_id": "thông_tư_105",
            "page_number": 38,
            "content": (
                "| 101 | Mạch (tình trạng mạch khi nghỉ, thường xuyên, tính bằng lần/phút): |  |  |\n"
                "| - 81 - 85 hoặc 57 - 59 | 2 |\n"
                "| - 86-90 hoặc 55 - 56 | 3 |\n"
            ),
        }
    ]


def test_candidate_score_pulse_single_value():
    """P60: a single pulse value falls into exactly one band row."""
    for query, expected in (
        ("Mạch 85 lần/phút được mấy điểm?", 2.0),
        ("Mạch 86 lần/phút được mấy điểm?", 3.0),
        ("Mạch 58 lần/phút được mấy điểm?", 2.0),
    ):
        row = select_score_from_candidates(
            query, _pulse_candidates(), {"thông_tư_105"}
        )
        assert row is not None and row["value"] == expected, query


def test_candidate_score_returns_none_on_conflicting_rows():
    candidates = [
        {
            "id": "thông_tư_88_table_p29_w1",
            "document_id": "thông_tư_88",
            "page_number": 29,
            "content": "| - cận thềEtù - 4D đn duói - 5D | 5 |  |",
        },
        {
            "id": "thông_tư_88_table_p29_w2",
            "document_id": "thông_tư_88",
            "page_number": 29,
            "content": "| - cận thềEtù - 4D đn duói - 5D | 3 |  |",
        },
    ]
    row = select_score_from_candidates(
        "Cận thềEtừ -4D đến dừới -5D theo VBHN 88 chấm bao nhiêu điểm?",
        candidates,
        {"thông_tư_88"},
    )
    assert row is None


def test_candidate_score_collapses_duplicate_pages_same_row():
    candidates = [
        {
            "id": "thông_tư_88_table_p29_w1",
            "document_id": "thông_tư_88",
            "page_number": 29,
            "content": "| - cận thềEtừ - 5D tr lên |  | 6 |",
        },
        {
            "id": "thông_tư_105_table_p23_w1",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "content": "| - cận thềEtừ - 5D tr lên |  | 6 |",
        },
    ]
    row = select_score_from_candidates(
        "Cận thềEtừ -5D trềElên chấm mấy điểm?",
        candidates,
    )
    assert row is not None
    assert row["document_id"] == "thông_tư_105"
    assert row["page"] == 23
    assert row["value"] == 6.0


def test_row_rule_selects_muc_nao_from_existing_row():
    candidates = [
        {
            "id": "thông_tư_105_table_p23_w1",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "is_table": True,
            "breadcrumb": (
                "Thông từ 105 > Chừơng V > Mục II > "
                "Bảng phụ lục tiêu chuẩn sức khỏe (Trang 23)"
            ),
            "content": "| - cận thềEdui - 3D | Cho điểm theo mc 1.2 |  |",
        }
    ]
    evidence = select_row_rule_evidence(
        "Cận thềEdừới -3D đừợc tính điểm theo mục nào?",
        candidates,
    )
    assert evidence is not None
    assert evidence["row_rule"] == "1.2"
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 23


def test_row_rule_selects_phau_thuat_from_existing_row():
    candidates = [
        {
            "id": "thông_tư_105_table_p23_w1",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "is_table": True,
            "breadcrumb": (
                "Thông từ 105 > Chừơng V > Mục II > "
                "Bảng phụ lục tiêu chuẩn sức khỏe (Trang 23)"
            ),
            "content": "| - cận thềEđã phu thut | Cho điểm theo mc 1.1 |  |",
        }
    ]
    evidence = select_row_rule_evidence(
        "Cận thềEđã phẫu thuật tính điểm thế nào?",
        candidates,
    )
    assert evidence is not None
    assert evidence["row_rule"] == "1.1"
    assert evidence["document_id"] == "thông_tư_105"


def test_named_section_topic_uses_canonical_fact_page():
    candidates = [
        {
            "id": "thông_tư_88_table_p29_w1",
            "document_id": "thông_tư_88",
            "page_number": 29,
            "is_table": True,
            "breadcrumb": (
                "Thông từ 88 > Chừơng V > Mục I > "
                "Bảng phụ lục tiêu chuẩn sức khỏe (Trang 29)"
            ),
            "content": "| 1 | Thi lc: |  |",
        }
    ]
    evidence = select_named_section_topic_evidence(
        "Mục I của phụ lục tiêu chuẩn sức khỏe quy định vềEgì?",
        candidates,
        [{
            "document_id": "thông_tư_105",
            "page": 23,
            "condition": "Tổng thềElực 2 mắt ThềElực mắt phải - 10/10 19/10",
        }],
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 23
    assert evidence["section_label"] == "I"
    assert evidence["topic"] is not None


def test_candidate_score_respects_requested_document():
    candidates = [
        {
            "id": "thông_tư_105_table_p23_w1",
            "document_id": "thông_tư_105",
            "page_number": 23,
            "content": "| - cận thềEtù - 4D đn duói - 5D | 5 |  |",
        }
    ]
    row = select_score_from_candidates(
        "Cận thềEtừ -4D đến dừới -5D theo VBHN 88 chấm bao nhiêu điểm?",
        candidates,
        {"thông_tư_88"},
    )
    assert row is None


_VL_BP_CONTENT = (
    "| 100 | Bệnh tăng huyết áp: |  |\n"
    "|  | - Tăng huyết áp độ 1 | 4 |\n"
    "|  | - Tăng huyết áp độ 2 | 5 |\n"
    "|  | - Tăng huyết độ 3 | 6 |\n"
)


def _bp_candidate(content=_VL_BP_CONTENT):
    return [
        {
            "id": "thông_tư_105_table_p37",
            "document_id": "thông_tư_105",
            "page_number": 37,
            "content": content,
        }
    ]


def test_candidate_score_selects_hypertension_grade_rows():
    for query, expected in (
        ("Tăng huyết áp độ 1 được mấy điểm?", 4.0),
        ("Tăng huyết áp độ 2 được mấy điểm?", 5.0),
        ("Tăng huyết áp độ 3 được mấy điểm?", 6.0),
    ):
        row = select_score_from_candidates(query, _bp_candidate(), {"thông_tư_105"})
        assert row is not None, query
        assert row["value"] == expected
        assert row["document_id"] == "thông_tư_105"
        assert row["page"] == 37


def test_candidate_score_hypertension_none_on_conflict():
    candidates = _bp_candidate(
        "| - Tăng huyết áp độ 1 | 4 |\n| - Tăng huyết áp độ 1 | 5 |\n"
    )
    row = select_score_from_candidates(
        "Tăng huyết áp độ 1 được mấy điểm?", candidates, {"thông_tư_105"}
    )
    assert row is None


def test_candidate_score_hypertension_respects_document_scope():
    row = select_score_from_candidates(
        "Tăng huyết áp độ 1 theo VBHN 88 được mấy điểm?",
        _bp_candidate(),
        {"thông_tư_88"},
    )
    assert row is None


def test_candidate_score_bare_grade_without_hypertension_returns_none():
    row = select_score_from_candidates(
        "Độ 1 được mấy điểm?", _bp_candidate(), {"thông_tư_105"}
    )
    assert row is None


_TT105_MACH_CHUNK = {
    "id": "thông_tư_105_chunk_0985_w1",
    "document_id": "thông_tư_105",
    "page_number": 38,
    "content": (
        "| TT | Bệnh tật | Điểm |\n"
        "| --- | --- | --- |\n"
        "|  | - 60 - 80 | 1 |\n"
        "|  | - 81 - 85 hoặc 57 - 59 | 2 |\n"
        "|  | - 86 - 90 hoặc 55 - 56 | 3 |\n"
        "|  | - 91 - 99 | 4 |\n"
        "| 102 | Rối loạn dẫn truyền và nhịp tim: |  |\n"
    ),
}

_TT88_MACH_CHUNK = {
    "id": "thông_tư_88_chunk_1146_w5",
    "document_id": "thông_tư_88",
    "page_number": 43,
    "content": (
        "| TT | điểm |  |\n"
        "| --- | --- | --- |\n"
        "| 101 | mụch (tình trng mụch khi nghi, thuòng xuyên đu, tinh bǎng |  |\n"
        "| ln/phút): |  |  |\n"
        "| -60-80 |  |  |\n"
        "| 1 |  |  |\n"
        "| - 81 - 85 hoǎc 57 - 59 |  |  |\n"
        "| 2 |  |  |\n"
        "| - 86 - 90 hoǎc 55 - 56 |  |  |\n"
        "| 3 |  |  |\n"
    ),
}

_TT105_HA_CHUNK = {
    "id": "thông_tư_105_chunk_0984_w6",
    "document_id": "thông_tư_105",
    "page_number": 37,
    "content": (
        "| TT | Bệnh tật | Điểm |\n"
        "| --- | --- | --- |\n"
        "|  | - HA tôi thiếu: |  |\n"
        "|  | + ≤ 80 | 1 |\n"
        "|  | + 81 - 85 | 2 |\n"
        "|  | + 86 - 89 | 3 |\n"
        "|  | + 90 - 99 | 4 |\n"
    ),
}


def test_candidate_score_pulse_contained_range_selects_row():
    row = select_score_from_candidates(
        "Mạch 86-89 lần/phút được mấy điểm?",
        [_TT105_MACH_CHUNK],
        {"thông_tư_105"},
    )
    assert row is not None
    assert row["value"] == 3.0
    assert row["document_id"] == "thông_tư_105"
    assert row["page"] == 38


def test_candidate_score_pulse_same_score_across_documents_collapses():
    row = select_score_from_candidates(
        "Mạch 86-89 lần/phút được mấy điểm?",
        [_TT88_MACH_CHUNK, _TT105_MACH_CHUNK],
        None,
    )
    assert row is not None
    assert row["value"] == 3.0
    assert row["document_id"] == "thông_tư_105"
    assert row["page"] == 38


def test_candidate_score_pulse_81_85_both_documents_agree():
    row = select_score_from_candidates(
        "Mạch 81-85 lần/phút được mấy điểm?",
        [_TT88_MACH_CHUNK, _TT105_MACH_CHUNK],
        None,
    )
    assert row is not None
    assert row["value"] == 2.0
    assert row["document_id"] == "thông_tư_105"


def test_candidate_score_pulse_none_on_partial_overlap():
    row = select_score_from_candidates(
        "Mạch 84-88 lần/phút được mấy điểm?",
        [_TT105_MACH_CHUNK],
        {"thông_tư_105"},
    )
    assert row is None


def test_candidate_score_pulse_none_on_conflicting_scores():
    conflicting = dict(_TT88_MACH_CHUNK)
    conflicting["content"] = _TT88_MACH_CHUNK["content"].replace("| 3 |", "| 4 |")
    row = select_score_from_candidates(
        "Mạch 86-89 lần/phút được mấy điểm?",
        [_TT105_MACH_CHUNK, conflicting],
        None,
    )
    assert row is None


def test_candidate_score_pulse_skips_blood_pressure_rows():
    row = select_score_from_candidates(
        "Mạch 86-89 lần/phút được mấy điểm?",
        [_TT105_HA_CHUNK],
        {"thông_tư_105"},
    )
    assert row is None


def test_candidate_score_pulse_bare_range_without_mach_returns_none():
    row = select_score_from_candidates(
        "86-89 được mấy điểm?", [_TT105_MACH_CHUNK], {"thông_tư_105"}
    )
    assert row is None


def test_candidate_score_pulse_skips_disease_area_rows():
    chunk = {
        "id": "thông_tư_105_chunk_skin",
        "document_id": "thông_tư_105",
        "page_number": 46,
        "content": (
            "|  | - Nám da diện tích từ 50 - 100 cm² chưa có biến chứng, "
            "hoặc nám da lan tỏa | 3 |\n"
        ),
    }
    row = select_score_from_candidates(
        "Mạch 86-89 lần/phút được mấy điểm?", [chunk], {"thông_tư_105"}
    )
    assert row is None


_EXEMPT_PROSE_TT105 = {
    "id": "thông_tư_105_chunk_0173",
    "document_id": "thông_tư_105",
    "page_number": 5,
    "content": (
        "**Văn bản:** Thông tư 105 > Chương I > Điều 7 > Khoản 2\n\n"
        "những bệnh thuộc diện min đăng ký nghĩa vụ quân sự "
        "quy định ti mục III Phụ lục I ban hành kèm theo Thông tư này,"
    ),
}

_EXEMPT_PROSE_TT88 = {
    "id": "thông_tư_88_chunk_0214",
    "document_id": "thông_tư_88",
    "page_number": 6,
    "content": _EXEMPT_PROSE_TT105["content"],
}


def test_exempt_registration_selects_garbled_prose():
    for query in (
        "Danh sách bệnh thuộc diện miễn đăng ký NVQS nằm ở Mục mấy "
        "của Phụ lục Thông tư 105?",
        "Bệnh thuộc diện miễn đăng ký NVQS được quy định trong văn bản nào?",
    ):
        evidence = select_exempt_registration_evidence(query, [_EXEMPT_PROSE_TT105])
        assert evidence is not None, query
        assert evidence["document_id"] == "thông_tư_105"
        assert evidence["page"] == 5
        assert evidence["section_label"] == "III"
        assert evidence["section_number"] == 3
        assert evidence["exempt_registration"] is True


def test_exempt_registration_none_on_conflicting_labels():
    conflicting = dict(_EXEMPT_PROSE_TT105)
    conflicting["content"] = _EXEMPT_PROSE_TT105["content"].replace("mục III", "mục II")
    evidence = select_exempt_registration_evidence(
        "Danh sách bệnh thuộc diện miễn đăng ký NVQS nằm ở Mục mấy?",
        [_EXEMPT_PROSE_TT105, conflicting],
    )
    assert evidence is None


def test_exempt_registration_same_label_picks_earliest_page():
    evidence = select_exempt_registration_evidence(
        "Bệnh thuộc diện miễn đăng ký NVQS được quy định trong văn bản nào?",
        [_EXEMPT_PROSE_TT88, _EXEMPT_PROSE_TT105],
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 5


def test_exempt_registration_none_for_other_queries():
    assert select_exempt_registration_evidence(
        "Bệnh thuộc diện miễn đăng ký NVQS được mấy điểm?",
        [_EXEMPT_PROSE_TT105],
    ) is None
    assert select_exempt_registration_evidence(
        "Cận thị từ -4D đến dưới -5D chấm mấy điểm?",
        [_EXEMPT_PROSE_TT105],
    ) is None


def test_is_vision_score_query_detects_vision_questions():
    assert is_vision_score_query("Loạn thị lực sau chỉnh kính cộng thêm 1 điểm?")
    assert is_vision_score_query("Thể lực từ -4D đến dưới -5D chấm mấy điểm?")
    assert not is_vision_score_query("Thời tiết hôm nay thế nào?")


def test_is_bmi_query_detects_bmi_boundary():
    assert is_bmi_query("Chỉ số BMI nhỏ hơn 18,0 không bị loại?")
    assert is_bmi_query("BMI dưới 18,0 được chấm điểm?")
    assert not is_bmi_query("Thể lực là gì?")


def test_is_medical_exam_timing_query_detects_timing():
    assert is_medical_exam_timing_query(
        "Thời gian khám sức khỏe nghĩa vụ quân sự quy định tại đâu?"
    )
    assert is_medical_exam_timing_query("Lịch khám sức khỏe nghĩa vụ quân sự?")
    assert not is_medical_exam_timing_query("BMI nhỏ hơn 18,0?")
    # Re-examination deadlines (Dieu 11, 10 days) are a different fact from
    # the annual exam window (Dieu 7): measured on hard-set v2 X1, where this
    # predicate matched a phuc-tra comparison and the selector preferred the
    # dated window chunk.
    assert not is_medical_exam_timing_query(
        "Thời gian khám phúc tra sức khỏe nghĩa vụ quân sự theo Thông tư 105 "
        "và Văn bản hợp nhất 88 có giống nhau không?"
    )
    assert not is_medical_exam_timing_query(
        "Theo thông_tư_105 trang 11, thời gian khám phúc tra sức khỏe hoàn thành trong bao lâu?"
    )


def test_select_vision_score_evidence_from_existing_chunk():
    candidates = [
        {
            "id": "thông_tư_88_table_p29",
            "document_id": "thông_tư_88",
            "page_number": 29,
            "content": "Lực thị lực sau chỉnh kính cộng thêm 1 điểm.",
        }
    ]
    evidence = select_vision_score_evidence(
        "Loạn thị lực sau chỉnh kính cộng thêm 1 điểm?", candidates
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_88"
    assert evidence["page"] == 29


def test_select_bmi_evidence_from_existing_chunk():
    candidates = [
        {
            "id": "hướng_dẫn_cục_quân_y_rule_eligibility",
            "document_id": "hướng_dẫn_cục_quân_y",
            "page_number": 1,
            "content": "Chỉ số BMI dưới 18,0 không bị loại mà được chấm điểm.",
        }
    ]
    evidence = select_bmi_evidence(
        "Chỉ số BMI nhỏ hơn 18,0 không bị loại?", candidates
    )
    assert evidence is not None
    assert evidence["document_id"] == "hướng_dẫn_cục_quân_y"
    assert evidence["page"] == 1


def test_select_medical_exam_timing_evidence_from_existing_chunk():
    candidates = [
        {
            "id": "thông_tư_105_p3",
            "document_id": "thông_tư_105",
            "page_number": 3,
            "content": "Thời gian khám sức khỏe nghĩa vụ quân sự quy định tại Điều 3 Khoản 2.",
        }
    ]
    evidence = select_medical_exam_timing_evidence(
        "Thời gian khám sức khỏe nghĩa vụ quân sự quy định tại đâu?", candidates
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 3


def test_vision_score_evidence_returns_none_when_not_match():
    assert select_vision_score_evidence(
        "Thời tiết hôm nay thế nào?",
        [{"document_id": "thông_tư_88", "content": "Lực thị lực"}],
    ) is None


def test_bmi_evidence_returns_none_when_not_match():
    assert select_bmi_evidence(
        "Thời tiết hôm nay thế nào?",
        [{"document_id": "hướng_dẫn_cục_quân_y", "content": "BMI"}],
    ) is None


def test_medical_exam_timing_evidence_returns_none_when_not_match():
    assert select_medical_exam_timing_evidence(
        "Thời tiết hôm nay thế nào?",
        [{"document_id": "thông_tư_105", "content": "Thời gian khám"}],
    ) is None


def test_is_medical_exam_timing_query_detects_place_question():
    assert is_medical_exam_timing_query(
        "Quy định về thời gian khám sức khỏe nghĩa vụ quân sự ở đâu?"
    )


def test_select_medical_exam_timing_evidence_accepts_ocr_damaged_thoigian():
    # Corpus OCR folds "Thời gian" to "Thi gian"; the matcher must accept it.
    candidates = [
        {
            "id": "thong_tu_105_chunk_0274",
            "document_id": "thông_tư_105",
            "page_number": 8,
            "content": "Thi gian khám sức khỏe: Tù ngày 01 tháng 11 đn ht ngày 31 tháng 12",
        }
    ]
    evidence = select_medical_exam_timing_evidence(
        "Quy định về thời gian khám sức khỏe nghĩa vụ quân sự ở đâu?",
        candidates,
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 8


def test_timing_evidence_extracts_unique_date_range():
    candidates = [
        {
            "id": "thông_tư_105_chunk_0274",
            "document_id": "thông_tư_105",
            "page_number": 8,
            "content": (
                "**Văn bản:** Thông tư 105 > Chương I > Điều 7 > Khoản 7\n\n"
                "Thời gian khám sức khỏe: Từ ngày 01 tháng 11 đến hết ngày 31 tháng 12"
            ),
        }
    ]
    evidence = select_medical_exam_timing_evidence(
        "Theo thông_tư_105 trang 8, thời gian khám sức khỏe nghĩa vụ quân sự "
        "diễn ra trong khoảng nào hằng năm?",
        candidates,
    )
    assert evidence is not None
    assert evidence["answer_value"] == "01 tháng 11 đến 31 tháng 12"
    assert evidence["page"] == 8


def test_timing_evidence_extracts_date_range_from_ocr_damaged_chunk():
    candidates = [
        {
            "id": "thong_tu_105_chunk_0274",
            "document_id": "thông_tư_105",
            "page_number": 8,
            "content": "Thi gian khám sức khỏe: Tù ngày 01 tháng 11 đn ht ngày 31 tháng 12",
        }
    ]
    evidence = select_medical_exam_timing_evidence(
        "Quy định về thời gian khám sức khỏe nghĩa vụ quân sự ở đâu?",
        candidates,
    )
    assert evidence is not None
    assert evidence["answer_value"] == "01 tháng 11 đến 31 tháng 12"


def test_timing_evidence_omits_answer_value_on_conflicting_ranges():
    candidates = [
        {
            "id": "thông_tư_105_chunk_a",
            "document_id": "thông_tư_105",
            "page_number": 8,
            "content": "Thời gian khám sức khỏe: Từ ngày 01 tháng 11 đến hết ngày 31 tháng 12",
        },
        {
            "id": "thông_tư_105_chunk_b",
            "document_id": "thông_tư_105",
            "page_number": 9,
            "content": "Thời gian khám sức khỏe: Từ ngày 02 tháng 11 đến hết ngày 30 tháng 12",
        },
    ]
    evidence = select_medical_exam_timing_evidence(
        "Thời gian khám sức khỏe nghĩa vụ quân sự diễn ra trong khoảng nào hằng năm?",
        candidates,
    )
    assert evidence is not None
    assert "answer_value" not in evidence
    assert evidence["page"] == 8


def test_timing_evidence_omits_answer_value_without_dates():
    candidates = [
        {
            "id": "thông_tư_105_p3",
            "document_id": "thông_tư_105",
            "page_number": 3,
            "content": "Thời gian khám sức khỏe nghĩa vụ quân sự quy định tại Điều 3 Khoản 2.",
        }
    ]
    evidence = select_medical_exam_timing_evidence(
        "Thời gian khám sức khỏe nghĩa vụ quân sự quy định tại đâu?", candidates
    )
    assert evidence is not None
    assert "answer_value" not in evidence


_CUC_ENLIST_CHUNK = {
    "id": "hướng_dẫn_cục_quân_y_chunk_0222",
    "document_id": "hướng_dẫn_cục_quân_y",
    "page_number": 1,
    "content": (
        "- Đối với công dân nam nhập ngũ: Tuyển chọn công dân có sức khỏe "
        "loại 1, loại 2, loại 3 theo quy định tại Thông tư số "
        "105/2023/TT-BQP; đã được sửa đổi, bổ sung bởi Thông tư số "
        "106/2025/TT-BQP."
    ),
}

_TT68_ENLIST_CHUNK = {
    "id": "thông_tư_68_chunk_0031",
    "document_id": "thông_tư_68",
    "page_number": 1,
    "content": (
        "**Văn bản:** Thông tư 68 > Điều 1 > Khoản 1\n\n"
        '"a) Tuyển chọn những công dân đạt sức khỏe loại 1, loại 2 và loại 3 theo'
    ),
}

_ENLIST_QUERY = (
    "Công dân nam và nữ nhập ngũ được tuyển chọn theo sức khỏe loại mấy?"
)


def test_enlistment_evidence_prefers_chunk_citing_circular_105_2023():
    evidence = select_enlistment_class_evidence(
        _ENLIST_QUERY, [_TT68_ENLIST_CHUNK, _CUC_ENLIST_CHUNK]
    )
    assert evidence is not None
    assert evidence["document_id"] == "hướng_dẫn_cục_quân_y"
    assert evidence["page"] == 1
    assert evidence["answer_value"] == "loại 1, loại 2, loại 3"


def test_enlistment_evidence_none_without_current_circular_citation():
    assert (
        select_enlistment_class_evidence(_ENLIST_QUERY, [_TT68_ENLIST_CHUNK])
        is None
    )


def test_enlistment_evidence_none_on_conflicting_class_sets():
    conflicting = dict(_CUC_ENLIST_CHUNK)
    conflicting["id"] = "hướng_dẫn_cục_quân_y_chunk_other"
    conflicting["content"] = _CUC_ENLIST_CHUNK["content"].replace(
        "loại 3 theo", "loại 3, loại 4 theo"
    )
    evidence = select_enlistment_class_evidence(
        _ENLIST_QUERY, [_CUC_ENLIST_CHUNK, conflicting]
    )
    assert evidence is None


def test_enlistment_evidence_none_for_other_queries():
    assert (
        select_enlistment_class_evidence(
            "Sức khỏe loại mấy thì được đi nghĩa vụ?", [_CUC_ENLIST_CHUNK]
        )
        is None
    )


_ISSUANCE_QUERY = "Thông tư 105/2023/TT-BQP được ban hành ngày nào?"


def _tt105_page1_chunk(content):
    return {
        "id": "thông_tư_105_chunk_x",
        "document_id": "thông_tư_105",
        "page_number": 1,
        "content": content,
    }


def test_issuance_evidence_selects_place_anchored_date():
    evidence = select_issuance_date_evidence(
        _ISSUANCE_QUERY,
        [_tt105_page1_chunk("**Văn bản:** Thông tư 105 > Trang 1\n\nHà Nội, ngày 06 tháng12năm 2023")],
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 1
    assert evidence["answer_value"] == "06 tháng 12 năm 2023"
    assert evidence["circular_number"] == "105"
    assert evidence["circular_year"] == "2023"


def test_issuance_evidence_rejects_reference_and_signature_dates():
    for content in (
        "Căn cứ Luật Khám bệnh, chữa bệnh ngày 09 tháng 01 năm 2023;",
        "CHINHPHU.VN Thời gian ký: 12.12.2023 15:02:49 +07:00",
    ):
        assert (
            select_issuance_date_evidence(_ISSUANCE_QUERY, [_tt105_page1_chunk(content)])
            is None
        )


def test_issuance_evidence_none_on_conflicting_dates():
    chunks = [
        _tt105_page1_chunk("Hà Nội, ngày 06 tháng12năm 2023"),
        _tt105_page1_chunk("Hà Nội, ngày 07 tháng12năm 2023"),
    ]
    assert select_issuance_date_evidence(_ISSUANCE_QUERY, chunks) is None


def test_issuance_evidence_none_for_other_circular():
    chunks = [_tt105_page1_chunk("Hà Nội, ngày 06 tháng12năm 2023")]
    assert (
        select_issuance_date_evidence(
            "Thông tư 106/2025/TT-BQP được ban hành ngày nào?", chunks
        )
        is None
    )


def test_medical_exam_timing_evidence_rejects_ocr_damage_in_wrong_document():
    candidates = [
        {
            "id": "thong_tu_88_chunk_0353",
            "document_id": "thông_tư_88",
            "page_number": 10,
            "content": "Thi gian khám sức khỏe: Tù ngày 01 tháng 11 đn ht ngày 31 tháng 12",
        }
    ]
    assert (
        select_medical_exam_timing_evidence(
            "Quy định về thời gian khám sức khỏe nghĩa vụ quân sự ở đâu?",
            candidates,
        )
        is None
    )


def test_vision_score_addition_evidence_selects_tt105_p23():
    evidence = select_vision_score_addition_evidence(
        "Thị lực sau chỉnh kính cộng thêm mấy điểm?",
        [TT105_P23_TABLE, TT88_P29_TABLE],
    )
    assert evidence is not None
    assert evidence["answer_value"] == 1
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 23


def test_vision_score_addition_requires_rule_line():
    no_rule = {
        **TT105_P23_TABLE,
        "content": "| và tǎng lên 1 điểm |  |  |",
    }
    evidence = select_vision_score_addition_evidence(
        "Thị lực sau chỉnh kính cộng thêm mấy điểm?",
        [no_rule],
    )
    assert evidence is None


def test_vision_score_addition_ignores_tt88_only():
    evidence = select_vision_score_addition_evidence(
        "Thị lực sau chỉnh kính cộng thêm mấy điểm?",
        [TT88_P29_TABLE],
    )
    assert evidence is None


def test_vision_score_addition_returns_none_without_candidates():
    assert (
        select_vision_score_addition_evidence(
            "Thị lực sau chỉnh kính cộng thêm mấy điểm?", []
        )
        is None
    )


def test_vision_score_addition_conflicting_values_returns_none():
    conflict = {
        **TT105_P23_TABLE,
        "content": (
            "| 1.2 | Thi luc sau chinh kính | Cho điểm theo muc 1.1 |\n"
            "| và tǎng lên 1 điểm |  |  |\n"
            "| và cộng thêm 2 điểm |  |  |"
        ),
    }
    evidence = select_vision_score_addition_evidence(
        "Thị lực sau chỉnh kính cộng thêm mấy điểm?",
        [conflict],
    )
    assert evidence is None


def test_max_score_evidence_chooses_earliest_score_page():
    evidence = select_max_score_evidence(
        "Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là bao nhiêu?",
        [TT105_P23_TABLE, TT88_P48_TABLE],
    )
    assert evidence is not None
    assert evidence["answer_value"] == 6
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 23


def test_max_score_evidence_uses_global_max():
    evidence = select_max_score_evidence(
        "Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là bao nhiêu?",
        [TT105_P23_MAX_5_TABLE, TT88_P48_TABLE],
    )
    assert evidence is not None
    assert evidence["answer_value"] == 6
    assert evidence["document_id"] == "thông_tư_88"
    assert evidence["page"] == 48


def test_max_score_evidence_rejects_non_score_table():
    evidence = select_max_score_evidence(
        "Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là bao nhiêu?",
        [NON_SCORE_TABLE],
    )
    assert evidence is None


def test_max_score_evidence_ignores_tt106_form_list():
    # TT106 p8 breadcrumb matches, but the table is a form list ("Mẫu 6"), not a score table.
    evidence = select_max_score_evidence(
        "Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là bao nhiêu?",
        [TT106_P8_FORM_TABLE],
    )
    assert evidence is None

    evidence = select_max_score_evidence(
        "Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là bao nhiêu?",
        [TT106_P8_FORM_TABLE, TT105_P23_TABLE],
    )
    assert evidence is not None
    assert evidence["document_id"] == "thông_tư_105"
    assert evidence["page"] == 23


def test_max_score_evidence_returns_none_without_candidates():
    assert (
        select_max_score_evidence(
            "Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là bao nhiêu?", []
        )
        is None
    )


def test_max_score_evidence_zero_score_returns_none():
    no_score = {
        **TT105_P23_TABLE,
        "content": "| 1 | Thi luc: .: |  |",
    }
    evidence = select_max_score_evidence(
        "Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là bao nhiêu?",
        [no_score],
    )
    assert evidence is None


def test_non_target_queries_do_not_match_new_selectors():
    queries = [
        "Viễn thị đã phẫu thuật tính điểm ra sao?",
        "Bệnh cận thị nằm ở mục mấy của bảng phụ lục?",
        "Loạn thị có được tạm hoãn nghĩa vụ quân sự không?",
        "Mục I của phụ lục tiêu chuẩn sức khỏe quy định về gì?",
    ]
    for query in queries:
        assert is_vision_score_addition_query(query) is False
        assert is_max_score_query(query) is False
        assert select_vision_score_addition_evidence(query, [TT105_P23_TABLE]) is None
        assert select_max_score_evidence(query, [TT105_P23_TABLE]) is None
