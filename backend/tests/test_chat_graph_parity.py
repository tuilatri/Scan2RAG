import time
from unittest.mock import MagicMock

from app.agents.chat_graph import build_chat_graph
from app.services.qa_service import GroundedQAService


def _service() -> GroundedQAService:
    return GroundedQAService(
        hybrid_searcher=MagicMock(),
        reranker=MagicMock(),
        model_router=MagicMock(),
    )


def _state(query: str) -> dict:
    return {
        "query": query,
        "top_k_retrieval": 15,
        "top_k_rerank": 5,
        "filter_superseded": True,
        "t_start": time.time(),
    }


def test_graph_scope_refusal():
    service = _service()
    out = build_chat_graph(service).invoke(_state("Thời tiết hôm nay ở Hà Nội thế nào?"))
    assert out["result"]["provider"] == "scope_guard"
    assert out["result"]["citations"] == []


def test_graph_deterministic_hit(monkeypatch):
    service = _service()
    monkeypatch.setattr(
        service,
        "_deterministic_decision_answer",
        lambda q: ("Không gọi nhập ngũ.", "thông_tư_68", "Thông tư 68", 2),
    )
    out = build_chat_graph(service).invoke(_state("Cận thị -6D có thuộc diện không gọi nhập ngũ không?"))
    assert out["result"]["provider"] == "deterministic_offline"
    assert "Không gọi nhập ngũ" in out["result"]["answer"]


def test_answer_query_uses_graph_when_enabled(monkeypatch):
    service = _service()
    service.use_graph = True
    canned = {
        "query": "q",
        "answer": "đáp án graph",
        "citations": [],
        "provider": "lm_studio_local",
        "model": "m",
        "complexity": "simple",
        "latency_retrieval_ms": 0.0,
        "latency_rerank_ms": 0.0,
        "latency_total_ms": 1.0,
        "claim_verification": {"passed": True, "checked": 0, "missing": []},
        "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
    }
    monkeypatch.setattr(service, "_run_chat_graph", MagicMock(return_value=canned))
    assert service.answer_query("Tăng huyết áp độ 1 được mấy điểm?") is canned


def test_answer_query_falls_back_when_graph_returns_none(monkeypatch):
    service = _service()
    service.use_graph = True
    monkeypatch.setattr(service, "_run_chat_graph", MagicMock(return_value=None))
    monkeypatch.setattr(
        service,
        "_deterministic_decision_answer",
        lambda q: ("câu trả lời thử", "thông_tư_105", "Thông tư 105", 37),
    )
    res = service.answer_query("Tăng huyết áp độ 1 được mấy điểm?")
    assert res["provider"] == "deterministic_offline"
