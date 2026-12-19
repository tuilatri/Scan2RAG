"""Hybrid Model Router supporting Local LM Studio and 3 Cloud Providers (Gemini, Groq, OpenRouter).

Adheres to:
1. 4GB VRAM Hardware Limit: Prefers lightweight local quantized models (Qwen2.5 1.5B/3B) via LM Studio.
2. Complexity-based Routing:
   - Simple (Factual, 1 clause, 1 table, or single entity lookup) -> Local LM Studio (fallback Cloud).
   - Complex (Cross-document comparison, amendment analysis, multi-hop reasoning) -> Cloud LLM directly.
3. Multi-Cloud Fallback Chain: DEFAULT_CLOUD_PROVIDER -> Gemini -> Groq -> OpenRouter -> Deterministic Offline.
"""

import os
import time
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from openai import APITimeoutError, OpenAI

# Automatically load .env if present
env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    load_dotenv()


CLOUD_TIMEOUT_DEFAULT = 5.0
# The local client runs with ``max_retries=0``: the SDK default (2 hidden
# retries) tripled every timeout and the router called local twice, which is
# what produced the 105 s stalls measured in P72.2.1.
LOCAL_TIMEOUT_DEFAULT = 15.0


class ModelRouter:
    """Intelligent Model Router managing Local LM Studio and 3 Cloud Providers."""

    @staticmethod
    def _local_model_from_env() -> str:
        """Resolve the local model, honoring `SCAN2RAG_EXPERIMENT=NN`."""
        default = os.getenv("LOCAL_LLM_MODEL", "qwen2.5-1.5b-instruct")
        experiment = os.getenv("SCAN2RAG_EXPERIMENT", "").strip()
        if experiment:
            return os.getenv(f"LOCAL_LLM_MODEL_EXPERIMENT_{experiment}") or default
        return default

    def __init__(
        self,
        local_base_url: str | None = None,
        local_model: str | None = None,
        default_cloud_provider: str | None = None,
        timeout: float = LOCAL_TIMEOUT_DEFAULT,
        **kwargs: Any,
    ):
        self.timeout = timeout
        try:
            self.local_timeout = max(
                0.1, float(os.getenv("LLM_LOCAL_TIMEOUT", str(timeout)))
            )
        except (TypeError, ValueError):
            self.local_timeout = LOCAL_TIMEOUT_DEFAULT
        self.total_deadline_ms = self._resolve_total_deadline_ms()
        try:
            self.cloud_timeout = max(0.1, float(os.getenv("LLM_CLOUD_TIMEOUT", CLOUD_TIMEOUT_DEFAULT)))
        except ValueError:
            self.cloud_timeout = CLOUD_TIMEOUT_DEFAULT
        self.local_base_url = local_base_url or os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
        self.local_model = local_model or self._local_model_from_env()
        self.default_cloud_provider = (default_cloud_provider or os.getenv("DEFAULT_CLOUD_PROVIDER", "groq")).lower().strip()
        self.prefer_local = os.getenv("PREFER_LOCAL", "").strip().lower() in {"1", "true", "yes", "on"}

        # Backward compatibility for legacy tests
        if "groq_api_key" in kwargs and kwargs["groq_api_key"] is None:
            # Explicitly disable cloud API keys if kwargs groq_api_key is None
            pass

        # Cloud configs from .env
        self.cloud_configs = {
            "gemini": {
                "base_url": os.getenv("GEMINI_URL", "https://generativelanguage.googleapis.com/v1beta/openai"),
                "api_key": os.getenv("GEMINI_API_KEY"),
                "model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            },
            "groq": {
                "base_url": os.getenv("GROQ_URL", "https://api.groq.com/openai/v1"),
                "api_key": os.getenv("GROQ_API_KEY"),
                "model": os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b"),
            },
            "openrouter": {
                "base_url": os.getenv("OPENROUTER_URL", "https://openrouter.ai/api/v1"),
                "api_key": os.getenv("OPENROUTER_API_KEY"),
                "model": os.getenv("OPENROUTER_MODEL", "google/gemma-4-26b-a4b-it:free"),
            },
        }

        # Initialize Local Client
        # ``max_retries=0`` keeps ``LLM_LOCAL_TIMEOUT`` a real per-call
        # deadline: the router owns the retry policy (one compacted retry).
        self.local_client = OpenAI(
            base_url=self.local_base_url,
            api_key=os.getenv("LM_STUDIO_API_KEY", "lm-studio"),
            timeout=self.local_timeout,
            max_retries=0,
        )

        # Initialize Cloud Clients
        self.cloud_clients: dict[str, OpenAI] = {}
        for provider, cfg in self.cloud_configs.items():
            if cfg["api_key"]:
                try:
                    self.cloud_clients[provider] = OpenAI(
                        base_url=cfg["base_url"],
                        api_key=cfg["api_key"],
                        timeout=self.timeout,
                    )
                except Exception:
                    pass

    def _resolve_total_deadline_ms(self) -> int:
        """Total budget for one routing call.

        Default: one full attempt plus one compacted retry, both bounded by
        ``LLM_LOCAL_TIMEOUT`` (``LLM_TOTAL_DEADLINE_MS`` overrides it).
        """
        raw = os.getenv("LLM_TOTAL_DEADLINE_MS", "")
        try:
            value = int(raw)
        except (TypeError, ValueError):
            value = 0
        if value > 0:
            return value
        return int(self.local_timeout * 2 * 1000)

    @staticmethod
    def _is_timeout_error(exc: BaseException) -> bool:
        """True for the SDK / httpx timeout errors."""
        return isinstance(exc, (APITimeoutError, httpx.TimeoutException))

    def _deadline_exceeded(self, started: float) -> bool:
        """True when the total routing budget is exhausted."""
        if self.total_deadline_ms <= 0:
            return False
        return (time.monotonic() - started) * 1000 >= self.total_deadline_ms

    @staticmethod
    def _local_attempts(
        messages: list[dict[str, str]],
        system_prompt: str,
        compact_prompt: str | None,
        first_stage: str = "",
    ) -> list[tuple[list[dict[str, str]], str]]:
        """Local attempts: full context first, then one compacted retry."""
        attempts: list[tuple[list[dict[str, str]], str]] = [(messages, first_stage)]
        if compact_prompt and compact_prompt != messages[-1]["content"]:
            attempts.append(
                (
                    [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": compact_prompt},
                    ],
                    "local_retry_compact",
                )
            )
        return attempts

    def _call_local(
        self,
        messages: list[dict[str, str]],
        system_prompt: str,
        compact_prompt: str | None,
        temperature: float,
        started: float,
        state: dict[str, Any],
        first_stage: str = "",
    ) -> tuple[str | None, dict[str, Any]]:
        """Call the local provider; retry once with the compacted prompt.

        ``state`` records ``fallback_reason`` / ``timed_out`` for the caller.
        """
        for attempt_messages, stage in self._local_attempts(
            messages, system_prompt, compact_prompt, first_stage
        ):
            if self._deadline_exceeded(started):
                state["fallback_reason"] = state.get("fallback_reason") or "deadline_exceeded"
                return None, {}
            try:
                content = self._call_provider(
                    self.local_client,
                    self.local_model,
                    attempt_messages,
                    temperature,
                    reasoning_effort="none",
                )
            except Exception as exc:
                if self._is_timeout_error(exc):
                    state["fallback_reason"] = "local_timeout"
                    state["timed_out"] = True
                    continue
                break
            if content:
                extra: dict[str, Any] = {}
                if stage == "local_retry_compact":
                    extra["stage"] = stage
                    extra["fallback_reason"] = state.get("fallback_reason", "")
                return content, extra
        return None, {}

    def _stream_local(
        self,
        messages: list[dict[str, str]],
        system_prompt: str,
        compact_prompt: str | None,
        temperature: float,
        complexity: str,
        started: float,
        state: dict[str, Any],
        first_stage: str = "",
    ) -> Any:
        """Yield local tokens; record the outcome in ``state``."""
        for attempt_messages, stage in self._local_attempts(
            messages, system_prompt, compact_prompt, first_stage
        ):
            if self._deadline_exceeded(started):
                state["fallback_reason"] = state.get("fallback_reason") or "deadline_exceeded"
                return
            meta = {
                "provider": "lm_studio_local",
                "model": self.local_model,
                "complexity": complexity,
            }
            if stage:
                meta["stage"] = stage
                if stage == "local_retry_compact":
                    meta["fallback_reason"] = state.get("fallback_reason", "")
            try:
                for tok in self._call_provider_stream(
                    self.local_client,
                    self.local_model,
                    attempt_messages,
                    temperature,
                    reasoning_effort="none",
                ):
                    state["produced"] = True
                    yield tok, meta
                return
            except Exception as exc:
                if self._is_timeout_error(exc) and not state.get("produced"):
                    state["fallback_reason"] = "local_timeout"
                    state["timed_out"] = True
                    continue
                return

    def is_local_available(self) -> bool:
        """Check if local LM Studio server is actively responding."""
        try:
            resp = httpx.get(f"{self.local_base_url}/models", timeout=0.8)
            return resp.status_code == 200
        except Exception:
            return False

    @staticmethod
    def classify_complexity(query: str, context_chunks: list[dict[str, Any]] | None = None) -> str:
        """Classify query into 'simple' (local-first) or 'complex' (cloud-first).

        Criteria for 'complex':
        1. Query contains cross-statute comparison keywords (so sánh, khác nhau, sửa đổi, bổ sung, trước và sau).
        2. Query involves multi-condition exemptions or synthesis.
        3. Retrieved candidate chunks span across multiple different legal documents (e.g. TT 105 and TT 106).
        """
        q_lower = query.lower()
        complex_triggers = [
            "so sánh", "khác nhau", "thay đổi", "sửa đổi", "bổ sung",
            "thông tư 106", "văn bản hợp nhất", "trước và sau", "đối chiếu",
            "tổng hợp", "phân tích", "các trường hợp", "miễn hoãn", "nghĩa vụ quân sự và"
        ]
        if any(trig in q_lower for trig in complex_triggers):
            return "complex"

        # Check multi-document span
        if context_chunks and len(context_chunks) >= 2:
            doc_ids = {c.get("document_id") for c in context_chunks if c.get("document_id")}
            if len(doc_ids) >= 2:
                return "complex"

        return "simple"

    def _call_provider(
        self,
        client: OpenAI,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        reasoning_effort: str | None = None,
    ) -> str:
        options: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 800,
        }
        if reasoning_effort is not None:
            options["reasoning_effort"] = reasoning_effort
        response = client.chat.completions.create(**options)
        return response.choices[0].message.content or ""

    def _call_provider_stream(
        self,
        client: OpenAI,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        timeout: float | None = None,
        reasoning_effort: str | None = None,
    ) -> Any:
        options: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 800,
            "stream": True,
        }
        if timeout is not None:
            options["timeout"] = timeout
        if reasoning_effort is not None:
            options["reasoning_effort"] = reasoning_effort
        response = client.chat.completions.create(**options)
        for chunk in response:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def generate_stream(
        self,
        prompt: str,
        system_prompt: str,
        complexity: str = "simple",
        temperature: float = 0.0,
        compact_prompt: str | None = None,
    ) -> Any:
        """Stream response yielding (token: str, meta: dict) tuples.

        The local client runs with ``max_retries=0`` so ``LLM_LOCAL_TIMEOUT`` is
        a real per-call deadline.  A local timeout is retried **once** with the
        compacted prompt (``stage=local_retry_compact``); the cloud chain is
        then skipped and ``fallback_reason`` tells the caller to answer with a
        grounded rule path instead of the refusal template.
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ]
        started = time.monotonic()
        state: dict[str, Any] = {"produced": False, "timed_out": False, "fallback_reason": ""}

        # 1. Local attempt for simple queries
        if (complexity == "simple" or self.prefer_local) and self.is_local_available():
            yield from self._stream_local(
                messages,
                system_prompt,
                compact_prompt,
                temperature,
                complexity,
                started,
                state,
            )
            if state["produced"]:
                return

        # 2. Cloud Fallback Chain - skipped after a local timeout (P72 policy:
        #    deterministic first, cloud 0).
        if not state["timed_out"]:
            cloud_order = [self.default_cloud_provider]
            for p in ["groq", "gemini", "openrouter"]:
                if p not in cloud_order:
                    cloud_order.append(p)

            for index, provider in enumerate(cloud_order):
                client = self.cloud_clients.get(provider)
                cfg = self.cloud_configs.get(provider)
                if client and cfg and cfg["model"]:
                    if self._deadline_exceeded(started):
                        state["fallback_reason"] = state["fallback_reason"] or "deadline_exceeded"
                        break
                    try:
                        meta = {
                            "provider": f"{provider}_cloud",
                            "model": cfg["model"],
                            "complexity": complexity,
                            "stage": "cloud_failed" if index > 0 else None,
                        }
                        produced = False
                        for tok in self._call_provider_stream(
                            client, cfg["model"], messages, temperature, timeout=self.cloud_timeout
                        ):
                            produced = True
                            yield tok, meta
                        if produced:
                            return
                    except Exception:
                        if index == 0 and self.is_local_available():
                            yield from self._stream_local(
                                messages,
                                system_prompt,
                                compact_prompt,
                                temperature,
                                complexity,
                                started,
                                state,
                                first_stage="local_fallback",
                            )
                            if state["produced"]:
                                return
                            if state["timed_out"]:
                                break
                        continue  # Try next cloud provider

        # 3. If cloud fails but local LM Studio is available
        if not state["timed_out"] and self.is_local_available():
            yield from self._stream_local(
                messages,
                system_prompt,
                compact_prompt,
                temperature,
                complexity,
                started,
                state,
                first_stage="local_fallback",
            )
            if state["produced"]:
                return

        # 4. Deterministic Offline Fallback if all else fails
        offline_meta = {
            "provider": "deterministic_offline",
            "model": "rule-based-fallback",
            "complexity": complexity,
            "stage": "offline",
        }
        if state["fallback_reason"]:
            offline_meta["fallback_reason"] = state["fallback_reason"]
        fallback_msg = (
            "Hệ thống tạm thời không thể kết nối tới các mô hình ngôn ngữ (Cloud Providers hoặc Local LM Studio) "
            "để phân tích câu trả lời chi tiết. Vui lòng tham khảo các đoạn trích dẫn pháp lý chính thức bên dưới."
        )
        for word in fallback_msg.split():
            yield word + " ", offline_meta

    def generate(
        self,
        prompt: str,
        system_prompt: str,
        complexity: str = "simple",
        temperature: float = 0.0,
        compact_prompt: str | None = None,
    ) -> dict[str, Any]:
        """Generate response adhering to complexity routing and multi-cloud fallback.

        Routing Logic:
        1. If 'simple': Try Local LM Studio first. If offline/error -> fallback to Cloud.
        2. If 'complex': Route directly to Cloud Provider (Gemini / Groq / OpenRouter).

        The local client runs with ``max_retries=0`` so ``LLM_LOCAL_TIMEOUT`` is
        a real per-call deadline.  A local timeout is retried once with the
        compacted prompt (``stage=local_retry_compact``); the cloud chain is
        then skipped and ``fallback_reason`` tells the caller to answer with a
        grounded rule path instead of the refusal template.
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ]
        started = time.monotonic()
        state: dict[str, Any] = {"produced": False, "timed_out": False, "fallback_reason": ""}

        # 1. Local attempt for simple queries
        if (complexity == "simple" or self.prefer_local) and self.is_local_available():
            content, extra = self._call_local(
                messages,
                system_prompt,
                compact_prompt,
                temperature,
                started,
                state,
            )
            if content:
                result = {
                    "content": content,
                    "provider": "lm_studio_local",
                    "model": self.local_model,
                    "complexity": complexity,
                }
                result.update(extra)
                return result

        # 2. Cloud Fallback Chain - skipped after a local timeout (P72 policy:
        #    deterministic first, cloud 0).
        if not state["timed_out"]:
            cloud_order = [self.default_cloud_provider]
            for p in ["groq", "gemini", "openrouter"]:
                if p not in cloud_order:
                    cloud_order.append(p)

            for provider in cloud_order:
                client = self.cloud_clients.get(provider)
                cfg = self.cloud_configs.get(provider)
                if client and cfg and cfg["model"]:
                    if self._deadline_exceeded(started):
                        state["fallback_reason"] = state["fallback_reason"] or "deadline_exceeded"
                        break
                    try:
                        content = self._call_provider(client, cfg["model"], messages, temperature)
                        if content:
                            return {
                                "content": content,
                                "provider": f"{provider}_cloud",
                                "model": cfg["model"],
                                "complexity": complexity,
                            }
                    except Exception:
                        continue  # Try next cloud provider

        # 3. If cloud fails but local LM Studio is available, try local even for complex queries
        if not state["timed_out"] and self.is_local_available():
            content, extra = self._call_local(
                messages,
                system_prompt,
                compact_prompt,
                temperature,
                started,
                state,
                first_stage="local_fallback",
            )
            if content:
                result = {
                    "content": content,
                    "provider": "lm_studio_local",
                    "model": self.local_model,
                    "complexity": complexity,
                }
                result.update(extra)
                return result

        # 4. Deterministic Offline Fallback if all else fails
        offline = {
            "content": "Hệ thống tạm thời không thể kết nối tới các mô hình ngôn ngữ (Cloud Providers hoặc Local LM Studio) để phân tích câu trả lời chi tiết. Vui lòng tham khảo các đoạn trích dẫn pháp lý chính thức bên dưới.",
            "provider": "deterministic_offline",
            "model": "rule-based-fallback",
            "complexity": complexity,
        }
        if state["fallback_reason"]:
            offline["fallback_reason"] = state["fallback_reason"]
        return offline
