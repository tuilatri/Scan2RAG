"""Page-level grounding checks for the hard-question draft.

The frozen harness only asks whether an expected token exists *somewhere* in the
cited documents. A set whose expectations have not been vetted by the owner
needs the stronger claim, so this script is the gate for the draft - and these
tests pin that it actually rejects a wrong page instead of waving it through.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import verify_hard_questions as verifier  # noqa: E402

CORPUS = {
    "thong_tu_105": {
        9: "Thời gian tối đa 10 ngày phải có kết luận.",
        23: "Cận thị từ -4D đến dưới -5D được 5 điểm.",
    }
}


def _question(**overrides):
    base = {
        "id": "HQ-TEST",
        "expected_document_ids": ["thong_tu_105"],
        "expected_pages": [23],
        "expected_answer_tokens": ["5"],
        "expect_refusal": False,
    }
    base.update(overrides)
    return base


def test_token_on_the_declared_page_passes():
    assert verifier.check(_question(), CORPUS) == []


def test_token_elsewhere_in_the_same_document_is_flagged():
    problems = verifier.check(_question(expected_pages=[9]), CORPUS)
    assert any("NOT on the declared page" in item for item in problems)


def test_token_missing_everywhere_is_flagged():
    problems = verifier.check(_question(expected_answer_tokens=["99"]), CORPUS)
    assert any("not found" in item for item in problems)


def test_unknown_document_is_flagged():
    problems = verifier.check(_question(expected_document_ids=["khong_ton_tai"]), CORPUS)
    assert any("unknown document" in item for item in problems)


def test_structural_expectation_is_reported_for_a_human():
    problems = verifier.check(
        _question(expectation_type="structural", expected_answer_tokens=["Điều 11"]), CORPUS
    )
    assert any("structural expectation" in item for item in problems)
    assert not any("not found" in item for item in problems)


def test_refusal_questions_skip_the_checks():
    assert verifier.check(_question(expect_refusal=True), CORPUS) == []


def test_dataset_records_its_review_state():
    """The set is only usable as a gate once the owner has approved it."""
    import json

    payload = json.loads(
        (REPO_ROOT / "scripts" / "evaluation_hard_questions.json").read_text(encoding="utf-8")
    )
    assert payload["status"] == "owner_approved"
    approval = payload.get("approval") or {}
    assert approval.get("approved_by"), "an approval must say who approved it"
    assert approval.get("approved_at")
    assert payload["questions"], "the set must not be empty"
    assert all(item.get("why_hard") for item in payload["questions"])
    # The frozen set must stay untouched by this effort.
    frozen = json.loads(
        (REPO_ROOT / "scripts" / "acceptance_questions.json").read_text(encoding="utf-8")
    )
    assert len(frozen["questions"]) == 78
