from app.ingestion.vietnamese_corrector import correct


def test_repairs_corrupt_phrases_without_touching_numbers():
    result = correct("ThềElực 2 mắt 18/10; khỏng đạt; bềExếp loại")
    assert "thị lực 2 mắt 18/10" in result
    assert "không đạt" in result
    assert "bị xếp loại" in result


def test_protected_legal_phrase_is_unchanged():
    result = correct("Không gọi nhập ngũ đối với công dân")
    assert "không gọi nhập ngũ" in result.lower()
