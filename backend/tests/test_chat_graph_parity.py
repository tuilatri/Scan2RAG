import json
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock

from app.agents.chat_graph import build_chat_graph
from app.guards.scope_guard import SCOPE_REFUSAL_MESSAGE
from app.services.qa_service import GroundedQAService, _chat_graph_enabled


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


def test_chat_graph_enabled_by_default_when_env_unset(monkeypatch):
    monkeypatch.delenv("CHAT_GRAPH", raising=False)
    assert _chat_graph_enabled() is True


def test_chat_graph_enabled_respects_explicit_values(monkeypatch):
    monkeypatch.setenv("CHAT_GRAPH", "true")
    assert _chat_graph_enabled() is True
    monkeypatch.setenv("CHAT_GRAPH", "false")
    assert _chat_graph_enabled() is False
    monkeypatch.setenv("CHAT_GRAPH", "")
    assert _chat_graph_enabled() is False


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


def _stream_events(service: GroundedQAService, query: str) -> list[dict]:
    events = []
    for chunk in service.stream_answer_query(query):
        assert chunk.startswith("data: ")
        events.append(json.loads(chunk[6:]))
    return events


def test_stream_graph_scope_refusal():
    service = _service()
    service.use_graph = True
    events = _stream_events(service, "Thời tiết hôm nay ở Hà Nội thế nào?")
    assert events[0] == {"event": "status", "status": "graph"}
    tokens = "".join(e["token"] for e in events if e.get("event") == "token")
    done = [e for e in events if e.get("event") == "done"]
    assert tokens == SCOPE_REFUSAL_MESSAGE
    assert done and done[0]["provider"] == "scope_guard"


def test_stream_graph_deterministic_hit(monkeypatch):
    service = _service()
    service.use_graph = True
    monkeypatch.setattr(
        service,
        "_deterministic_decision_answer",
        lambda q: ("Không gọi nhập ngũ.", "thông_tư_68", "Thông tư 68", 2),
    )
    events = _stream_events(service, "Cận thị -6D có thuộc diện không gọi nhập ngũ không?")
    tokens = "".join(e["token"] for e in events if e.get("event") == "token")
    done = [e for e in events if e.get("event") == "done"]
    assert tokens == "Không gọi nhập ngũ."
    assert done and done[0]["provider"] == "deterministic_offline"


def test_stream_graph_generative_citations_include_latencies(monkeypatch):
    service = _service()
    service.use_graph = True
    for name in (
        "_deterministic_decision_answer",
        "_medical_row_answer",
        "_authoritative_score_answer",
        "_visual_acuity_answer",
        "_document_rule_answer",
        "_deterministic_document_answer",
        "_table_rule_answer",
        "_legal_fact_answer",
        "_candidate_score_answer",
        "_section_answer",
    ):
        monkeypatch.setattr(service, name, lambda *a, **k: None)
    chunk = {
        "id": "c1",
        "document_id": "thông_tư_105",
        "document_name": "Thông tư 105",
        "breadcrumb": "Thông tư 105 > Bảng tra cứu",
        "page_number": 37,
        "is_table": True,
        "source_tier": "B",
        "content": "Tăng huyết áp độ 1 được 4 điểm",
        "rerank_score": 0.9,
    }
    monkeypatch.setattr(service, "_prepare_candidates", lambda *a, **k: [chunk])
    monkeypatch.setattr(service.reranker, "rerank", lambda **k: [chunk])
    monkeypatch.setattr(service, "_merge_graph_chunks", lambda top, extra: top)
    monkeypatch.setattr(service, "_graph_candidates", lambda q: [])
    monkeypatch.setattr(service, "_augment_with_normalized_query", lambda q, n, t, a, b: t)
    monkeypatch.setattr(service, "_sanitize_chunks", lambda t, q="": t)
    passed_gate = {"passed": True, "reason": "", "usable": 1, "total": 1}
    monkeypatch.setattr("app.agents.chat_graph.gate_context", lambda q, t: passed_gate)
    monkeypatch.setattr("app.agents.chat_graph.gate_answer", lambda a, t: passed_gate)
    service.model_router.classify_complexity.return_value = "simple"
    service.model_router.generate.return_value = {
        "content": "Tăng huyết áp độ 1 được 4 điểm. [Thông tư 105, Trang 37]",
        "provider": "lm_studio_local",
        "model": "qwen3.5-2b",
    }
    events = _stream_events(service, "Tăng huyết áp độ 1 được mấy điểm?")
    tokens = "".join(e["token"] for e in events if e.get("event") == "token")
    citations_events = [e for e in events if e.get("event") == "citations"]
    done = [e for e in events if e.get("event") == "done"]
    assert "4 điểm" in tokens
    assert done and done[0]["provider"] == "lm_studio_local"
    assert citations_events
    assert "latency_retrieval_ms" in citations_events[-1]
    assert "latency_rerank_ms" in citations_events[-1]


def test_run_chat_graph_builds_once_under_concurrency(monkeypatch):
    service = _service()
    canned = {"answer": "đáp án", "provider": "lm_studio_local"}
    builds: list[int] = []

    class FakeGraph:
        def invoke(self, state):
            return {"result": canned}

    def fake_build(svc):
        builds.append(1)
        time.sleep(0.05)
        return FakeGraph()

    monkeypatch.setattr("app.agents.chat_graph.build_chat_graph", fake_build)

    def call():
        return service._run_chat_graph("q", 15, 5, True, time.time())

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _i: call(), range(8)))
    assert builds == [1]
    assert all(r is canned for r in results)


def test_graph_multi_condition_composition_hit(monkeypatch):
    service = _service()
    monkeypatch.setattr(service, "_deterministic_decision_answer", lambda q: None)

    def fake_medical(q):
        low = q.lower()
        if "viễn" in low and "cận" in low:
            return None
        if "viễn" in low:
            return ("viễn thị được 5 điểm.", "thông_tư_105", "Thông tư 105", 23)
        if "cận" in low:
            return ("cận thị được 4 điểm.", "thông_tư_105", "Thông tư 105", 23)
        return None

    monkeypatch.setattr(service, "_medical_row_answer", fake_medical)
    monkeypatch.setattr(service, "_authoritative_score_answer", lambda q: None)
    out = build_chat_graph(service).invoke(
        _state("Cận thị từ -3D đến dưới -4D được mấy điểm và viễn thị từ +3D đến dưới +4D được mấy điểm?")
    )
    result = out["result"]
    assert result["provider"] == "deterministic_offline"
    assert "cận thị được 4 điểm" in result["answer"]
    assert "viễn thị được 5 điểm" in result["answer"]
    assert len(result["citations"]) == 2


def test_graph_composition_none_falls_through_to_visual(monkeypatch):
    service = _service()
    monkeypatch.setattr(service, "_deterministic_decision_answer", lambda q: None)
    monkeypatch.setattr(service, "_medical_row_answer", lambda q: None)
    monkeypatch.setattr(service, "_authoritative_score_answer", lambda q: None)
    monkeypatch.setattr(service, "_multi_condition_score_answer", lambda q: None)
    monkeypatch.setattr(
        service,
        "_visual_acuity_answer",
        lambda q: (
            "thị lực được 4 điểm.",
            {"id": "f1", "document_id": "thông_tư_105", "page": 23},
        ),
    )
    out = build_chat_graph(service).invoke(
        _state("Cận thị từ -3D đến dưới -4D được mấy điểm và viễn thị từ +3D đến dưới +4D được mấy điểm?")
    )
    assert out["result"]["provider"] == "deterministic_offline"
    assert "thị lực được 4 điểm" in out["result"]["answer"]
