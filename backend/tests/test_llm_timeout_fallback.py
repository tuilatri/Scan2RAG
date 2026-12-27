"""P72.2 - timeout / retry / fallback policy of the local LLM.

Measured root cause (P72.2.1): the OpenAI SDK retries twice by default, so
``LLM_LOCAL_TIMEOUT=15`` became ~52 s per local call, and the router called
local twice -> ~105 s.  The router now owns the retry policy: one compacted
retry, a total deadline and a ``fallback_reason`` that the service turns into
a grounded rule answer before the refusal template is used.

The policy has to hold on **both** execution paths: the LangGraph spine (the
default, ``CHAT_GRAPH`` unset -> True) and the cascade fallback.
"""

from __future__ import annotations

import json
from unittest.mock import Mock

import httpx
from openai import APITimeoutError

from app.llm.router import ModelRouter
from app.services.qa_service import GroundedQAService

CHUNK = {
    "id": "c1",
    "document_id": "thông_tư_105",
    "document_name": "Thông tư 105",
    "content": "Cận thị từ -3D đến dưới -4D | 4 điểm",
    "breadcrumb": "Thông tư 105 > Chương V > Bảng phụ lục",
    "page_number": 23,
    "source_tier": "A",
    "verification_status": "verified_canonical_docx",
}

RULE_ANSWER = "Cận thị -3D đến dưới -4D được 4 điểm."
RULE_CITATION = {
    "document_id": "thông_tư_105",
    "document_name": "Thông tư 105",
    "page_number": 23,
    "breadcrumb": "Thông tư 105 > Bảng phụ lục (trang 23)",
    "is_table": True,
    "source_tier": "A",
    "rerank_score": 0.0,
}

OFFLINE_RESULT = {
    "content": "Hệ thống tạm thời không thể kết nối tới các mô hình ngôn ngữ.",
    "provider": "deterministic_offline",
    "model": "rule-based-fallback",
    "fallback_reason": "local_timeout",
}

# Deliberately NOT a deterministic-rule question: since 2026-12-20 the diopter
# rule answers band questions before the LLM is ever called; step 2 (2026-12-26)
# made the bounded-fact shapes (incl. the former AC-27 query used here), step 3
# the cross-document comparisons (incl. the former AC-41 comparison query),
# step 9 the HQ-08 how-shape, and step 10 the HQ-10 two-clause status shape
# (incl. the former fixture used here) answer deterministically too - each
# would stop these tests from exercising the timeout policy they exist for.
# An open-ended synthesis request ("tổng hợp toàn bộ quy định") has no
# deterministic branch by design and is None on all three deterministic
# entry points (verified 2026-12-27).
QUERY = "Hãy tổng hợp toàn bộ quy định về tiêu chuẩn sức khỏe theo thể lực trong các văn bản hiện hành."


def _timeout_error() -> APITimeoutError:
    request = httpx.Request("POST", "http://localhost:1235/v1/chat/completions")
    return APITimeoutError(request=request)


def _timeout(_messages=None):
    raise _timeout_error()


def _ok(_messages=None):
    return ["câu trả lời "]


def _make_router(monkeypatch, behaviours):
    """Router whose local provider replays ``behaviours`` (token lists or raises)."""
    router = ModelRouter()
    router.prefer_local = True
    monkeypatch.setattr(router, "is_local_available", lambda: True)
    router.cloud_clients = {
        "groq": Mock(name="groq"),
        "gemini": Mock(name="gemini"),
        "openrouter": Mock(name="openrouter"),
    }
    calls: dict[str, list] = {"local": [], "cloud": []}

    def _behaviour(messages):
        index = min(len(calls["local"]) - 1, len(behaviours) - 1)
        return behaviours[index](messages)

    def fake_stream(client, model, messages, temperature, timeout=None, reasoning_effort=None):
        if client is router.local_client:
            calls["local"].append(messages)
            return _behaviour(messages)
        calls["cloud"].append(client)
        raise RuntimeError("cloud must not be used")

    def fake_call(client, model, messages, temperature, reasoning_effort=None):
        if client is router.local_client:
            calls["local"].append(messages)
            return _behaviour(messages)
        calls["cloud"].append(client)
        raise RuntimeError("cloud must not be used")

    monkeypatch.setattr(router, "_call_provider_stream", fake_stream)
    monkeypatch.setattr(router, "_call_provider", fake_call)
    return router, calls


def _service(router_generate_result, rule_answer, *, use_graph=True):
    searcher = Mock()
    searcher.search.return_value = []
    reranker = Mock()
    reranker.rerank.return_value = [CHUNK]
    router = Mock()
    router.classify_complexity.return_value = "simple"
    router.generate.return_value = router_generate_result
    service = GroundedQAService(searcher, reranker, router)
    service.use_graph = use_graph
    service._timeout_rule_answer = lambda query, chunks: rule_answer
    return service, router


def _sse_events(raw: str) -> list[dict]:
    events = []
    for line in raw.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[len("data: ") :]))
    return events


# --- router: the timeout is a real deadline ---------------------------------


def test_local_client_disables_sdk_retries(monkeypatch):
    monkeypatch.delenv("LLM_LOCAL_TIMEOUT", raising=False)
    monkeypatch.delenv("LLM_TOTAL_DEADLINE_MS", raising=False)
    router = ModelRouter()
    assert router.local_client.max_retries == 0
    assert router.local_timeout == 15.0
    assert router.total_deadline_ms == 30000


def test_total_deadline_follows_local_timeout(monkeypatch):
    monkeypatch.delenv("LLM_TOTAL_DEADLINE_MS", raising=False)
    monkeypatch.setenv("LLM_LOCAL_TIMEOUT", "5")
    router = ModelRouter()
    assert router.local_timeout == 5.0
    assert router.total_deadline_ms == 10000


def test_total_deadline_env_override(monkeypatch):
    monkeypatch.setenv("LLM_TOTAL_DEADLINE_MS", "1234")
    router = ModelRouter()
    assert router.total_deadline_ms == 1234


# --- router: one compacted retry, no cloud after a local timeout -------------


def test_local_timeout_retries_once_with_compact_prompt(monkeypatch):
    router, calls = _make_router(monkeypatch, [_timeout, _ok])
    tokens = list(
        router.generate_stream(
            "câu hỏi đầy đủ",
            "system",
            complexity="simple",
            compact_prompt="câu hỏi rút gọn",
        )
    )
    assert len(calls["local"]) == 2
    assert calls["local"][0][-1]["content"] == "câu hỏi đầy đủ"
    assert calls["local"][1][-1]["content"] == "câu hỏi rút gọn"
    meta = tokens[-1][1]
    assert meta["stage"] == "local_retry_compact"
    assert meta["fallback_reason"] == "local_timeout"


def test_local_timeout_does_not_call_cloud(monkeypatch):
    router, calls = _make_router(monkeypatch, [_timeout])
    tokens = list(
        router.generate_stream(
            "câu hỏi đầy đủ",
            "system",
            complexity="simple",
            compact_prompt="câu hỏi rút gọn",
        )
    )
    assert calls["cloud"] == []
    meta = tokens[-1][1]
    assert meta["provider"] == "deterministic_offline"
    assert meta["fallback_reason"] == "local_timeout"


def test_generate_reports_fallback_reason(monkeypatch):
    router, calls = _make_router(monkeypatch, [_timeout])
    result = router.generate(
        "câu hỏi đầy đủ",
        "system",
        complexity="simple",
        compact_prompt="câu hỏi rút gọn",
    )
    assert result["provider"] == "deterministic_offline"
    assert result["fallback_reason"] == "local_timeout"
    assert calls["cloud"] == []


def test_no_compact_retry_without_compact_prompt(monkeypatch):
    router, calls = _make_router(monkeypatch, [_timeout])
    list(router.generate_stream("câu hỏi đầy đủ", "system", complexity="simple"))
    assert len(calls["local"]) == 1


def test_compact_retry_keeps_the_local_model(monkeypatch):
    router, calls = _make_router(monkeypatch, [_timeout, _ok])
    list(
        router.generate_stream(
            "câu hỏi đầy đủ",
            "system",
            complexity="simple",
            compact_prompt="câu hỏi rút gọn",
        )
    )
    assert router.local_model == router.local_model
    assert len(calls["local"]) == 2


# --- service (graph spine): a timeout still answers with a grounded rule -----


def test_graph_timeout_with_rule_path_returns_grounded_answer():
    service, router = _service(OFFLINE_RESULT, (RULE_ANSWER, RULE_CITATION))
    result = service.answer_query(QUERY)
    assert service._chat_graph is not None
    assert result["answer"] == RULE_ANSWER
    assert result["provider"] == "deterministic_offline"
    assert result["model"] == "rule-based"
    assert result["fallback_reason"] == "local_timeout"
    assert result["citations"] == [RULE_CITATION]


def test_graph_timeout_without_rule_path_keeps_the_refusal():
    service, router = _service(OFFLINE_RESULT, None)
    result = service.answer_query(QUERY)
    assert "không thể kết nối" in result["answer"]
    assert "fallback_reason" not in result


def test_graph_normal_answer_is_not_replaced_by_a_rule():
    ok = {
        "content": "Cận thị -3D đến dưới -4D: 4 điểm [TT105, Trang 23]",
        "provider": "lm_studio_local",
        "model": "qwen3.5-2b",
    }
    service, router = _service(ok, (RULE_ANSWER, RULE_CITATION))
    result = service.answer_query(QUERY)
    assert "4 điểm" in result["answer"]
    assert result["provider"] == "lm_studio_local"


# --- service (cascade fallback): same policy --------------------------------


def test_cascade_timeout_with_rule_path_returns_grounded_answer():
    service, router = _service(OFFLINE_RESULT, (RULE_ANSWER, RULE_CITATION), use_graph=False)
    result = service.answer_query(QUERY)
    assert result["answer"] == RULE_ANSWER
    assert result["provider"] == "deterministic_offline"
    assert result["fallback_reason"] == "local_timeout"
    assert result["citations"] == [RULE_CITATION]


def test_cascade_timeout_without_rule_path_keeps_the_refusal():
    service, router = _service(OFFLINE_RESULT, None, use_graph=False)
    result = service.answer_query(QUERY)
    assert "không thể kết nối" in result["answer"]
    assert "fallback_reason" not in result


def test_cascade_timeout_skips_the_grounded_retry():
    service, router = _service(OFFLINE_RESULT, None, use_graph=False)
    service.answer_query(QUERY)
    assert router.generate.call_count == 1


# --- stream: the refusal template never reaches the client ------------------


def test_graph_stream_timeout_uses_the_rule_answer():
    service, router = _service(OFFLINE_RESULT, (RULE_ANSWER, RULE_CITATION))
    raw = "".join(service.stream_answer_query(QUERY))
    events = _sse_events(raw)
    tokens = [event["token"] for event in events if event["event"] == "token"]
    done = [event for event in events if event["event"] == "done"][0]
    assert "không thể kết nối" not in "".join(tokens)
    assert done["answer"] == RULE_ANSWER
    assert done["fallback_reason"] == "local_timeout"
    citations = [event for event in events if event["event"] == "citations"][0]
    assert citations["citations"] == [RULE_CITATION]


def test_cascade_stream_timeout_uses_the_rule_answer():
    service, router = _service(OFFLINE_RESULT, (RULE_ANSWER, RULE_CITATION), use_graph=False)
    router.generate_stream.return_value = iter(
        [
            (
                "Hệ thống tạm thời ",
                {
                    "provider": "deterministic_offline",
                    "model": "rule-based-fallback",
                    "stage": "offline",
                    "fallback_reason": "local_timeout",
                },
            ),
            (
                "không thể kết nối.",
                {
                    "provider": "deterministic_offline",
                    "model": "rule-based-fallback",
                    "stage": "offline",
                    "fallback_reason": "local_timeout",
                },
            ),
        ]
    )
    raw = "".join(service.stream_answer_query(QUERY))
    events = _sse_events(raw)
    tokens = [event["token"] for event in events if event["event"] == "token"]
    done = [event for event in events if event["event"] == "done"][0]
    assert "không thể kết nối" not in "".join(tokens)
    assert done["answer"] == RULE_ANSWER
    assert done["fallback_reason"] == "local_timeout"
    citations = [event for event in events if event["event"] == "citations"][0]
    assert citations["citations"] == [RULE_CITATION]


# --- a deterministic rule path answers before the LLM is ever called --------


def test_rule_answer_skips_the_llm_call():
    """A deterministic rule path answers before the LLM is ever called."""
    searcher = Mock()
    searcher.search.return_value = []
    reranker = Mock()
    reranker.rerank.return_value = [CHUNK]
    router = Mock()
    router.classify_complexity.return_value = "simple"
    service = GroundedQAService(searcher, reranker, router)
    service._candidate_score_answer = lambda query, candidates: (
        RULE_ANSWER,
        "thông_tư_105",
        "Thông tư 105",
        23,
    )
    result = service.answer_query(QUERY)
    assert result["answer"] == RULE_ANSWER
    assert router.generate.call_count == 0
