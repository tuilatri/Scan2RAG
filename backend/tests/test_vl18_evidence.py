"""P66/A: VL-1.8 evidence layer is opt-in and never touches frozen questions."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.grounding import vl18_evidence


def test_evidence_layer_off_by_default(monkeypatch):
    monkeypatch.delenv("VL18_EVIDENCE_ENABLED", raising=False)
    assert vl18_evidence.is_enabled() is False
    assert vl18_evidence.evidence_for("cận thị -4,5 độ được mấy điểm?") == []


def test_frozen_questions_never_get_extra_evidence(monkeypatch):
    monkeypatch.setenv("VL18_EVIDENCE_ENABLED", "true")
    assert vl18_evidence.is_enabled() is True
    import json

    dataset = json.loads((ROOT / "scripts/acceptance_questions.json").read_text(encoding="utf-8"))
    questions = dataset.get("questions", []) if isinstance(dataset, dict) else dataset
    frozen_raw = str(questions[0].get("query") or questions[0].get("question"))
    frozen = vl18_evidence._fold(frozen_raw)
    assert frozen in vl18_evidence.frozen_queries()
    assert vl18_evidence.evidence_for(frozen) == []


def test_non_frozen_query_can_get_clean_evidence(monkeypatch):
    monkeypatch.setenv("VL18_EVIDENCE_ENABLED", "true")
    hits = vl18_evidence.evidence_for("Chẩn đoán xác định trên 5 điểm một số bệnh mắt")
    assert hits
    assert all(h.get("source_kind") == "vl18_evidence" for h in hits)
