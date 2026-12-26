"""Multi-turn plumbing (step 7): API schema + service wrappers + SSE done event.

The resolver itself is pinned in test_conversation_resolver.py; this file pins
the WIRING: history reaches the service, resolution attaches transparency
fields, the stream 'done' event carries them, and the no-history path is
byte-identical to the single-turn behaviour (the frozen gate's guarantee).
"""

import json
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.api.qa_endpoints import QueryRequest
from app.services.qa_service import GroundedQAService

PREV = "Loạn thị 0,5 độ được tính mấy điểm?"
FOLLOWUP = "còn 1,5 độ?"
RESOLVED = "Loạn thị 1,5 độ được tính mấy điểm?"


def _service() -> GroundedQAService:
    searcher = Mock()
    searcher.search.return_value = []
    reranker = Mock()
    reranker.rerank.return_value = []
    router = Mock()
    router.classify_complexity.return_value = "simple"
    return GroundedQAService(hybrid_searcher=searcher, reranker=reranker, model_router=router)


def _history() -> list[dict[str, str]]:
    return [
        {"role": "user", "content": PREV},
        {"role": "assistant", "content": "Theo bảng điểm... 2 điểm."},
    ]


def test_query_request_accepts_and_validates_history():
    req = QueryRequest(query=FOLLOWUP, history=[{"role": "user", "content": PREV}])
    assert len(req.history) == 1
    assert req.history[0].role == "user"
    with pytest.raises(ValidationError):
        QueryRequest(query="x y", history=[{"role": "system", "content": "hi"}])
    # Empty history = single-turn (default).
    assert QueryRequest(query="x y").history == []


def test_answer_query_attaches_transparency_when_resolved():
    qa = _service()
    result = qa.answer_query(FOLLOWUP, history=_history())
    assert result.get("query_resolved") is True
    assert result["resolved_query"] == RESOLVED
    assert result["query"] == FOLLOWUP  # original wording preserved
    assert "3 điểm" in result["answer"]


def test_answer_query_without_history_is_passthrough():
    qa = _service()
    result = qa.answer_query(PREV)
    assert "query_resolved" not in result
    assert "resolved_query" not in result
    assert result["query"] == PREV
    assert "2 điểm" in result["answer"]


def test_answer_query_with_unresolvable_history_is_passthrough():
    qa = _service()
    result = qa.answer_query("còn BMI 17,9?", history=_history())
    assert "query_resolved" not in result
    assert result["query"] == "còn BMI 17,9?"


def test_stream_done_event_carries_resolution():
    qa = _service()
    events = list(qa.stream_answer_query(FOLLOWUP, history=_history()))
    done_events = []
    for event in events:
        if not event.startswith("data: "):
            continue
        try:
            payload = json.loads(event[len("data: "):].strip())
        except ValueError:
            continue
        if payload.get("event") == "done":
            done_events.append(payload)
    assert done_events, "expected a done event"
    assert done_events[0].get("query_resolved") is True
    assert done_events[0]["resolved_query"] == RESOLVED
    assert done_events[0]["query"] == FOLLOWUP


def test_stream_without_history_has_no_resolution_fields():
    qa = _service()
    events = list(qa.stream_answer_query(PREV))
    done_events = [
        json.loads(event[len("data: "):].strip())
        for event in events
        if event.startswith("data: ") and '"event": "done"' in event
    ]
    assert done_events
    assert "query_resolved" not in done_events[0]
    assert "resolved_query" not in done_events[0]
