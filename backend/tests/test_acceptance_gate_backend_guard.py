"""Backend-identity guard of the acceptance gate.

A dead local server is caught after the runs by ``local_model_unavailable``; a
server that answers from the WRONG build is far more dangerous because it looks
like a mass regression. Measured 2026-12-22: restarting the local model through
the LM Studio CLI instead of the pinned ``b13146`` binary made AC-65 fail
``answer_hit`` and added 9 bounded questions while the retrieval context was
unchanged. The gate must refuse to score such a run at all.
"""
from __future__ import annotations

import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import p71_acceptance_gate as gate  # noqa: E402


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def _patch_urlopen(monkeypatch, payload=None, error: Exception | None = None):
    def fake_urlopen(url, timeout=None):  # noqa: ANN001, ANN202
        if error is not None:
            raise error
        assert url.endswith("/props"), url
        return _FakeResponse(payload or {})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)


def test_local_base_url_reads_the_swapped_env_file(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("OTHER=1\nLM_STUDIO_BASE_URL=\"http://localhost:1235/v1\"\n", encoding="utf-8")
    monkeypatch.setattr(gate, "ENV_FILE", env)
    assert gate.local_base_url() == "http://localhost:1235/v1"


def test_server_build_info_reads_the_pinned_build(monkeypatch):
    monkeypatch.setattr(gate, "local_base_url", lambda: "http://localhost:1235/v1")
    _patch_urlopen(monkeypatch, {"build_info": "b13146-ade310008", "model_path": "x.gguf"})
    assert gate.server_build_info() == "b13146-ade310008"


def test_server_build_info_is_none_when_the_server_is_down(monkeypatch):
    monkeypatch.setattr(gate, "local_base_url", lambda: "http://localhost:1235/v1")
    _patch_urlopen(monkeypatch, error=urllib.error.URLError("connection refused"))
    assert gate.server_build_info() is None


def test_server_build_info_is_none_without_the_field(monkeypatch):
    monkeypatch.setattr(gate, "local_base_url", lambda: "http://localhost:1235/v1")
    _patch_urlopen(monkeypatch, {"status": "ok"})
    assert gate.server_build_info() is None


def test_active_baseline_pins_a_build_info():
    """The guard needs the pin on the ACTIVE baseline.

    Archived entries predate the pin concept (the P68 baseline was captured
    before any backend pin existed) and must not be back-filled with a build
    they never ran under - that would invent history.
    """
    index = json.loads(
        (REPO_ROOT / "docs" / "quality" / "acceptance_baselines" / "index.json").read_text(
            encoding="utf-8"
        )
    )
    active = index["active_baseline"]
    assert index["files"], "the baseline index must not be empty"
    pin = (index["files"][active].get("backend_pin") or {})
    assert pin.get("build_info"), f"active baseline {active} has no backend_pin.build_info"
    assert pin["build_info"].startswith("b13146")


def test_baseline_entry_exposes_the_pin_to_the_guard():
    entry_path, meta = gate.baseline_entry(
        REPO_ROOT / "docs" / "quality" / "acceptance_baselines"
    )
    assert entry_path.is_file()
    assert meta["entry"]["backend_pin"]["build_info"]
