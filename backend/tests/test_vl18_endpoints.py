"""P68: read-only VL-1.8 evidence endpoint helper."""
from __future__ import annotations

import pathlib

from app.api import vl18_endpoints


def test_read_evidence_returns_clean_page(monkeypatch, tmp_path):
    doc_dir = tmp_path / "thông_tư_106"
    doc_dir.mkdir()
    (doc_dir / "p005.md").write_text("<div>Trầm cảm</div>\nChẩn đoán xác định ≥ 5 điểm", encoding="utf-8")
    monkeypatch.setattr(vl18_endpoints, "EVIDENCE_ROOT", tmp_path)
    result = vl18_endpoints.read_evidence("thông_tư_106", 5)
    assert result is not None
    assert "Trầm cảm" in result["content"]
    assert result["source"].endswith("p005.md")


def test_read_evidence_rejects_unknown_doc_and_page(monkeypatch, tmp_path):
    monkeypatch.setattr(vl18_endpoints, "EVIDENCE_ROOT", tmp_path / "missing")
    assert vl18_endpoints.read_evidence("thông_tư_106", 5) is None
    assert vl18_endpoints.read_evidence("../secrets", 1) is None
    assert vl18_endpoints.read_evidence("thông_tư_106", 0) is None
