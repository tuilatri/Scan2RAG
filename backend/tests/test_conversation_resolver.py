"""Conversational query resolver (multi-turn step 7, plan 122626_07).

Each pattern is pinned against the real probe sequences
(scripts/multiturn_probes.json): P1 value substitution, P2 document topic
swap, P3 possessive reference, P4 basis carry-over - plus the defer cases
that must behave exactly like the current stateless system.
"""

from app.grounding.conversation import resolve_conversational_query


def _history(*user_queries: str) -> list[dict[str, str]]:
    history: list[dict[str, str]] = []
    for i, q in enumerate(user_queries):
        history.append({"role": "user", "content": q})
        history.append({"role": "assistant", "content": f"answer-{i}"})
    return history


def test_no_history_is_pass_through():
    q = "vậy 1,4 diop thì sao?"
    assert resolve_conversational_query(q, None) == (q, False)
    assert resolve_conversational_query(q, []) == (q, False)


def test_p1_value_substitution_myopia():
    prev = "Công dân cận thị 1,6 diop có được gọi nhập ngũ không?"
    resolved, ok = resolve_conversational_query("vậy 1,4 diop thì sao?", _history(prev))
    assert ok
    assert resolved == "Công dân cận thị 1,4 diop có được gọi nhập ngũ không?"


def test_p1_value_substitution_astigmatism():
    prev = "Loạn thị 0,5 độ được tính mấy điểm theo Thông tư 105?"
    resolved, ok = resolve_conversational_query("còn 1,5 độ?", _history(prev))
    assert ok
    assert resolved == "Loạn thị 1,5 độ được tính mấy điểm theo Thông tư 105?"


def test_p1_grade_substitution_hypertension():
    prev = "Tăng huyết áp độ 3 được tính mấy điểm?"
    resolved, ok = resolve_conversational_query("độ 2 thì?", _history(prev))
    assert ok
    assert resolved == "Tăng huyết áp độ 2 được tính mấy điểm?"


def test_p1_acuity_total_substitution_keeps_right_eye():
    prev = "Thị lực mắt phải 10/10 và tổng thị lực 2 mắt 19/10 được tính mấy điểm?"
    resolved, ok = resolve_conversational_query("còn tổng 18/10?", _history(prev))
    assert ok
    assert resolved == "Thị lực mắt phải 10/10 và tổng thị lực 2 mắt 18/10 được tính mấy điểm?"


def test_p2_document_topic_swap():
    prev = "Bảng phụ lục tiêu chuẩn sức khỏe nằm ở trang nào của Thông tư 105?"
    resolved, ok = resolve_conversational_query("còn của Thông tư 88?", _history(prev))
    assert ok
    assert resolved == "Bảng phụ lục tiêu chuẩn sức khỏe nằm ở trang nào của Thông tư 88?"


def test_p2_document_swap_resolves_even_when_unanswerable():
    """S6-T2: the swap is mechanically correct; whether the resolved question
    has a deterministic answer is the cascade's business, not the resolver's.
    The resolver must not pretend to understand less than it does."""
    prev = "Thông tư 106 có hiệu lực thi hành từ ngày nào?"
    resolved, ok = resolve_conversational_query(
        "văn bản hợp nhất 88 thì sao?", _history(prev)
    )
    assert ok
    assert "hợp nhất 88" in resolved
    assert "Thông tư 106" not in resolved


def test_p3_possessive_reference():
    prev = "U ác tính vùng hàm mặt được tính mấy điểm?"
    resolved, ok = resolve_conversational_query(
        "bệnh đó có được gọi nhập ngũ không?", _history(prev)
    )
    assert ok
    assert resolved == "U ác tính vùng hàm mặt có được gọi nhập ngũ không?"


def test_p4_basis_carryover():
    prev = "Thời gian khám phúc tra sức khỏe hoàn thành trong bao lâu?"
    resolved, ok = resolve_conversational_query("căn cứ khoản nào?", _history(prev))
    assert ok
    assert resolved == "Thời gian khám phúc tra sức khỏe hoàn thành trong bao lâu theo căn cứ khoản nào?"


def test_self_contained_followup_defers():
    """S1-T3 'còn BMI 17,9?' is answerable raw (the decision path); the
    resolver must defer so the proven path stays in charge."""
    prev = "Công dân cận thị 1,4 diop có được gọi nhập ngũ không?"
    q = "còn BMI 17,9?"
    assert resolve_conversational_query(q, _history(prev)) == (q, False)


def test_ambiguous_and_empty_followups_defer():
    prev = "Loạn thị 0,5 độ được tính mấy điểm?"
    for q in ("còn sao?", "tại sao?", "ok", "thế còn gì nữa?", ""):
        assert resolve_conversational_query(q, _history(prev)) == (q, False)


def test_elliptical_first_message_defers():
    q = "vậy 1,4 diop thì sao?"
    history = [{"role": "assistant", "content": "hello"}]
    assert resolve_conversational_query(q, history) == (q, False)


def test_resolver_never_returns_the_same_query_as_resolved():
    """A 'resolution' identical to the input would be a no-op marker."""
    prev = "Cận thị 1,6 diop có được gọi nhập ngũ không?"
    resolved, ok = resolve_conversational_query(
        "vậy 1,6 diop thì sao?", _history(prev)
    )
    assert not ok
    assert resolved == "vậy 1,6 diop thì sao?"


# --- chained resolution (step 15, plan 122626_15) -------------------------
# On 3+ turn chains the previous turn is itself elliptical; the resolver must
# resolve it against the RESOLVED turn before it, not against its raw form.
# Measured gap closed: resolver 62.5% -> ceiling 87.5% on probes S9/S10/S11.


def test_chained_resolution_three_turns_astigmatism():
    """S9: T3 'vậy 2 độ thì sao?' must resolve via T2's RESOLVED standalone
    form ('Loạn thị 1,5 độ...'), not T2's raw elliptical 'còn 1,5 độ?'."""
    t1 = "Loạn thị 0,5 độ được tính mấy điểm theo Thông tư 105?"
    t2 = "còn 1,5 độ?"
    resolved, ok = resolve_conversational_query("vậy 2 độ thì sao?", _history(t1, t2))
    assert ok
    assert resolved == "Loạn thị 2 độ được tính mấy điểm theo Thông tư 105?"


def test_chained_resolution_three_turns_eligibility():
    """S10: T3 'còn 1,4 diop?' chains off T2's resolved form (eligibility shape)."""
    t1 = "Công dân cận thị 1,6 diop có được gọi nhập ngũ không?"
    t2 = "vậy 2 diop thì sao?"
    resolved, ok = resolve_conversational_query("còn 1,4 diop?", _history(t1, t2))
    assert ok
    assert resolved == "Công dân cận thị 1,4 diop có được gọi nhập ngũ không?"


def test_chained_resolution_four_turns_depth():
    """S11: a 4-turn chain resolves each link against the resolved link before
    it, so T4 still recovers the original topic (astigmatism)."""
    t1 = "Loạn thị 0,5 độ được tính mấy điểm theo Thông tư 105?"
    t2 = "còn 1,5 độ?"
    t3 = "vậy 2 độ thì sao?"
    resolved, ok = resolve_conversational_query("còn 0,8 độ?", _history(t1, t2, t3))
    assert ok
    assert resolved == "Loạn thị 0,8 độ được tính mấy điểm theo Thông tư 105?"


def test_two_turn_resolution_is_unchanged_by_chaining():
    """A single previous turn must behave exactly as the old resolver: the
    current query resolves against that turn directly (no chaining needed)."""
    prev = "Loạn thị 0,5 độ được tính mấy điểm theo Thông tư 105?"
    resolved, ok = resolve_conversational_query("còn 1,5 độ?", _history(prev))
    assert ok
    assert resolved == "Loạn thị 1,5 độ được tính mấy điểm theo Thông tư 105?"


def test_chained_resolution_defers_when_no_pattern_matches():
    """Defer-by-default holds through the chain: a non-matching follow-up at
    T3 stays raw even though T2 was resolved."""
    t1 = "Loạn thị 0,5 độ được tính mấy điểm theo Thông tư 105?"
    t2 = "còn 1,5 độ?"
    q = "thế còn gì nữa?"
    assert resolve_conversational_query(q, _history(t1, t2)) == (q, False)
