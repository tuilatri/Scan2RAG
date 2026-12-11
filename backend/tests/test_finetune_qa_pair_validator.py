"""P18: QA-pair validator tests for the fine-tune pilot (no training involved)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "finetune" / "validate_qa_pairs.py"

CORPUS_TEXTS = [
    "Cận thị từ -3D đến dưới -4D: 4 điểm. Thông tư 105/2023/TT-BQP.",
    "Loạn thị không được tạm hoãn nghĩa vụ quân sự.",
]
ACCEPTANCE = [
    {
        "id": "AC-99",
        "query": "Thủ tục nhập ngũ diễn ra khi nào?",
        "expected_answer_tokens": ["tháng 12"],
        "expected_document_ids": ["thông_tư_105"],
        "expected_pages": [1],
    }
]


def _validator():
    spec = importlib.util.spec_from_file_location("validate_qa_pairs", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _pair(**overrides: object) -> dict:
    pair = {
        "id": "P18-VISION-001",
        "question": "Cận thị từ -3D đến dưới -4D được mấy điểm?",
        "answer": "4 điểm",
        "evidence_span": "Cận thị từ -3D đến dưới -4D: 4 điểm",
        "document_id": "thông_tư_105",
        "page": 23,
        "fact_family": "vision",
        "source_sha256": "aaa111",
        "reviewer": "Hà Minh Trí",
        "review_date": "2026-12-10",
        "evidence_checked": True,
        "split": "train",
    }
    pair.update(overrides)
    return pair


def _errors(pairs: list[dict], acceptance: list[dict] | None = None) -> list[str]:
    module = _validator()
    return module.validate_pairs(pairs, CORPUS_TEXTS, acceptance or ACCEPTANCE).errors


def test_valid_pair_has_no_errors() -> None:
    report = _validator().validate_pairs([_pair()], CORPUS_TEXTS, ACCEPTANCE)
    assert report.ok is True and report.errors == [] and report.stats["pairs"] == 1


def test_missing_field_is_rejected() -> None:
    pair = _pair()
    pair.pop("evidence_span")
    assert any("missing_field" in error for error in _errors([pair]))


def test_fake_evidence_span_is_rejected() -> None:
    assert any("evidence_span_not_in_corpus" in error for error in _errors([_pair(evidence_span="không có trong corpus")]))


def test_acceptance_exact_leak_is_rejected() -> None:
    pair = _pair(question=ACCEPTANCE[0]["query"], answer="tháng 12", evidence_span="", page=1)
    assert any("acceptance_leak_exact" in error for error in _errors([pair]))


def test_acceptance_paraphrase_leak_is_rejected() -> None:
    acceptance = [{
        "id": "AC-01",
        "query": "Cận thị từ -3D đến dưới -4D được mấy điểm nvqs?",
        "expected_answer_tokens": ["4"],
        "expected_document_ids": ["thông_tư_105"],
        "expected_pages": [23],
    }]
    assert any("acceptance_leak_paraphrase" in error for error in _errors([_pair()], acceptance))


def test_duplicate_pair_is_rejected() -> None:
    first = _pair()
    second = _pair(id="P18-VISION-002")
    assert any("duplicate_pair" in error for error in _errors([first, second]))


def test_agent_reviewer_is_rejected() -> None:
    assert any("bad_reviewer" in error for error in _errors([_pair(reviewer="agent")]))


def test_train_val_group_leak_is_rejected() -> None:
    train = _pair()
    val = _pair(
        id="P18-VISION-002",
        question="Loạn thị có được tạm hoãn nghĩa vụ quân sự không?",
        answer="Không",
        evidence_span="Loạn thị không được tạm hoãn nghĩa vụ quân sự",
        split="val",
    )
    assert any("train_val_group_leak" in error for error in _errors([train, val]))
