"""Safety locks of the P71.X2 sentence-level repair analysis.

The analysis is read-only, but its verdicts decide what a future lot builder
may rewrite in the corpus, so the guards are pinned here: a fragment must never
receive a whole clean sentence, numbers must match exactly, and a garble marker
must never survive into a proposal.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import analyze_p71_x2_sentence_repair as tool  # noqa: E402


def test_numbers_must_match_exactly():
    result = tool.classify_sentence(
        "Thu nhap duoi 15 phan tram thi khong dat.",
        ["Thu nhap duoi 20 phan tram thi khong dat."],
        min_similarity=0.55,
    )
    assert result["status"] == "number_mismatch"


def test_unrelated_sentence_is_rejected_by_similarity():
    result = tool.classify_sentence(
        "Noidung hoan toan khac biet ve y nghia cua doan van ban nay.",
        ["Hoan toan khac biet ve y nghia cua doan van ban khac lau tren trang."],
        min_similarity=0.95,
    )
    assert result["status"] in {"low_similarity", "number_mismatch"}


def test_similar_sentence_is_aligned():
    result = tool.classify_sentence(
        "Theo d ngh ca Ch nhim Tng cc Hu cn;",
        ["Theo đề nghị của Chủ nhiệm Tổng cục Hậu cần;"],
        min_similarity=0.55,
    )
    assert result["status"] == "aligned"
    assert "đề nghị" in result["sentence"]


def test_fragment_is_never_given_a_whole_sentence():
    """The measured failure: a mid-sentence cut must not borrow its parent."""
    runtime = "d khám, kt lun v tình trng sc khe ca công dân"
    clean = "Giám định sức khỏe là việc sử dụng phương tiện, kỹ thuật để khám."
    result = tool.classify_sentence(runtime, [clean], min_similarity=0.3)
    assert result["status"] in {"fragment_would_duplicate", "low_similarity", "number_mismatch"}
    assert result["status"] != "aligned"


def test_complete_sentence_shorter_than_clean_is_allowed():
    result = tool.classify_sentence(
        "Các t ng dâi đây đuc hiu nhu sau:",
        ["Các từ ngữ dưới đây được hiểu như sau:"],
        min_similarity=0.55,
    )
    assert result["status"] == "aligned"


def test_is_complete_requires_sentence_ending():
    assert tool._is_complete("Câu hoàn chỉnh.") is True
    assert tool._is_complete("Câu hoàn chỉnh;") is True
    assert tool._is_complete("đoạn bị cắt giữa") is False


def test_marker_detection_catches_known_garble():
    markers = tool.MARKERS
    assert markers, "the marker set must not be empty"
    marker = next(iter(markers))
    assert tool._has_marker(f"văn bản {marker} lỗi") is True
    assert tool._has_marker("văn bản sạch sẽ") is False


def test_validator_requires_the_repair_to_be_literal_in_the_clean_page(tmp_path):
    """The patcher's provenance gate is re-run and never relaxed."""
    page = tmp_path / "p1.md"
    page.write_text("Đoạn văn bản sạch trên trang đối chiếu.", encoding="utf-8")
    checks = tool._validator_checks(
        "oạn văn bản sạch trên trang đối chiếu.",
        "Đoạn văn bản sạch trên trang đối chiếu.",
        page,
    )
    assert checks["literal_in_vl"] is True
    assert checks["no_marker"] is True
    assert checks["number_lock"] is True


def test_validator_rejects_text_absent_from_the_clean_page(tmp_path):
    page = tmp_path / "p1.md"
    page.write_text("Nội dung trang hoàn toàn khác.", encoding="utf-8")
    checks = tool._validator_checks(
        "văn bản runtime", "văn bản đã sửa nhưng không có ở trang", page
    )
    assert checks["literal_in_vl"] is False


def test_validator_keeps_the_number_lock_at_node_level(tmp_path):
    page = tmp_path / "p1.md"
    page.write_text("Mức 5 điểm cho hạng mục A.", encoding="utf-8")
    checks = tool._validator_checks("Mức 4 điểm cho hạng mục A.", "Mức 5 điểm cho hạng mục A.", page)
    assert checks["number_lock"] is False


def test_number_extraction_handles_comma_and_dot():
    assert tool._numbers("19/10 và 4,5D") == ["10", "19", "4,5"]
    assert tool._numbers("không có số") == []
