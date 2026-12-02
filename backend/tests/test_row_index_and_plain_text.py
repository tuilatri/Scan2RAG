from app.grounding.row_index import find_canonical_row
from app.grounding.text_format import to_plain_text


def test_find_canonical_row_handles_lost_missing_one_testicle():
    row = find_canonical_row("nếu bị mất 1 bên tinh hoàn thì có đi không?")
    assert row is not None
    assert row["value"] == 3.0
    assert row["document_id"] == "thông_tư_88"
    assert row["page"] == 50


def test_find_canonical_row_handles_number_word_synonym():
    row = find_canonical_row("nếu bị mất một bên tinh hoàn thì sao?")
    assert row is not None
    assert row["value"] == 3.0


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