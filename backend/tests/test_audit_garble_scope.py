"""P70 — unit tests for the read-only OCR garble scope audit."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import audit_garble_scope as audit  # noqa: E402


def _node(node_id: str, content: str, page: int = 1) -> dict:
    return {
        "id": node_id,
        "document_id": "doc_a",
        "content": content,
        "page_number": page,
        "metadata": {"source_tier": "B"},
    }


def _corpus(tmp_path, monkeypatch, nodes, pages):
    """Build a tiny runtime corpus plus its VL evidence pages."""
    runtime = tmp_path / "processed"
    runtime.mkdir()
    (runtime / "doc_a.json").write_text(
        json.dumps({"document_id": "doc_a", "nodes": nodes}, ensure_ascii=False), encoding="utf-8"
    )
    evidence = tmp_path / "evidence" / "doc_a"
    evidence.mkdir(parents=True)
    for number, text in pages.items():
        (evidence / f"p{number:03d}.md").write_text(text, encoding="utf-8")
    monkeypatch.setattr(audit, "RUNTIME_DIR", runtime)
    monkeypatch.setattr(audit, "EVIDENCE_ROOT", tmp_path / "evidence")
    monkeypatch.setattr(audit, "MANIFEST", tmp_path / "missing-manifest.json")
    return runtime


def _layers(findings):
    return {finding["layer"] for finding in findings}


def test_clean_node_has_no_finding(tmp_path, monkeypatch):
    _corpus(tmp_path, monkeypatch, [_node("n1", "Quyết định này có hiệu lực thi hành.")], {1: "Quyết định này có hiệu lực thi hành."})
    result = audit.run_audit()
    assert result["nodes_with_findings"] == 0
    assert result["clean_nodes"] == 1


def test_missing_diacritics_is_confirmed():
    page = audit.PageIndex("điều khoản này được áp dụng từ năm 2024")
    vocabulary = {word.lower() for word in page.words}
    findings = audit.classify_node("điu khoan nay đc áp dụng từ năm 2024", page, vocabulary)
    tokens = {finding.get("token") for finding in findings}
    assert "điu" in tokens
    missing = [f for f in findings if f.get("token") == "điu"][0]
    assert missing["layer"] == "B2-missing-diacritics"
    assert missing["suggestion"] == "điều"
    assert missing["confidence"] == "confirmed"


def test_dropped_letter_is_detected():
    page = audit.PageIndex("mắt răng hàm mắt tai mũi họng")
    vocabulary = {word.lower() for word in page.words}
    findings = audit.classify_node("mt răng hàm mt tai mũi họng", page, vocabulary)
    missing = [f for f in findings if f.get("token") == "mt"]
    assert missing and missing[0]["suggestion"] == "mắt"


def test_wrong_diacritic_is_detected():
    page = audit.PageIndex("Số 105/2023/TT-BQP")
    vocabulary = {word.lower() for word in page.words}
    findings = audit.classify_node("Sô 105/2023/TT-BQP", page, vocabulary)
    wrong = [f for f in findings if f.get("token") == "Sô"]
    assert wrong and wrong[0]["layer"] == "B1-wrong-diacritics"
    assert wrong[0]["suggestion"] == "Số"


def test_case_only_difference_is_not_a_garble():
    page = audit.PageIndex("TỔNG CỤC HẬU CẦN")
    vocabulary = {word.lower() for word in page.words}
    findings = audit.classify_node("TỔNG CỤC HẬU CẦN", page, vocabulary)
    assert findings == []


def test_word_present_in_the_document_vocabulary_is_not_a_garble():
    page = audit.PageIndex("công dân nhập ngũ")
    vocabulary = {word.lower() for word in page.words}
    findings = audit.classify_node("công dân", page, vocabulary)
    assert findings == []


def test_marker_set_is_reported():
    page = audit.PageIndex("một bộ phận")
    vocabulary = {word.lower() for word in page.words}
    findings = audit.classify_node("kết quả mt của bộ phận", page, vocabulary)
    assert "A-marker" in _layers(findings)


def test_stray_character_is_reported():
    page = audit.PageIndex("ngữ vụ của người")
    vocabulary = {word.lower() for word in page.words}
    findings = audit.classify_node("ngǔ vụ của nguòi", page, vocabulary)
    stray = [f for f in findings if f["kind"] == "stray-character"]
    assert stray and stray[0]["stray"] == "ǔ"


def test_vietnamese_letters_are_not_stray():
    for word in ("phúc", "tháng", "các", "lý", "Hưng", "VIỆT", "đường"):
        assert audit.stray_characters(word) == [], word


def test_unrelated_word_is_not_confirmed():
    page = audit.PageIndex("công dân nam nữ nhập ngũ vào quân đội")
    vocabulary = {word.lower() for word in page.words}
    findings = audit.classify_node("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", page, vocabulary)
    assert findings
    assert all(finding.get("confidence") != "confirmed" for finding in findings)


def test_audit_is_deterministic_and_read_only(tmp_path, monkeypatch):
    runtime = _corpus(
        tmp_path,
        monkeypatch,
        [_node("n1", "đc áp dụng từ năm 2024"), _node("n2", "Sô 105/2023")],
        {1: "được áp dụng từ năm 2024 và Số 105/2023"},
    )
    before = runtime.joinpath("doc_a.json").read_bytes()
    first = audit.run_audit()
    second = audit.run_audit()
    assert first["nodes_with_findings"] == second["nodes_with_findings"]
    assert first["layer_node_counts"] == second["layer_node_counts"]
    assert runtime.joinpath("doc_a.json").read_bytes() == before


def test_node_without_evidence_page_is_counted_not_guessed(tmp_path, monkeypatch):
    _corpus(tmp_path, monkeypatch, [_node("n1", "một câu lạ", page=9)], {1: "một câu lạ"})
    result = audit.run_audit()
    assert result["nodes_without_vl_page"] == 1


@pytest.mark.skipif(
    not (REPO_ROOT / "data" / "vl18_evidence").is_dir(),
    reason="runtime corpus and VL evidence are not available",
)
def test_marker_layer_matches_the_p69_manifest():
    """Historical invariant: the marker set and the signed manifest agreed.

    The owner-signed repair batches (P71 G1 lots and the X2 sentence-level
    passes) cleaned garbles, so some manifest nodes are legitimately clean now
    and the two counts diverge. What still must hold - and what a repair must
    never break - is that every flagged marker node is covered by the manifest:
    a repair may clean garble, it may not introduce new garble outside the
    owner's signed scope.
    """
    result = audit.run_audit()
    marker_nodes = {
        str(record["node_id"])
        for record in result["records"]
        if any(finding["layer"] == "A-marker" for finding in record["findings"])
    }
    manifest_ids = audit.manifest_node_ids()
    assert marker_nodes <= manifest_ids, sorted(marker_nodes - manifest_ids)
    assert result["marker_nodes"] <= result["manifest_nodes"]
    if result["manifest_matches_marker_layer"] is False:
        # Divergence is only acceptable when the manifest covers every marker.
        assert marker_nodes < manifest_ids
