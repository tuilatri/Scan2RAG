from app.grounding.authority_gate import gate_answer, gate_context, usable_chunks


def test_only_authority_tiers_are_usable():
    chunks = [
        {"source_tier": "A", "content": "18/10 = 2 điểm"},
        {"source_tier": "B", "content": "Thông tư 105"},
        {"source_tier": "C", "content": "OCR candidate"},
        {"source_tier": "D", "content": "unverified"},
        {"source_tier": "A", "is_superseded": True, "content": "old rule"},
    ]
    assert len(usable_chunks(chunks)) == 2


def test_gate_context_blocks_without_authoritative_source():
    result = gate_context("cận thị mấy điểm", [{"source_tier": "D", "content": "x"}])
    assert result["passed"] is False
    assert result["reason"] == "no_authoritative_source"


def test_gate_answer_accepts_supported_score():
    chunks = [{"source_tier": "A", "content": "10/10 18/10 = 2 điểm"}]
    assert gate_answer("Thị lực 18/10 được 2 điểm.", chunks)["passed"] is True


def test_gate_answer_blocks_unsupported_score():
    chunks = [{"source_tier": "A", "content": "10/10 19/10 = 1 điểm"}]
    result = gate_answer("Thị lực 18/10 được 5 điểm.", chunks)
    assert result["passed"] is False
    assert "5 điểm" in result["missing"]
