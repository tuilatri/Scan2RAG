import json

from app.graph.eligibility_graph import EligibilityGraph


def test_decide_multi_compound_query():
    graph = EligibilityGraph.build()
    result = graph.decide_multi(
        "thế cận thị 3 độ và loạn thị 3 độ và BMI hơn 30 thì sao?"
    )
    assert result["disqualified"] is True
    statuses = {
        (item["condition"], item["status"]) for item in result["decisions"]
    }
    assert ("myopia", "disqualified") in statuses
    assert ("bmi", "disqualified") in statuses
    # 2026-12-26 (canonical 2b): the astigmatism facts are signed, so the
    # containment branch scores "loạn thị 3 độ" (≥1D -> 3 điểm) instead of
    # reporting a missing fact.
    assert ("astigmatism", "scored") in statuses
    asth = next(i for i in result["decisions"] if i["condition"] == "astigmatism")
    assert asth["conclusion"] == "3 điểm"


def _graph(tmp_path):
    facts = tmp_path / "facts.json"
    rules = tmp_path / "rules.json"
    facts.write_text(json.dumps({"facts": [
        {
            "id": "f1", "document_id": "thông_tư_105", "page": 23,
            "condition": "- Viễn thị từ + 3D đến dưới + 4D", "value": 5,
            "authoritative": True, "evidence_image": "x.png",
        },
        {
            "id": "f2", "document_id": "thông_tư_105", "page": 23,
            "condition": "- Bị loại", "value": 6, "authoritative": False,
            "evidence_image": "x.png",
        },
    ]}), encoding="utf-8")
    rules.write_text(json.dumps({"rules": [{
        "id": "r1", "condition": "không gọi nhập ngũ", "page": 2,
        "raw_text": "Không gọi nhập ngũ đối với viễn thị các mức độ",
    }]}), encoding="utf-8")
    return EligibilityGraph.build(facts, rules)


def test_condition_kind_detection():
    assert EligibilityGraph.condition_kind("viễn thị có phải đi không") == "refraction"
    assert EligibilityGraph.condition_kind("loạn thị có phải đi không") == "astigmatism"
    assert EligibilityGraph.condition_kind("BMI dưới 18") == "bmi"


def test_supporting_facts_excludes_non_authoritative(tmp_path):
    graph = _graph(tmp_path)
    facts = graph.supporting_facts("viễn thị có phải đi không")
    assert [fact["id"] for fact in facts] == ["f1"]


def test_decide_vien_thi_is_not_called(tmp_path):
    decision = _graph(tmp_path).decide("viễn thị có phải đi nghĩa vụ quân sự không")
    assert decision["decided"] is True
    assert "không gọi nhập ngũ" in decision["conclusion"]
    assert "r1" in decision["rule_ids"]


def test_decide_can_thi_boundary(tmp_path):
    graph = _graph(tmp_path)
    assert graph.decide("cận thị 2D có đi được không")["decided"] is True
    assert graph.decide("cận thị 1,2D có bị loại không")["decided"] is False


def test_decide_bmi_and_astigmatism(tmp_path):
    graph = _graph(tmp_path)
    assert graph.decide("BMI dưới 17 có đạt không")["decided"] is True
    assert graph.decide("BMI dưới 18,0 có đạt không")["decided"] is True
    assert graph.decide("BMI trên 29,9 có đạt không")["decided"] is True
    loan = graph.decide("loạn thị có phải đi nghĩa vụ quân sự không")
    assert loan["decided"] is False
    # Appendix I muc 4 bands are stated in the conclusion (measured
    # 2026-12-24: the previous "chưa có điểm đã kiểm chứng" wording claimed
    # the >=1D band was uncertified - false against TT105 p23-24).
    assert "Phụ lục I" in loan["conclusion"]
    assert "3 điểm" in loan["conclusion"]


def test_decide_bare_bmi_uses_strict_source_thresholds(tmp_path):
    graph = _graph(tmp_path)
    assert graph.decide("BMI 17,9 có đạt không")["decided"] is True
    assert graph.decide("BMI 30,5 có đạt không")["decided"] is True
    # Strict source wording: "nho hon 18,0 hoac lon hon 29,9".
    assert graph.decide("BMI 18,0 có đạt không")["decided"] is False
    assert graph.decide("BMI 29,9 có đạt không")["decided"] is False
    assert graph.decide("BMI 22,0 có đạt không")["decided"] is False


def test_decide_multi_bare_bmi_disqualifies(tmp_path):
    graph = _graph(tmp_path)
    decision = graph.decide_multi("cận thị 3 độ và BMI 17,9 thì sao?")
    bmi = next(d for d in decision["decisions"] if d["condition"] == "bmi")
    assert bmi["status"] == "disqualified"
    assert bmi["label"] == "BMI 17,9"
    decision = graph.decide_multi("cận thị 3 độ và BMI 22,0 thì sao?")
    bmi = next(d for d in decision["decisions"] if d["condition"] == "bmi")
    assert bmi["status"] != "disqualified"


def test_summary_contains_rule_and_fact_citations(tmp_path):
    graph = _graph(tmp_path)
    summary = graph.summary("viễn thị có phải đi không")
    assert "CANONICAL RULE CHAIN" in summary
    assert "trang 2" in summary
    assert "trang 23" in summary
    assert "5 điểm" in summary
