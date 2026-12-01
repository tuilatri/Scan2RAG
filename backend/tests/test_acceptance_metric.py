import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.acceptance_run import evaluate, token_present


def test_decimal_comma_matches_dot_expectation():
    assert token_present("1.5", "Cận thị lớn hơn 1,5 diop") is True
    assert token_present("18,0", "BMI nhỏ hơn 18.0") is True


def test_evaluate_reports_semantic_hit_separately():
    question = {
        "expect_refusal": False,
        "expected_answer_tokens": ["1.5"],
        "expected_answer_contains": ["không gọi nhập ngũ"],
        "expected_document_ids": [],
        "expected_pages": [],
    }
    result = {
        "answer": "Cận thị lớn hơn 1,5 diop thì không gọi nhập ngũ.",
        "citations": [], "statuses": [],
    }
    metrics = evaluate(question, result)
    assert metrics["answer_hit"] is True
    assert metrics["semantic_hit"] is True


def test_evaluate_accepts_equivalent_semantic_variants():
    question = {
        "expect_refusal": False,
        "expected_answer_tokens": ["18,0"],
        "expected_answer_contains": [["không gọi nhập ngũ", "không được tuyển chọn"]],
        "expected_document_ids": [],
        "expected_pages": [],
    }
    result = {
        "answer": "Cận thị lớn hơn 1,5 diop không được tuyển chọn.",
        "citations": [], "statuses": [],
    }
    assert evaluate(question, result)["semantic_hit"] is True


def test_decimal_with_sentence_period_still_matches():
    assert token_present("18,0", "BMI 18,0.") is True
    assert token_present("18,0", "BMI 18.0.5") is False


def test_number_boundary_still_enforced():
    assert token_present("4", "Cận thị -3D đến -4D được 4 điểm") is True
    assert token_present("14", "Cận thị -3D đến -4D được 4 điểm") is False
