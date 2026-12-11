from unittest.mock import Mock, patch

from app.llm.router import ModelRouter


def test_classify_complexity_simple():
    router = ModelRouter()
    query = "Huyết áp bao nhiêu thì đạt loại 1?"
    chunks = [{"document_id": "thông_tư_105", "text": "Điều 5 quy định về phân loại sức khỏe..."}]
    complexity = router.classify_complexity(query, chunks)
    assert complexity == "simple"

def test_classify_complexity_complex():
    router = ModelRouter()
    query = "So sánh sự khác nhau giữa Thông tư 105 và thông tư mới về tiêu chuẩn cận thị?"
    chunks = [
        {"document_id": "thông_tư_105", "text": "Thông tư 105 quy định..."},
        {"document_id": "thông_tư_106", "text": "Thông tư khác..."}
    ]
    complexity = router.classify_complexity(query, chunks)
    assert complexity == "complex"

def test_router_initialization():
    router = ModelRouter()
    assert router.default_cloud_provider in ["groq", "gemini", "openrouter"]
    assert "groq" in router.cloud_configs
    assert "gemini" in router.cloud_configs
    assert "openrouter" in router.cloud_configs

def test_deterministic_offline_fallback():
    router = ModelRouter()
    # Mock all cloud clients to fail
    with patch.object(router, "is_local_available", return_value=False):
        with patch.object(router, "_call_provider", side_effect=Exception("API Error")):
            res = router.generate("Câu hỏi kiểm tra", "System prompt", complexity="complex")
            assert res["provider"] == "deterministic_offline"
            assert res["model"] == "rule-based-fallback"
            assert "Hệ thống tạm thời không thể kết nối" in res["content"]


def test_prefer_local_complex_uses_local(monkeypatch):
    monkeypatch.setenv("PREFER_LOCAL", "true")
    router = ModelRouter()
    with patch.object(router, "is_local_available", return_value=True), patch.object(
        router, "_call_provider", return_value="local answer"
    ):
        result = router.generate("Câu hỏi kiểm tra", "System prompt", complexity="complex")
    assert result["provider"] == "lm_studio_local"
    assert result["complexity"] == "complex"


def test_complex_without_prefer_local_uses_cloud(monkeypatch):
    monkeypatch.delenv("PREFER_LOCAL", raising=False)
    router = ModelRouter()
    router.cloud_clients = {"groq": Mock()}
    with patch.object(router, "_call_provider", return_value="cloud answer"):
        result = router.generate("Câu hỏi kiểm tra", "System prompt", complexity="complex")
    assert result["provider"] == "groq_cloud"


def test_call_provider_sends_reasoning_effort_when_set():
    router = ModelRouter()
    client = Mock()
    response = Mock()
    response.choices = [Mock(message=Mock(content="ok"))]
    client.chat.completions.create = Mock(return_value=response)
    messages = [{"role": "user", "content": "q"}]
    assert router._call_provider(client, "m", messages, 0.0, reasoning_effort="none") == "ok"
    assert client.chat.completions.create.call_args.kwargs["reasoning_effort"] == "none"
    router._call_provider(client, "m", messages, 0.0)
    assert "reasoning_effort" not in client.chat.completions.create.call_args.kwargs


def test_generate_empty_local_falls_through_to_cloud(monkeypatch):
    monkeypatch.setenv("PREFER_LOCAL", "true")
    router = ModelRouter()
    router.cloud_clients = {"groq": Mock()}
    calls: list[str | None] = []

    def fake_call(client, model, messages, temperature, reasoning_effort=None):
        calls.append(reasoning_effort)
        return "" if len(calls) == 1 else "cloud answer"

    with patch.object(router, "is_local_available", return_value=True), patch.object(
        router, "_call_provider", side_effect=fake_call
    ):
        result = router.generate("Câu hỏi kiểm tra", "System prompt", complexity="simple")
    assert result["provider"] == "groq_cloud"
    assert calls[0] == "none"


def test_generate_stream_empty_local_falls_through_to_cloud(monkeypatch):
    monkeypatch.setenv("PREFER_LOCAL", "true")
    router = ModelRouter()
    router.cloud_clients = {"groq": Mock()}

    def fake_stream(client, model, messages, temperature, timeout=None, reasoning_effort=None):
        if reasoning_effort == "none":
            yield from []
        else:
            yield "cloud "
            yield "answer"

    with patch.object(router, "is_local_available", return_value=True), patch.object(
        router, "_call_provider_stream", side_effect=fake_stream
    ):
        tokens = list(router.generate_stream("Câu hỏi kiểm tra", "System prompt", complexity="simple"))
    assert "".join(t for t, _m in tokens) == "cloud answer"
    assert tokens[0][1]["provider"] == "groq_cloud"
