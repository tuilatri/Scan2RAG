"""P71.X4 - unit tests for the acceptance diff and the owner-signed budget.

The budget is the only way a corpus patch may leave a bounded drift on the
frozen 78-question set, so the tests pin down both halves of the contract:

* an unsigned / malformed budget is rejected before anything is measured;
* a signed budget never lets a metric regression, a refusal marker, a provider
  change or a cloud fallback pass.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import acceptance_diff as diff_tool  # noqa: E402

BUDGET_FILE = REPO_ROOT / "docs" / "quality" / "p71_acceptance_budget.json"

SIGNED_BUDGET = {
    "owner_ruling_ref": "test ruling",
    "signed_by": "tuilatri",
    "signed_at": "2026-12-18T00:00:00+00:00",
    "accepted_option": "a",
    "max_changed_questions": 2,
    "max_citation_delta_per_question": 2,
    "protected_metrics": [
        "answer_hit",
        "semantic_hit",
        "citation_doc_hit",
        "citation_page_hit",
    ],
    "forbidden_question_ids": ["AC-27"],
}


def _record(
    qid: str,
    answer: str = "Câu trả lời.",
    citations: list[tuple[str, int]] | None = None,
    provider: str = "lm_studio_local",
    metrics: dict | None = None,
) -> dict:
    base_metrics = {
        "answer_hit": True,
        "semantic_hit": None,
        "citation_doc_hit": True,
        "citation_page_hit": None,
        "refusal_marker": False,
        "secondary_cloud_used": False,
        "local_fallback_used": False,
    }
    if metrics:
        base_metrics.update(metrics)
    payload = list(citations if citations is not None else [("thông_tư_106", 3)])
    return {
        "id": qid,
        "query": f"câu {qid}",
        "expected": {"document_ids": [], "pages": [], "tokens": [], "expect_refusal": False},
        "result": {
            "answer": answer,
            "citations": [
                {"document_id": doc, "page_number": page, "breadcrumb": f"{doc} > p{page}"}
                for doc, page in payload
            ],
            "provider": provider,
            "model": "qwen3.5-2b",
            "latency_ms": 10.0,
        },
        "metrics": base_metrics,
    }


def _report(records: list[dict]) -> dict:
    return {"summary": {}, "results": {"local": {"records": records}}}


def _write(tmp_path: Path, name: str, payload: dict) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _budget(**overrides) -> dict:
    payload = dict(SIGNED_BUDGET)
    payload.update(overrides)
    return payload


def _apply(left: dict, right: dict, budget: dict | None = None):
    questions = {
        qid: diff_tool.classify_question(left, right, budget["protected_metrics"])
        for qid in [left["id"]]
    }
    if budget is None:
        return questions, None
    return questions, diff_tool.apply_budget(questions, budget)


# --------------------------------------------------------------------------- #
# budget validation
# --------------------------------------------------------------------------- #


def test_unsigned_budget_is_rejected(tmp_path):
    payload = _budget()
    payload.pop("signed_by")
    path = _write(tmp_path, "budget.json", payload)
    with pytest.raises(diff_tool.BudgetError):
        diff_tool.load_budget(path)


def test_budget_without_ruling_reference_is_rejected(tmp_path):
    payload = _budget(owner_ruling_ref="   ")
    path = _write(tmp_path, "budget.json", payload)
    with pytest.raises(diff_tool.BudgetError):
        diff_tool.load_budget(path)


@pytest.mark.parametrize("field", ["max_changed_questions", "max_citation_delta_per_question"])
def test_budget_with_invalid_number_is_rejected(tmp_path, field):
    for invalid in (-1, 1.5, "2", True, None):
        path = _write(tmp_path, "budget.json", _budget(**{field: invalid}))
        with pytest.raises(diff_tool.BudgetError):
            diff_tool.load_budget(path)


def test_budget_with_unknown_option_is_rejected(tmp_path):
    path = _write(tmp_path, "budget.json", _budget(accepted_option="z"))
    with pytest.raises(diff_tool.BudgetError):
        diff_tool.load_budget(path)


def test_repo_budget_is_signed_and_valid():
    budget = diff_tool.load_budget(BUDGET_FILE)
    assert budget["accepted_option"] == "a"
    assert budget["max_changed_questions"] >= 0
    assert budget["max_citation_delta_per_question"] >= 0
    # TT106 batch ruling 2026-12-19: AC-27 excepted (metrics intact, bounded).
    assert budget["forbidden_question_ids"] == []


# --------------------------------------------------------------------------- #
# classification
# --------------------------------------------------------------------------- #


def test_identical_reports_are_a_pass(tmp_path):
    left = _write(tmp_path, "left.json", _report([_record("AC-01")]))
    right = _write(tmp_path, "right.json", _report([_record("AC-01")]))
    report = diff_tool.build_report(left, right, "local", diff_tool.load_budget(BUDGET_FILE))
    assert report["all_diffs_empty"] is True
    assert report["verdict"] == "PASS"
    assert report["violations"] == []


def test_legacy_mode_reports_diffs_without_verdict(tmp_path):
    left = _write(tmp_path, "left.json", _report([_record("AC-01")]))
    right = _write(
        tmp_path,
        "right.json",
        _report([_record("AC-01", answer="Câu trả lời khác")]),
    )
    report = diff_tool.build_report(left, right, "local", None)
    assert report["verdict"] is None
    assert "AC-01" in report["answer_diffs"]
    assert report["all_diffs_empty"] is False


def test_citation_page_change_is_detected(tmp_path):
    """The legacy %TEMP% diff read ``page`` instead of ``page_number``."""
    left = _write(tmp_path, "left.json", _report([_record("AC-01", citations=[("tt106", 3)])]))
    right = _write(tmp_path, "right.json", _report([_record("AC-01", citations=[("tt106", 7)])]))
    report = diff_tool.build_report(left, right, "local", diff_tool.load_budget(BUDGET_FILE))
    assert "AC-01" in report["citation_diffs"]
    assert report["citation_diffs"]["AC-01"]["pages"]["removed"] == ["tt106:3"]
    assert report["citation_diffs"]["AC-01"]["pages"]["added"] == ["tt106:7"]


@pytest.mark.parametrize(
    "right_record, expected_reason",
    [
        (_record("AC-01", metrics={"answer_hit": False}), "metric_regression"),
        (_record("AC-01", metrics={"refusal_marker": True}), "refusal_marker_on"),
        (_record("AC-01", provider="deterministic_offline"), "provider_changed"),
        (_record("AC-01", metrics={"secondary_cloud_used": True}), "cloud_fallback_used"),
    ],
)
def test_hard_rules_are_metric_breaking(right_record, expected_reason):
    left = _record("AC-01")
    questions, applied = _apply(left, right_record, _budget())
    assert questions["AC-01"]["classification"] == "metric_breaking"
    assert any(expected_reason in reason for reason in questions["AC-01"]["reasons"])
    assert applied["verdict"] == "FAIL"


def test_metric_regression_fails_even_when_the_budget_is_empty():
    left = _record("AC-01")
    right = _record("AC-01", metrics={"answer_hit": False})
    questions, applied = _apply(left, right, _budget(max_changed_questions=0))
    assert applied["verdict"] == "FAIL"
    assert applied["violations"][0]["kind"] == "metric_breaking"


# --------------------------------------------------------------------------- #
# budget application
# --------------------------------------------------------------------------- #


def test_bounded_change_consumes_the_budget():
    left = _record("AC-01")
    right = _record("AC-01", answer="Câu trả lời khác")
    questions, applied = _apply(left, right, _budget())
    assert questions["AC-01"]["classification"] == "bounded"
    assert applied["verdict"] == "PASS"
    assert applied["budget_usage"]["used_changed_questions"] == 1


def test_too_many_changed_questions_fail():
    questions = {
        qid: {
            "classification": "bounded",
            "reasons": [],
            "citation_abs_count_delta": 0,
        }
        for qid in ("AC-01", "AC-02", "AC-03")
    }
    applied = diff_tool.apply_budget(questions, _budget(max_changed_questions=2))
    assert applied["verdict"] == "FAIL"
    assert any(item["field"] == "max_changed_questions" for item in applied["violations"])


def test_citation_delta_above_the_limit_fails():
    questions = {
        "AC-01": {
            "classification": "bounded",
            "reasons": [],
            "citation_abs_count_delta": 3,
        }
    }
    applied = diff_tool.apply_budget(questions, _budget(max_citation_delta_per_question=2))
    assert applied["verdict"] == "FAIL"
    assert any(
        item["field"] == "max_citation_delta_per_question" for item in applied["violations"]
    )


def test_forbidden_question_fails_even_when_the_budget_allows_it():
    left = _record("AC-27")
    right = _record("AC-27", answer="Câu trả lời khác")
    questions, applied = _apply(left, right, _budget())
    assert applied["verdict"] == "FAIL"
    assert applied["budget_usage"]["forbidden_hit"] == ["AC-27"]
    assert any(item["kind"] == "forbidden_question" for item in applied["violations"])


def test_citation_loss_is_counted_as_a_bounded_change():
    left = _record("AC-26", citations=[("tt106", 3), ("tt106", 2), ("tt106", 19)])
    right = _record("AC-26", citations=[("tt106", 3)])
    questions, applied = _apply(left, right, _budget())
    assert questions["AC-26"]["citation_abs_count_delta"] == 2
    assert applied["verdict"] == "PASS"
    assert applied["budget_usage"]["used_max_citation_delta"] == 2


# --------------------------------------------------------------------------- #
# known baseline drift exceptions (P72.D1, KNOWN_TRAPS #108)
# --------------------------------------------------------------------------- #

EXCEPTION = {
    "question_id": "AC-39",
    "metric": "citation_doc_hit",
    "ruling_ref": "docs/quality/p72_d1_ac39_ruling.json",
}


def test_known_drift_exception_downgrades_only_the_named_metric():
    left = _record("AC-39", citations=[("hdqg", 3), ("tt88", 23)])
    right = _record(
        "AC-39",
        citations=[("hdqg", 3)],
        metrics={"citation_doc_hit": False},
    )
    questions, applied = _apply(left, right, _budget(known_baseline_drift=[EXCEPTION]))
    assert questions["AC-39"]["classification"] == "metric_breaking"
    assert applied["classification"]["known_drift"] == ["AC-39"]
    assert applied["classification"]["metric_breaking"] == []
    assert applied["budget_usage"]["known_drift_hit"] == ["AC-39"]
    assert applied["verdict"] == "PASS"
    assert applied["violations"] == []


def test_known_drift_exception_does_not_cover_other_metrics():
    left = _record("AC-39")
    right = _record(
        "AC-39",
        metrics={"citation_doc_hit": False, "answer_hit": False},
    )
    _, applied = _apply(left, right, _budget(known_baseline_drift=[EXCEPTION]))
    assert applied["classification"]["metric_breaking"] == ["AC-39"]
    assert applied["verdict"] == "FAIL"


def test_known_drift_exception_does_not_cover_a_refusal_flip():
    left = _record("AC-39")
    right = _record(
        "AC-39",
        metrics={"citation_doc_hit": False, "refusal_marker": True},
    )
    _, applied = _apply(left, right, _budget(known_baseline_drift=[EXCEPTION]))
    assert applied["classification"]["metric_breaking"] == ["AC-39"]
    assert applied["verdict"] == "FAIL"


def test_without_exception_the_same_regression_still_fails():
    left = _record("AC-39")
    right = _record("AC-39", metrics={"citation_doc_hit": False})
    _, applied = _apply(left, right, _budget())
    assert applied["verdict"] == "FAIL"
    assert applied["classification"].get("known_drift", []) == []


@pytest.mark.parametrize(
    "drift",
    [
        [{"question_id": "AC-39", "metric": "answer", "ruling_ref": "r"}],
        [{"question_id": "AC-39", "metric": "citation_doc_hit"}],
        [{"question_id": "AC-39", "metric": "citation_doc_hit", "ruling_ref": "  "}],
        [{"metric": "citation_doc_hit", "ruling_ref": "r"}],
        [
            {"question_id": "AC-39", "metric": "citation_doc_hit", "ruling_ref": "r"},
            {"question_id": "AC-39", "metric": "citation_doc_hit", "ruling_ref": "r2"},
        ],
        "AC-39",
        ["AC-39"],
    ],
)
def test_malformed_known_drift_is_rejected(tmp_path, drift):
    path = _write(tmp_path, "budget.json", _budget(known_baseline_drift=drift))
    with pytest.raises(diff_tool.BudgetError):
        diff_tool.load_budget(path)


def test_repo_budget_carries_only_the_signed_ac39_exception():
    budget = diff_tool.load_budget(BUDGET_FILE)
    assert budget["known_baseline_drift"] == [EXCEPTION]
    # The P72.D1 amendment must not widen any signed number.
    assert budget["max_changed_questions"] == 2
    assert budget["max_citation_delta_per_question"] == 2
    assert budget["forbidden_question_ids"] == []


def test_repo_baseline_is_the_pinned_b13146_reference():
    """Re-baseline ruling 2026-12-19: pin the backend, not the wording."""
    import hashlib

    baseline_dir = REPO_ROOT / "docs" / "quality" / "acceptance_baselines"
    index = json.loads((baseline_dir / "index.json").read_text(encoding="utf-8"))
    payload = json.loads(BUDGET_FILE.read_text(encoding="utf-8"))
    assert index["active_baseline"] == "b13146_ac39_deterministic_acceptance1.json"
    assert payload["baseline_ref"].endswith("/b13146_ac39_deterministic_acceptance1.json")
    entry = index["files"]["b13146_ac39_deterministic_acceptance1.json"]
    actual = hashlib.sha256(
        (baseline_dir / "b13146_ac39_deterministic_acceptance1.json").read_bytes()
    ).hexdigest().upper()
    assert actual == entry["sha256"]
    assert "b13146" in entry["backend_pin"]["engine"]
    assert entry["summary"]["answer_hit"] == "78/78"
    # AC-39 ("Khám sức khỏe nghĩa vụ quân sự có đo huyết áp không?") is a
    # standing known_baseline_drift (P72.D1): its citation_doc reads 67/68 or
    # 68/68 depending on the LLM run, and its answer stays correct either way
    # (answer_hit is 78/78). The baseline snapshot captures whichever value the
    # gate produced, so do not pin it to one. A value BELOW 67/68 would signal a
    # new drift beyond AC-39 and must fail here.
    assert entry["summary"]["citation_doc_hit"] in ("67/68", "68/68")


def test_gate_selects_the_active_baseline_not_the_first_file(tmp_path):
    import p71_acceptance_gate as gate

    for name in ("aaa.json", "zzz.json"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    index = {
        "active_baseline": "zzz.json",
        "files": {"aaa.json": {"sha256": ""}, "zzz.json": {"sha256": ""}},
    }
    (tmp_path / "index.json").write_text(json.dumps(index), encoding="utf-8")
    path, meta = gate.baseline_entry(tmp_path)
    assert path.name == "zzz.json"
    assert meta["name"] == "zzz.json"


def test_gate_rejects_an_active_baseline_missing_from_the_index(tmp_path):
    import p71_acceptance_gate as gate

    index = {"active_baseline": "nope.json", "files": {"aaa.json": {"sha256": ""}}}
    (tmp_path / "index.json").write_text(json.dumps(index), encoding="utf-8")
    with pytest.raises(RuntimeError):
        gate.baseline_entry(tmp_path)
