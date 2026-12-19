"""P71.X4 - unit tests for the shadow gate budget mode.

The shadow gate is the offline pre-filter in front of the acceptance runs: it
must classify the flagged questions with the same vocabulary as
``scripts/acceptance_diff.py`` and it must refuse an unsigned budget.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import acceptance_diff as diff_tool  # noqa: E402
import p71_shadow_retrieval_gate as gate  # noqa: E402

BUDGET_FILE = REPO_ROOT / "docs" / "quality" / "p71_acceptance_budget.json"

SIGNED_BUDGET = {
    "owner_ruling_ref": "test ruling",
    "signed_by": "tuilatri",
    "signed_at": "2026-12-18T00:00:00+00:00",
    "accepted_option": "a",
    "max_changed_questions": 2,
    "max_citation_delta_per_question": 2,
    "protected_metrics": ["answer_hit", "semantic_hit", "citation_doc_hit", "citation_page_hit"],
    "forbidden_question_ids": ["AC-27"],
}


def _chunk(chunk_id: str, content: str = "nội dung") -> dict:
    return {
        "id": chunk_id,
        "content_sha256": gate.sha256_text(content),
        "breadcrumb": "Văn bản > Điều 1",
        "page_number": 3,
        "document_id": "thông_tư_106",
    }


def _capture(questions: dict[str, dict]) -> dict:
    return {"questions": questions}


def _question(query: str = "câu hỏi") -> dict:
    return {
        "query": query,
        "dense": ["chunk_1"],
        "pool": [_chunk("chunk_1")],
        "context": [_chunk("chunk_1")],
        "deterministic": {"provider": "llm_path"},
    }


def _write(tmp_path: Path, name: str, payload: dict) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _budget(**overrides) -> dict:
    payload = dict(SIGNED_BUDGET)
    payload.update(overrides)
    return payload


def _changed(scope: str, rule_changed: bool = False) -> list[dict]:
    return [
        {
            "question_id": "AC-01",
            "provider": "lm_studio_local",
            "scope": scope,
            "pool_diff": {},
            "context_diff": {},
            "rule_changed": rule_changed,
        }
    ]


# --------------------------------------------------------------------------- #
# classification
# --------------------------------------------------------------------------- #


def test_rule_answer_change_is_metric_breaking():
    scored = gate.classify_changed(_changed("rule_answer", True), _budget(), 78)
    assert scored["verdict"] == "FAIL"
    assert scored["classification"]["metric_breaking"] == ["AC-01"]
    assert scored["classification"]["bounded"] == []


def test_context_change_is_bounded():
    scored = gate.classify_changed(_changed("context"), _budget(), 78)
    assert scored["verdict"] == "PASS"
    assert scored["classification"]["bounded"] == ["AC-01"]
    assert scored["no_op_count"] == 77


def test_too_many_bounded_questions_fail():
    changes = [
        {
            "question_id": qid,
            "provider": "lm_studio_local",
            "scope": "context",
            "rule_changed": False,
        }
        for qid in ("AC-01", "AC-02", "AC-03")
    ]
    scored = gate.classify_changed(changes, _budget(max_changed_questions=2), 78)
    assert scored["verdict"] == "FAIL"
    assert any(item["field"] == "max_changed_questions" for item in scored["violations"])


def test_forbidden_question_in_the_shadow_gate_fails():
    changes = [
        {
            "question_id": "AC-27",
            "provider": "lm_studio_local",
            "scope": "context",
            "rule_changed": False,
        }
    ]
    scored = gate.classify_changed(changes, _budget(), 78)
    assert scored["verdict"] == "FAIL"
    assert scored["budget_usage"]["forbidden_hit"] == ["AC-27"]


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _run_compare(tmp_path: Path, budget: Path | None = None, current=None) -> int:
    baseline = _write(tmp_path, "baseline.json", _capture({"AC-01": _question()}))
    current_file = _write(
        tmp_path,
        "current.json",
        _capture({"AC-01": _question()} if current is None else current),
    )
    out = tmp_path / "report.json"
    argv = [
        "compare",
        "--baseline",
        str(baseline),
        "--current",
        str(current_file),
        "--out",
        str(out),
    ]
    if budget is not None:
        argv += ["--budget", str(budget)]
    code = gate.main(argv)
    return code


def test_cli_rejects_an_unsigned_budget(tmp_path):
    payload = _budget()
    payload.pop("signed_by")
    budget_path = _write(tmp_path, "budget.json", payload)
    assert _run_compare(tmp_path, budget_path) == 2


def test_cli_writes_only_the_out_file(tmp_path):
    budget_path = _write(tmp_path, "budget.json", _budget())
    assert _run_compare(tmp_path, budget_path) == 0
    written = sorted(path.name for path in tmp_path.iterdir())
    assert written == ["baseline.json", "budget.json", "current.json", "report.json"]
    payload = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert payload["budget_verdict"] == "PASS"
    assert payload["budget"]["signed_by"] == "tuilatri"


def test_legacy_cli_behaviour_is_preserved(tmp_path):
    """Without a budget the gate still fails when a question changed."""
    changed = _question()
    changed["context"] = [_chunk("chunk_2")]
    assert _run_compare(tmp_path, None, {"AC-01": changed}) == 1
    assert _run_compare(tmp_path, None, {"AC-01": _question()}) == 0


def test_repo_budget_is_accepted_by_the_gate():
    budget = diff_tool.load_budget(BUDGET_FILE)
    assert budget["accepted_option"] == "a"
    scored = gate.classify_changed(_changed("context"), budget, 78)
    assert scored["verdict"] == "PASS"
