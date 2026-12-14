from app.graph.condition_parser import parse_conditions
from app.grounding.row_index import find_canonical_row
from app.grounding.text_format import to_plain_text


def test_find_canonical_row_handles_lost_missing_one_testicle():
    row = find_canonical_row("nếu bị mất 1 bên tinh hoàn thì có đi không?")
    assert row is not None
    assert row["value"] == 3.0
    assert row["document_id"] == "thông_tư_88"
    assert row["page"] == 50


def test_find_canonical_row_visual_acuity_signature():
    row = find_canonical_row("Thị lực 6,7/10 và 13/10 đến 15/10 được mấy điểm?")
    assert row is not None
    assert row["value"] == 5.0
    assert row["document_id"] == "thông_tư_105"
    assert row["page"] == 23


def test_find_canonical_row_distinguishes_myopia_from_hyperopia():
    row = find_canonical_row("Viễn thị từ +3D đến dưới +4D chấm mấy điểm?")
    assert row is not None
    assert row["value"] == 5.0


def test_find_canonical_row_handles_number_word_synonym():
    row = find_canonical_row("nếu bị mất một bên tinh hoàn thì sao?")
    assert row is not None
    assert row["value"] == 3.0


def test_condition_parser_detects_myopia_above():
    conditions = parse_conditions("Cận thị lớn hơn 1.5 diopter có được tuyển chọn không?")
    myopia = next(c for c in conditions if c.kind == "myopia")
    assert myopia.value == 1.5
    assert myopia.direction == "trên"


def test_condition_parser_bare_bmi_value():
    conditions = parse_conditions("Công dân cận thị 3 độ và BMI 17,9 thì sao?")
    bmi = next(c for c in conditions if c.kind == "bmi")
    assert bmi.value == 17.9
    assert bmi.direction is None


def test_condition_parser_bmi_out_of_plausible_range_is_valueless():
    conditions = parse_conditions("BMI theo Thông tư 105 quy định thế nào?")
    bmi = next(c for c in conditions if c.kind == "bmi")
    assert bmi.value is None


def test_plain_text_replaces_citation_placeholder():
    result = to_plain_text("Căn cứ trực tiếp: [Tên văn bản, Trang X]")
    assert "Tên văn bản" not in result
    assert "[Tên văn bản" not in result
    assert "không đủ dữ liệu trong corpus" in result


def test_plain_text_removes_markdown_and_ellipsis_but_keeps_numbers():
    result = to_plain_text(
        "**Kết luận:**\n- BMI 18,0......  \n\nCăn cứ: [Văn bản hợp nhất 88/VBHN-BQP (Thông tư 88), Trang 50]"
    )
    assert "**" not in result
    assert "- BMI" not in result
    assert "......" not in result
    assert "18,0" in result
    assert "Trang 50" in result