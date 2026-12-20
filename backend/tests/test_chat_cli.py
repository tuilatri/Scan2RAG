"""Unit tests for scripts/chat_cli.py env resolution and formatting.

The CLI is a measurement tool: its contract is that, by default, it measures
the pinned local backend with cloud keys blanked in-process, so a probe can
never silently become a cloud call. The service itself is not built here.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import chat_cli  # noqa: E402

ENV_KEYS = (
    "LM_STUDIO_BASE_URL",
    "LOCAL_LLM_MODEL",
    "LLM_LOCAL_TIMEOUT",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "OPENROUTER_API_KEY",
    "PREFER_LOCAL",
    "EMBEDDER_DEVICE",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def _args(**overrides):
    import argparse

    base = {
        "local_base_url": None,
        "local_model": None,
        "local_timeout": None,
        "allow_cloud": False,
    }
    base.update(overrides)
    return argparse.Namespace(**base)


def test_resolve_env_defaults_to_pinned_local_and_blanks_cloud():
    applied = chat_cli.resolve_env(_args())
    assert applied["LM_STUDIO_BASE_URL"] == "http://localhost:1235/v1"
    assert applied["LOCAL_LLM_MODEL"] == "qwen3.5-2b"
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY"):
        assert applied[key] == ""


def test_resolve_env_allow_cloud_keeps_existing_keys(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "secret-from-env")
    applied = chat_cli.resolve_env(_args(allow_cloud=True))
    assert "GROQ_API_KEY" not in applied


def test_resolve_env_explicit_overrides_win(monkeypatch):
    monkeypatch.setenv("LM_STUDIO_BASE_URL", "http://localhost:9999/v1")
    applied = chat_cli.resolve_env(
        _args(local_base_url="http://localhost:1234/v1", local_model="m2", local_timeout=30.0)
    )
    assert applied["LM_STUDIO_BASE_URL"] == "http://localhost:1234/v1"
    assert applied["LOCAL_LLM_MODEL"] == "m2"
    assert applied["LLM_LOCAL_TIMEOUT"] == "30.0"


def test_format_citations_includes_document_page_and_breadcrumb():
    lines = chat_cli.format_citations(
        [
            {
                "document_name": "Thông tư 88",
                "document_id": "thông_tư_88",
                "page_number": 23,
                "breadcrumb": "Thông tư 88 > Chương III > Điều 21",
            },
            {"document_id": "thông_tư_106", "page_number": None, "breadcrumb": ""},
        ]
    )
    assert lines[0] == "- Thông tư 88 (Trang 23) | Thông tư 88 > Chương III > Điều 21"
    assert lines[1] == "- thông_tư_106"


def test_slim_chunk_prefers_original_content_length():
    chunk = {
        "id": "c1",
        "document_id": "d1",
        "page_number": 3,
        "breadcrumb": "b",
        "source_tier": "A",
        "packed": True,
        "content": "short",
        "original_content": "much longer original content",
    }
    slim = chat_cli.slim_chunk(chunk)
    assert slim["chars"] == len("much longer original content")
    assert slim["packed"] is True


def test_parse_args_defaults():
    args = chat_cli.parse_args(["cau hoi mau"])
    assert args.question == ["cau hoi mau"]
    assert args.repl is False
    assert args.allow_cloud is False
    assert args.trace is False
    assert args.local_base_url is None


def test_load_questions_skips_blanks_and_comments(tmp_path):
    path = tmp_path / "q.txt"
    path.write_text(
        "# comment\nQuy định cho điểm theo thị lực không kính?\n\n  Thông tư 106 sửa Điều 7 như thế nào?  \n",
        encoding="utf-8",
    )
    assert chat_cli.load_questions(path) == [
        "Quy định cho điểm theo thị lực không kính?",
        "Thông tư 106 sửa Điều 7 như thế nào?",
    ]


def test_import_does_not_build_a_service():
    assert chat_cli.TRACE["prompts"] == 0
    assert callable(chat_cli.build_service)
