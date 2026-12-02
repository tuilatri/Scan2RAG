from app.grounding.claim_verifier import extract_claims, verify_claims, verify_evidence_claims


def test_pass_when_all_required_claims_present():
    result = verify_claims(
        "Không gọi nhập ngũ vì viễn thị các mức độ.",
        ["không gọi nhập ngũ", "viễn thị các mức độ"],
    )
    assert result == {"passed": True, "checked": 2, "missing": []}


def test_reports_missing_claims():
    result = verify_claims(
        "Cần xem xét thêm.",
        ["không gọi nhập ngũ", "viễn thị các mức độ"],
    )
    assert result["passed"] is False
    assert result["missing"] == ["không gọi nhập ngũ", "viễn thị các mức độ"]


def test_empty_requirements_always_pass():
    assert verify_claims("", [])["passed"] is True


def test_decimal_comma_and_dot_are_equivalent():
    result = verify_claims("Cận thị lớn hơn 1,5 diop", ["1.5"])
    assert result["passed"] is True


def test_extract_claims_normalizes_decimals_and_doc_refs():
    assert extract_claims("TT105 trang 23, 1,5 diop") == ["1.5", "23", "TT105"]


def test_verify_evidence_claims_flags_unsupported_number():
    chunks = [{"content": "Cận thị 1,5 diop", "breadcrumb": "trang 23", "document_name": "Thông tư 105"}]
    result = verify_evidence_claims("Cận thị 1,5 diop trang 23", chunks)
    assert result["passed"] is True
    bad = verify_evidence_claims("Cận thị 1,5 diop trang 99", chunks)
    assert bad["passed"] is False
    assert "99" in bad["missing"]
