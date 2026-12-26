"""Astigmatism band rule (canonical 2b, owner-approved 2026-12-26).

Before this rule the canonical docx store had no matchable astigmatism fact
(the '< 1D' row existed without its section label; the '≥ 1D | 3' row had
been dropped by the importer and its slot filled by a pterygium row), so
concrete-value questions fell through to the section listing, which showed
BOTH bands without concluding (measured: probe ASTH05). The signed facts now
carry band boundaries; these tests pin the containment, the deferral guards,
and the decide_multi branch that replaced the score-vs-diopter exact match.
"""

from app.graph.eligibility_graph import EligibilityGraph
from app.grounding.astigmatism_bands import (
    answer_astigmatism_band,
    astigmatism_bands,
    band_for,
    band_label,
)


def test_bands_parsed_from_signed_facts():
    bands = astigmatism_bands()
    assert len(bands) == 2
    assert {b["score"] for b in bands} == {2, 3}
    assert all(b["document_id"] == "thông_tư_105" and b["page"] == 23 for b in bands)
    assert all(b["fact_id"] for b in bands)


def test_containment_boundaries():
    bands = astigmatism_bands()
    # Both signed bands share bound 1.0 (< 1D and ≥ 1D), so select by operator.
    low = next(b for b in bands if b["op"] == "<")
    high = next(b for b in bands if b["op"] == "≥")
    assert band_for(0.5, bands) is low
    assert band_for(0.9, bands) is low
    assert band_for(1.0, bands) is high  # "≥ 1D" is inclusive at the boundary
    assert band_for(1.5, bands) is high
    assert band_for(3.0, bands) is high
    assert band_label(low) == "loạn thị dưới 1D (sinh lý)"
    assert band_label(high) == "loạn thị từ 1D trở lên"


def test_concrete_values_answer_single_band():
    for query, score_token in (
        ("Loạn thị 0,5 độ được tính mấy điểm?", "2 điểm"),
        ("Loạn thị 0,5D được tính mấy điểm?", "2 điểm"),
        ("Loạn thị 1 độ được tính mấy điểm?", "3 điểm"),
        ("Loạn thị 1,5 độ được tính mấy điểm?", "3 điểm"),
    ):
        answer = answer_astigmatism_band(query)
        assert answer is not None, query
        text, doc, _name, page = answer
        assert score_token in text, query
        assert doc == "thông_tư_105" and page == 23, query
        # The answer must conclude ONE band, never list both (the ASTH05 defect).
        assert ("2 điểm" in text) != ("3 điểm" in text), query


def test_questions_without_value_or_intent_defer():
    assert answer_astigmatism_band("Loạn thị có được gọi nhập ngũ không?") is None
    # No score intent -> eligibility path, not the score rule.
    assert answer_astigmatism_band("Loạn thị 0,5 độ có được gọi nhập ngũ không?") is None
    # A different condition entirely.
    assert answer_astigmatism_band("Người cận thị 3 diop được tính mấy điểm?") is None


def test_document_naming_other_than_tt105_defers():
    assert (
        answer_astigmatism_band(
            "Loạn thị 0,5 độ theo văn bản hợp nhất 88 được mấy điểm?"
        )
        is None
    )
    hit = answer_astigmatism_band("Loạn thị 0,5 độ theo Thông tư 105 được mấy điểm?")
    assert hit is not None and hit[1] == "thông_tư_105"


def test_decide_multi_uses_band_containment():
    graph = EligibilityGraph.build()

    def asth_decision(query):
        dec = graph.decide_multi(query)
        return [
            d
            for d in dec.get("decisions") or []
            if d.get("condition") == "astigmatism"
        ][0]

    low = asth_decision("Loạn thị 0,5 độ có được gọi nhập ngũ không?")
    assert low.get("status") == "scored" and low.get("conclusion") == "2 điểm"
    high = asth_decision("Loạn thị 1,5 độ có được gọi nhập ngũ không?")
    assert high.get("status") == "scored" and high.get("conclusion") == "3 điểm"
    # Value-less shapes keep the undecided status (AC-14/AC-52 unchanged).
    bare = asth_decision("Loạn thị có phải đi nghĩa vụ quân sự không?")
    assert bare.get("status") == "undecided_missing_fact"
