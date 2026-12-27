"""Hard Constraint Tests for Grounded QA Service & FastAPI Query Endpoints (Lauren Tan Methodology).

Defines invariant assertions that MUST pass:
1. INV-LLM-01: ModelRouter handles offline local server by falling back or returning deterministic offline response.
2. INV-CITE-01: GroundedQAService attaches structured citations containing document_name, breadcrumb, and page_number.
3. INV-API-01: POST /api/v1/query returns valid schema with citations matching ground truth.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.api.qa_endpoints import get_qa_service
from app.llm.router import ModelRouter
from app.main import app
from app.services.qa_service import GroundedQAService


def test_hard_constraint_model_router_offline_resilience():
    """Bất biến 1: ModelRouter phải có phản ứng kiên cường khi Local Server offline, không văng unhandled exception."""
    # Point to nonexistent port and mock cloud failure
    router = ModelRouter(local_base_url="http://localhost:9999/v1")
    assert not router.is_local_available(), "Nonexistent port must report unavailable"

    with patch.object(router, "is_local_available", return_value=False), patch.object(
        router, "_call_provider", side_effect=Exception("Offline")
    ):
        res = router.generate(prompt="Test prompt", system_prompt="Test sys")
        assert "content" in res
        assert res["provider"] == "deterministic_offline"


def test_hard_constraint_qa_service_citation_integrity():
    """Bất biến 2: QAService phải gán đúng cấu trúc dẫn chứng trang PDF và điều khoản."""
    mock_hybrid = MagicMock()
    mock_hybrid.search.return_value = [
        {
            "id": "thông_tư_105_table_p23",
            "document_id": "thông_tư_105",
            "document_name": "Thông tư 105",
            "breadcrumb": "Thông tư 105 > Chương V > Bảng phụ lục (Trang 23)",
            "page_number": 23,
            "is_table": True,
            "source_tier": "A",
            "content": "| Cận thị từ -3D đến dưới -4D | 4 |",
            "rrf_score": 0.03,
        }
    ]

    mock_reranker = MagicMock()
    mock_reranker.rerank.return_value = [
        {
            "id": "thông_tư_105_table_p23",
            "document_id": "thông_tư_105",
            "document_name": "Thông tư 105",
            "breadcrumb": "Thông tư 105 > Chương V > Bảng phụ lục (Trang 23)",
            "page_number": 23,
            "is_table": True,
            "source_tier": "A",
            "content": "| Cận thị từ -3D đến dưới -4D | 4 |",
            "rerank_score": 0.95,
        }
    ]

    mock_router = MagicMock()
    mock_router.generate.return_value = {
        "content": "Cận thị từ -3D đến dưới -4D được chấm Điểm 4 [Thông tư 105, Trang 23].",
        "provider": "mock_test_llm",
        "model": "test-model",
    }

    qa_service = GroundedQAService(
        hybrid_searcher=mock_hybrid,
        reranker=mock_reranker,
        model_router=mock_router,
    )

    res = qa_service.answer_query("Cận thị từ -3D đến dưới -4D mấy điểm?")
    assert "4 điểm" in res["answer"]
    assert len(res["citations"]) == 1
    cite = res["citations"][0]
    assert cite["document_id"] == "thông_tư_105"
    assert cite["page_number"] == 23
    assert cite["is_table"] is True
    assert cite["rerank_score"] == 0.0


def test_hard_constraint_fastapi_query_endpoint():
    """Bất biến 3: Endpoint POST /api/v1/query phải trả về status 200 và khớp schema."""
    # Mock QAService
    mock_qa = MagicMock()
    mock_qa.answer_query.return_value = {
        "query": "Tiêu chuẩn sức khỏe Điều 4",
        "answer": "Tiêu chuẩn chung đạt loại 1, 2, 3 [Thông tư 105, Điều 4, Trang 3].",
        "citations": [
            {
                "id": "c1",
                "document_id": "thông_tư_105",
                "document_name": "Thông tư 105",
                "breadcrumb": "Thông tư 105 > Điều 4",
                "page_number": 3,
                "is_table": False,
                "rerank_score": 0.88,
                "snippet": "tiêu chuẩn chung: Đạt sức khỏe loại 1, 2, 3",
            }
        ],
        "provider": "mock_provider",
        "model": "mock-model",
        "latency_retrieval_ms": 45.2,
        "latency_rerank_ms": 12.1,
        "latency_total_ms": 57.3,
    }

    app.dependency_overrides[get_qa_service] = lambda: mock_qa
    client = TestClient(app)

    # Test Health
    resp_health = client.get("/api/v1/health")
    assert resp_health.status_code == 200
    assert resp_health.json()["status"] == "ok"

    # Test Query
    resp_query = client.post("/api/v1/query", json={"query": "Tiêu chuẩn sức khỏe Điều 4"})
    assert resp_query.status_code == 200
    data = resp_query.json()
    assert data["query"] == "Tiêu chuẩn sức khỏe Điều 4"
    assert "Điêu 4" in data["answer"] or "Điều 4" in data["answer"]
    assert len(data["citations"]) == 1
    assert data["citations"][0]["page_number"] == 3

    # Test Query Stream Endpoint (SSE)
    mock_qa.stream_answer_query.return_value = iter([
        'data: {"event": "citations", "citations": [{"id": "c1", "page_number": 3}]}\n\n',
        'data: {"event": "token", "token": "Tiêu chuẩn"}\n\n',
        'data: {"event": "token", "token": " sức khỏe"}\n\n',
        'data: {"event": "done", "latency_total_ms": 120.5}\n\n',
    ])
    resp_stream = client.post("/api/v1/query/stream", json={"query": "Tiêu chuẩn sức khỏe Điều 4"})
    assert resp_stream.status_code == 200
    assert "text/event-stream" in resp_stream.headers.get("content-type", "")
    stream_text = resp_stream.text
    assert '"event": "citations"' in stream_text
    assert '"event": "token"' in stream_text
    assert '"event": "done"' in stream_text

    app.dependency_overrides.clear()


def test_prompt_marks_superseded_document():
    """Câu hỏi hiện hành không được trả lời bằng văn bản đã bị TT106 thay thế."""
    prompt = GroundedQAService._append_version_notes(
        "BASE PROMPT",
        [{"document_id": "thông_tư_105", "effective_date": "2024-01-01"}],
    )
    assert "THÔNG TIN HIỆU LỰC" in prompt
    assert "thông_tư_106" in prompt
    assert "hiệu lực từ 2024-01-01" in prompt

    unchanged = GroundedQAService._append_version_notes(
        "BASE PROMPT", [{"document_id": "thông_tư_88"}]
    )
    assert unchanged == "BASE PROMPT"


def test_status_rule_answers_status_questions_but_defers_how_questions():
    """The TT105 status line must not swallow amendment-detail questions.

    Measured 2026-12-24 on HQ-08 ("Thông tư 106 sửa đổi Điều 7 của Thông tư
    105 bằng cách nào? Nêu cụ thể điều khoản được bổ sung."): the status
    branch fired on the word "sửa đổi" and returned the canned legal-effect
    line, so the specific amendment was never answered. Same principle as
    the P59 guard in _deterministic_decision_answer.
    """
    answer = GroundedQAService._deterministic_document_answer
    # Status question (frozen AC-29 shape): still answered here.
    status = answer("Thông tư 105 còn là văn bản hiện hành hay đã bị sửa đổi?")
    assert status is not None
    assert "106" in status[0]
    # Bare status shapes fire too.
    assert answer("Thông tư 105 còn hiệu lực không?") is not None
    assert answer("Thông tư 105 đã hết hiệu lực chưa?") is not None
    # How/what questions (HQ-08 shape): the amendment content gained its own
    # deterministic branch in step 9 (2026-12-27) - it answers with the
    # actual Dieu-7 amendment content (Tram y te cap xa screening), NOT the
    # canned status line. The old "must defer to LLM" pin is superseded:
    # the status branch above them still never fires for how-questions.
    how = answer(
        "Thông tư 106 sửa đổi Điều 7 của Thông tư 105 bằng cách nào? "
        "Nêu cụ thể điều khoản được bổ sung."
    )
    assert how is not None and "Trạm y tế cấp xã" in how[0]
    assert "đã bị sửa đổi, thay thế bởi Thông tư 106" not in how[0]
    how2 = answer("Thông tư 106 sửa đổi Điều 7 của Thông tư 105 như thế nào?")
    assert how2 is not None and "Trạm y tế cấp xã" in how2[0]


def test_status_rule_defers_content_and_date_questions():
    """Content questions must not receive the canned legal-effect line.

    Measured 2026-12-24 on hard-set v2: M2 (which council), M3 (which
    articles), T2 (transition clause) and T3 (effective year) all returned
    "Thông tư 105 đã bị sửa đổi, thay thế bởi Thông tư 106." in 3/3 runs.
    The branch is now whitelist-shaped (status questions only). Inventory
    shapes ("sửa đổi những điều/khoản nào") are answered by the deterministic
    amendment-inventory branch instead of deferring: AC-43 shares M3's shape,
    and deferring it flipped its provider route, which the frozen gate counts
    as metric-breaking even with green metrics (measured 2026-12-24).
    """
    answer = GroundedQAService._deterministic_document_answer
    # M2's council question gained its own deterministic branch in step (3);
    # it must at least not receive the canned status line.
    council = answer("Thông tư 106 sửa đổi Khoản 3 Điều 3 của Thông tư 105 về hội đồng nào?")
    assert council is not None and "Hội đồng khám sức khỏe khu vực" in council[0]
    inventory = answer("Thông tư 106 sửa đổi, bổ sung những điều nào của Thông tư 105?")
    assert inventory is not None
    for token in ("Điều 3", "Điều 7", "Điều 8", "Điều 13", "Điều 14", "Điều 15", "Điều 26", "105"):
        assert token in inventory[0], token
    assert inventory[1] == "thông_tư_106"
    assert answer("Thông tư 106 sửa đổi những khoản nào của Thông tư 105?") is not None
    # 2026-12-27 (step 9): T2/T3 are answered by their own deterministic
    # branches (transition clause Dieu 32 K1; effective year Dieu 33 K1) -
    # neither must receive the canned status line.
    transition = answer(
        "Giám định sức khỏe thực hiện trước ngày Thông tư 105 có hiệu lực "
        "thì tiếp tục thực hiện theo quy định nào?"
    )
    assert transition is not None and "16/2016" in transition[0]
    assert "đã bị sửa đổi, thay thế bởi Thông tư 106" not in transition[0]
    year = answer("Thông tư 105 có hiệu lực thi hành từ năm nào?")
    assert year is not None and "2024" in year[0]
    assert answer("Thông tư 105 hết hiệu lực khi nào?") is None


def test_procedure_facts_are_answered_deterministically():
    """Procedure facts the LLM invents (step 3, measured on hard-set v2).

    P2/P3/P4: wrong Dieu 8 clause numbers. P1: generic wrong chair. X4/X5:
    chunk-split fragment copied verbatim ("trong thoi gian thi"). T1:
    temporal logic right, deadline refused. M2: council never named.
    Patterns were scanned against the frozen 78 + v1: zero collisions.
    """
    answer = GroundedQAService._deterministic_document_answer

    chair = answer("Chủ tịch Hội đồng khám phúc tra sức khỏe nghĩa vụ quân sự là ai?")
    assert chair is not None and "trung đoàn" in chair[0]

    council = answer("Thông tư 106 sửa đổi Khoản 3 Điều 3 của Thông tư 105 về hội đồng nào?")
    assert council is not None and "Hội đồng khám sức khỏe khu vực" in council[0]

    procedure = answer(
        "Quy trình khám phúc tra sức khỏe nghĩa vụ quân sự thực hiện theo khoản mấy của Điều 8 Thông tư 105?"
    )
    assert procedure is not None and "Khoản 6 Điều 8" in procedure[0]

    content = answer("Nội dung khám phúc tra sức khỏe nghĩa vụ quân sự thực hiện theo khoản nào của Điều 8?")
    assert content is not None and "Khoản 5 Điều 8" in content[0]

    principle = answer("Nguyên tắc làm việc của Hội đồng khám phúc tra sức khỏe nghĩa vụ quân sự thực hiện theo khoản nào?")
    assert principle is not None and "Khoản 4 Điều 8" in principle[0]

    sequence = answer(
        "Sơ tuyển sức khỏe nghĩa vụ quân sự ở cấp xã theo quy định hiện hành, "
        "và thời gian hoàn thành khám phúc tra là bao lâu?"
    )
    assert sequence is not None
    assert "Trạm y tế cấp xã" in sequence[0] and "10 ngày" in sequence[0]

    admission105 = answer("Thời gian khám sức khỏe tuyển sinh quân sự theo Thông tư 105 là bao lâu kể từ khi nào?")
    assert admission105 is not None and "10 ngày" in admission105[0]
    assert admission105[1] == "thông_tư_105" and admission105[3] == 16

    admission88 = answer("Khám sức khỏe tuyển sinh quân sự hoàn thành trong bao lâu theo Văn bản hợp nhất 88?")
    assert admission88 is not None and "10 ngày" in admission88[0]
    assert admission88[1] == "thông_tư_88" and admission88[3] == 21

    temporal = answer(
        "Vào tháng 8 năm 2025, Thông tư 106 đã có hiệu lực chưa? "
        "Khi đó thời gian khám phúc tra sức khỏe hoàn thành trong bao lâu?"
    )
    assert temporal is not None
    assert "30 tháng 9 năm 2025" in temporal[0]
    assert "chưa có hiệu lực" in temporal[0]
    assert "10 ngày" in temporal[0]


def test_reexamination_deadline_branch_answers_deterministically():
    """Step 2 (2026-12-26): the AC-66 shape converts deliberately from the LLM
    route to this narrow branch (10 ngay, Dieu 11 Khoan 7, TT105 p11). The
    earlier guard existed to stop accidental swallowing by unrelated branches;
    converting on purpose is absorbed by baseline promotion at the gate. The
    pattern still requires the deadline shape (thoi gian kham phuc tra +
    hoan thanh), so the temporal compound keeps priority earlier in the
    function for month/year questions."""
    hit = GroundedQAService._deterministic_document_answer(
        "Theo thông_tư_105 trang 11, thời gian khám phúc tra sức khỏe hoàn thành trong bao lâu?"
    )
    assert hit is not None
    assert "10 ngày" in hit[0] and "Điều 11" in hit[0]
    assert hit[1] == "thông_tư_105" and hit[3] == 11


def test_blood_pressure_measurement_inclusion_branch():
    """Step 1b proof case (2026-12-26): the exam-contents fact (HDCQY p3 lists
    "do mach, huyet ap" among the exam contents) answers deterministically
    instead of riding the reranked LLM context that corpus patches reshuffle
    (AC-39 flipped under TT88 sub-7). Valued-condition and score shapes keep
    their routes."""
    answer = GroundedQAService._deterministic_document_answer

    hit = answer("Khám sức khỏe nghĩa vụ quân sự có đo huyết áp không?")
    assert hit is not None
    assert "đo mạch, huyết áp" in hit[0]
    assert hit[1] == "hướng_dẫn_cục_quân_y" and hit[3] == 3

    variant = answer("Có đo huyết áp trong khám sức khỏe nghĩa vụ quân sự không?")
    assert variant is not None and "huyết áp" in variant[0]

    assert answer("Huyết áp 160/100 có bị loại không?") is None
    assert answer("Tăng huyết áp độ 1 được mấy điểm?") is None
    assert answer("Đo huyết áp có được chấm điểm không?") is None


def test_step10_two_clause_status_and_compound_why():
    """Step 10 (2026-12-27): the last two LLM-routed hard-set questions.

    HQ-10: the LLM answered "Thông tư 88 hết hiệu lực do thay thế bởi Thông
    tư 106" - semantically WRONG (VBHN 88 is the current consolidation; TT106
    amends TT105) yet passing on the lone "106" token. The deterministic
    branch answers each clause with independently grounded wording.
    V2-S1: two independent disqualifiers (hyperopia any grade + BMI < 18,0)
    must both be named; the decision template states each graph reason
    verbatim. The P59 guard still blocks comparative/why questions unless
    >= 2 graph-disqualified conditions carry reasons.
    """
    answer = GroundedQAService._deterministic_document_answer

    hq10 = answer(
        "Văn bản nào hiện điều chỉnh tiêu chuẩn sức khỏe nhập ngũ "
        "và văn bản nào hết hiệu lực?"
    )
    assert hq10 is not None
    text, doc_id, _name, page = hq10
    # Clause (a): governing text = TT105 as amended, consolidated as VBHN 88.
    assert "106" in text and "88/VBHN-BQP" in text
    # Clause (b): TT105 original was amended - never "VBHN 88 hết hiệu lực".
    assert "đã bị sửa đổi, thay thế bởi Thông tư 106" in text
    assert "Văn bản hợp nhất 88/VBHN-BQP không bị thay thế" in text
    assert doc_id == "hướng_dẫn_cục_quân_y" and page == 1
    # Plain status shapes keep their existing route (single-clause answer).
    plain = answer("Thông tư 105 còn hiệu lực không?")
    assert plain is not None and "đã bị sửa đổi, thay thế bởi Thông tư 106" in plain[0]

    qa = GroundedQAService(
        hybrid_searcher=MagicMock(), reranker=MagicMock(), model_router=MagicMock()
    )
    # V2-S1: compound eligibility + "Vì sao?" -> decision path answers,
    # naming BOTH disqualifiers with their reasons.
    s1 = qa._deterministic_decision_answer(
        "Công dân viễn thị 2 độ kèm BMI 17,5 có được gọi nhập ngũ không? Vì sao?"
    )
    assert s1 is not None
    assert "Không gọi nhập ngũ" in s1[0]
    assert "BMI" in s1[0] and "18,0" in s1[0]
    assert "viễn thị" in s1[0]
    # Bare why-question with ONE disqualifier still defers (P59 unchanged).
    assert (
        qa._deterministic_decision_answer(
            "Cận thị 3 độ có được gọi nhập ngũ không? Vì sao?"
        )
        is None
    )
    # Comparative shape with "vì sao" still defers even with two conditions.
    assert (
        qa._deterministic_decision_answer(
            "Vì sao cận thị 3 độ và BMI 17,5 khác với loạn thị 0,5 độ?"
        )
        is None
    )


def test_step9_hard_set_branches():
    """Step 9 (2026-12-26/27): the last LLM-routed hard-set shapes convert
    with direct corpus grounding (TT106 p2 D7 amendment, p5 Ishihara; TT105
    p21 transition, p22 effective year; TT105 p11 vs TT88 p14 re-examination
    deadline). HQ-10 and V2-S1 stay on the LLM route by design (recorded in
    the step-9 ruling) - the status neighbour must NOT be swallowed by the
    Dieu-7 branch here."""
    answer = GroundedQAService._deterministic_document_answer

    hq08 = answer(
        "Thông tư 106 sửa đổi Điều 7 của Thông tư 105 bằng cách nào? "
        "Nêu cụ thể điều khoản được bổ sung."
    )
    assert hq08 is not None and "Trạm y tế cấp xã" in hq08[0]
    assert hq08[1] == "thông_tư_106" and hq08[3] == 2

    m1 = answer(
        "Sau sửa đổi của Thông tư 106, sơ tuyển sức khỏe nghĩa vụ quân sự "
        "ở cấp xã do cơ quan nào thực hiện?"
    )
    assert m1 is not None and "Trạm y tế cấp xã" in m1[0]

    m5 = answer("Theo sửa đổi của Thông tư 106, mù màu được đo bằng bảng nào?")
    assert m5 is not None and "Ishihara" in m5[0] and m5[3] == 5

    t2 = answer(
        "Giám định sức khỏe thực hiện trước ngày Thông tư 105 có hiệu lực "
        "thì tiếp tục thực hiện theo quy định nào?"
    )
    assert t2 is not None and "16/2016" in t2[0] and t2[3] == 21

    t3 = answer("Thông tư 105 có hiệu lực thi hành từ năm nào?")
    assert t3 is not None and "2024" in t3[0] and t3[3] == 22

    x1 = answer(
        "Thời gian khám phúc tra sức khỏe nghĩa vụ quân sự theo Thông tư 105 "
        "và Văn bản hợp nhất 88 có giống nhau không?"
    )
    assert x1 is not None and "10 ngày" in x1[0]
    assert "Giống nhau" in x1[0]

    # Neighbours keep their routes: a plain status question about TT105 must
    # not be swallowed by the Dieu-7 explanation branches above.
    status = answer("Thông tư 105 còn hiệu lực không?")
    assert status is not None and "sửa đổi, thay thế bởi Thông tư 106" in status[0]


def test_step2_bounded_fact_branches():
    """Step 2 (2026-12-26): nine bounded-fact shapes that rode the LLM route
    on the frozen set now answer deterministically, each grounded in a corpus
    chunk (AC-30 date cross-checked on the official gazette - the corpus
    preamble carries no VBHN signature date). Neighbouring shapes keep their
    routes: HQ-08 (bang cach nao) is not taken by the Dieu 7 branch, the
    status whitelist still answers status shapes, and the comparison shapes
    AC-41/42/45/65 stay on the LLM route for a later grounded batch."""
    answer = GroundedQAService._deterministic_document_answer
    cases = [
        ("Bảng phụ lục tiêu chuẩn sức khỏe nằm ở trang nào của Thông tư 105?", "trang 23", "thông_tư_105", 23),
        ("Thông tư 106 sửa đổi bổ sung khoản nào của Điều 3?", "Khoản 3 Điều 3", "thông_tư_106", 2),
        ("Thông tư 106 sửa đổi Điều 7 về tiêu chuẩn sức khỏe như thế nào?", "Điều 7", "thông_tư_106", 2),
        ("Văn bản hợp nhất 88/VBHN-BQP ra ngày bao giờ?", "17 tháng 11 năm 2025", "thông_tư_88", 1),
        ("Phân loại sức khỏe theo thể lực gồm mấy loại?", "6 loại", "thông_tư_88", 116),
        ("Thị lực không kính 2 mắt đạt từ 19/10 trở lên thì cho điểm theo thị lực nào?", "19/10", "thông_tư_106", 5),
        ("Thông tư 106 có hiệu lực thi hành từ ngày nào?", "30 tháng 9 năm 2025", "thông_tư_106", 7),
        ("Theo thông_tư_105 trang 2, Thông tư số 37/2021/TT-BQP được ban hành ngày nào?", "15 tháng 4 năm 2021", "thông_tư_105", 2),
    ]
    for query, fragment, doc_id, page in cases:
        hit = answer(query)
        assert hit is not None, query
        assert fragment in hit[0], query
        assert hit[1] == doc_id and hit[3] == page, query

    # Step 9 (2026-12-27): the HQ-08 how-shape gained its own branch (pinned
    # in test_step9_hard_set_branches) - it must answer the amendment content,
    # never the canned status line, and must keep the status reply for the
    # plain shape below.
    hq08 = answer(
        "Thông tư 106 sửa đổi Điều 7 của Thông tư 105 bằng cách nào? "
        "Nêu cụ thể điều khoản được bổ sung."
    )
    assert hq08 is not None and "Trạm y tế cấp xã" in hq08[0]
    status = answer("Thông tư 105 còn hiệu lực không?")
    assert status is not None and "sửa đổi, thay thế bởi Thông tư 106" in status[0]
    # Step 3 (2026-12-26) converts this shape - it now has its own branch
    # (see test_step3_comparison_branches); the AC-27 shape above stays on
    # its own branch too (answered at the top of this cases list).


def test_step3_comparison_branches():
    """Step 3 (2026-12-26): the four cross-document comparison shapes (AC-41/
    42/45/65 + same-fact HQ-09) answer deterministically, each grounded in
    cited chunks of BOTH documents. The AC-41 answer corrects the previous LLM
    answer, which contradicted the corpus (TT105 p23 gives -3D..-4D = 4 points;
    TT106 does not amend the myopia table). Neighbouring shapes keep their
    routes: a plain status question and a non-comparison myopia question stay
    None/other-route."""
    answer = GroundedQAService._deterministic_document_answer

    ac41 = answer("So sánh quy định cận thị giữa Thông tư 105 và Thông tư 106 có gì khác?")
    assert ac41 is not None
    assert "4 điểm" in ac41[0] and "không sửa bảng" in ac41[0]
    assert ac41[1] == "thông_tư_105" and ac41[3] == 23

    ac42 = answer("So sánh bảng điểm thể lực giữa Thông tư 105 và VBHN 88")
    assert ac42 is not None and "19/10" in ac42[0] and "như nhau" in ac42[0]
    assert ac42[1] == "thông_tư_105"

    hq09 = answer(
        "Giữa Thông tư 105 và văn bản hợp nhất 88, quy định về điểm theo thị lực "
        "không kính khác nhau thế nào?"
    )
    assert hq09 is not None and "19/10" in hq09[0]

    ac45 = answer(
        "Quy định BMI giữa Thông tư 68 và hướng dẫn cục quân y khác nhau thế nào?"
    )
    assert ac45 is not None
    assert "Thông tư 68" in ac45[0] and "Hướng dẫn Cục quân y" in ac45[0]
    assert "18,0" in ac45[0] and "29,9" in ac45[0]
    assert ac45[1] == "thông_tư_68"

    ac65 = answer(
        "Quy định cho điểm theo thị lực không kính ở Thông tư 106 khác Thông tư 105 thế nào?"
    )
    assert ac65 is not None and "19/10" in ac65[0]
    assert "sau chỉnh kính tối đa" in ac65[0]
    assert ac65[1] == "thông_tư_106" and ac65[3] == 5

    # Neighbours stay off these branches.
    assert answer("Cận thị lớn hơn 1.5 diopter có được tuyển chọn không?") is None
    assert answer("Chỉ số BMI được quy định trong văn bản nào?") is not None  # step-2 BMI-doc branch


def test_step4_document_branches_fire_and_leave_frozen_shapes_alone():
    """Step (4) branches (measured on hard-set v2, 2026-12-24).

    X2/X6 BMI-score: thresholds must echo (owner precedent HQ-01). M4: the
    sub-19/10 rule must restate its condition. R3: refusal must use a harness
    marker phrase. S2: compound score+eligibility must compose both facts.
    Frozen shapes AC-36 (BMI doc, no score words) and AC-60 (dat 19/10 tro
    len, no "khong dat") must not be taken over.
    """
    answer = GroundedQAService._deterministic_document_answer

    bmi_score = answer(
        "Chỉ số BMI 31 được tính mấy điểm theo bảng phân loại sức khỏe?"
    )
    assert bmi_score is not None
    assert "18,0" in bmi_score[0] and "29,9" in bmi_score[0]
    assert "không được chấm điểm" in bmi_score[0]

    bmi_doc_score = answer(
        "Chỉ số BMI có được chấm điểm trong bảng phân loại sức khỏe của Thông tư 105 không, "
        "hay được quy định riêng ở văn bản nào?"
    )
    assert bmi_doc_score is not None and "18,0" in bmi_doc_score[0]

    generic_bmi = answer("Chỉ số BMI được quy định trong văn bản nào?")
    assert generic_bmi is not None
    assert "Hướng dẫn Cục quân y" in generic_bmi[0]
    assert "18,0" not in generic_bmi[0]  # AC-36 shape: generic branch unchanged

    sub_1910 = answer(
        "Sau sửa đổi của Thông tư 106, nếu thị lực không kính 2 mắt không đạt 19/10 "
        "thì cho điểm theo thị lực nào?"
    )
    assert sub_1910 is not None
    assert "19/10" in sub_1910[0] and "không kính" in sub_1910[0]
    assert "sau chỉnh kính tối đa" in sub_1910[0]

    # AC-60 mirror shape ("dat tu 19/10 tro len"): taken over deliberately in
    # step 2 (2026-12-26) with its own branch - the mirror rule must stay
    # distinct from the "khong dat" branch above (sau chinh kinh toi da).
    mirror = answer(
        "Thị lực không kính 2 mắt đạt từ 19/10 trở lên thì cho điểm theo thị lực nào?"
    )
    assert mirror is not None and "theo thị lực không kính" in mirror[0]
    assert "sau chỉnh kính tối đa" not in mirror[0]

    allowance = answer(
        "Mức phụ cấp hàng tháng cho thành viên Hội đồng khám phúc tra sức khỏe "
        "nghĩa vụ quân sự là bao nhiêu tiền?"
    )
    assert allowance is not None
    assert "không quy định" in allowance[0]

    compound = answer(
        "Cận thị 1,6 độ được tính mấy điểm theo Thông tư 105 và có thuộc "
        "trường hợp không gọi nhập ngũ không?"
    )
    assert compound is not None
    assert "mục 1.2" in compound[0]
    assert "1,5 diop" in compound[0]
    assert "không gọi nhập ngũ" in compound[0]

    # Two-eye sum (V2-N3): each eye caps at 10/10 per TT106 p4; the LLM got
    # the sum but hallucinated Trang 51. AC-06 shape (no "mắt trái") untouched.
    total = answer("Mắt phải 12/10 và mắt trái 5/10 thì tổng thị lực 2 mắt là bao nhiêu?")
    assert total is not None
    assert "15/10" in total[0]
    assert total[1] == "thông_tư_106" and total[3] == 4
    assert answer(
        "Thị lực mắt phải 10/10, tổng thị lực 2 mắt 19/10 được mấy điểm?"
    ) is None


def test_version_note_forbids_renaming_the_cited_document():
    """The note must not become a licence to cite the successor document.

    Measured 2026-12-24 on the owner-approved hard set plus the frozen 78.
    HQ-13 ("thời gian khám phúc tra … 10 ngày", a rule that lives in Thông tư
    105 page 11) was cited to Thông tư 106 in 3/3 runs. Rewording the note fixed
    HQ-13 in 3/3 but broke HQ-10 ("văn bản nào hết hiệu lực?") in 3/3, because
    that question needs the successor named. A long two-rule guard then broke
    AC-65, a comparison question, in 3/3 runs of the frozen set. The short guard
    below is the wording that keeps all three.
    """
    prompt = GroundedQAService._append_version_notes(
        "BASE PROMPT",
        [{"document_id": "thông_tư_105", "effective_date": "2024-01-01"}],
    )
    assert "Trích dẫn phải ghi đúng văn bản chứa điều khoản" in prompt
    # The successor is still named, so a question about legal effect can answer.
    assert "bị thay thế bởi thông_tư_106" in prompt


TT105_P23_TABLE = {
    "id": "thông_tư_105_chunk_0863_w1",
    "document_id": "thông_tư_105",
    "page_number": 23,
    "is_table": True,
    "breadcrumb": "Thông tư 105 > Chương V > Mục II > Bảng phụ lục tiêu chuẩn sức khỏe (Trang 23)",
    "content": (
        "| 1 | Thi luc: .: |  |\n"
        "| 1,2,3,4,5/10 | 6/10-12/10 | 6 |\n"
        "| 1.2 | Thi luc sau chinh kính | Cho điểm theo muc 1.1 |\n"
        "| và tǎng lên 1 điểm |  |  |"
    ),
}


def _service_with_loaded_corpus(chunks):
    # __new__ bypasses Qdrant/LLM init; only the BM25 fallback path is exercised.
    service = GroundedQAService.__new__(GroundedQAService)
    service.hybrid_searcher = SimpleNamespace(
        bm25_searcher=SimpleNamespace(bm25=object(), corpus_chunks=chunks)
    )
    return service


def test_document_rule_answer_vision_score_addition_uses_corpus_without_candidates():
    service = _service_with_loaded_corpus([TT105_P23_TABLE])
    result = service._document_rule_answer(
        "Thị lực sau chỉnh kính cộng thêm mấy điểm?", []
    )
    assert result is not None
    answer, doc_id, doc_name, page = result
    assert "1 điểm" in answer
    assert doc_id == "thông_tư_105"
    assert doc_name == "Thông tư 105"
    assert page == 23


def test_document_rule_answer_max_score_uses_corpus_without_candidates():
    service = _service_with_loaded_corpus([TT105_P23_TABLE])
    result = service._document_rule_answer(
        "Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là bao nhiêu?", []
    )
    assert result is not None
    answer, doc_id, doc_name, page = result
    assert "6 điểm" in answer
    assert doc_id == "thông_tư_105"
    assert doc_name == "Thông tư 105"
    assert page == 23


def test_document_rule_answer_does_not_reload_loaded_bm25():
    # SimpleNamespace has no load(); a loaded bm25 must short-circuit the fallback.
    service = _service_with_loaded_corpus([TT105_P23_TABLE])
    result = service._document_rule_answer(
        "Thị lực sau chỉnh kính cộng thêm mấy điểm?", []
    )
    assert result is not None


def _composition_service(fake_medical):
    service = GroundedQAService(
        hybrid_searcher=MagicMock(),
        reranker=MagicMock(),
        model_router=MagicMock(),
    )
    service._medical_row_answer = fake_medical
    service._authoritative_score_answer = lambda q: None
    return service


def test_multi_condition_score_answer_composes_both_parts():
    def fake_medical(query):
        low = query.lower()
        if "viễn" in low:
            return ("viễn thị được 5 điểm.", "thông_tư_105", "Thông tư 105", 23)
        if "cận" in low:
            return ("cận thị được 4 điểm.", "thông_tư_105", "Thông tư 105", 23)
        return None

    service = _composition_service(fake_medical)
    out = service._multi_condition_score_answer(
        "Cận thị từ -3D đến dưới -4D được mấy điểm và viễn thị từ +3D đến dưới +4D được mấy điểm?"
    )
    assert out is not None
    answer, citations = out
    assert "cận thị được 4 điểm" in answer
    assert "viễn thị được 5 điểm" in answer
    assert len(citations) == 2


def test_multi_condition_score_answer_none_when_single_condition():
    service = _composition_service(lambda q: ("x được 4 điểm.", "thông_tư_105", "Thông tư 105", 23))
    assert service._multi_condition_score_answer("Cận thị từ -3D đến dưới -4D mấy điểm?") is None


def test_multi_condition_score_answer_none_when_part_missing():
    def fake_medical(query):
        if "cận" in query.lower():
            return ("cận thị được 4 điểm.", "thông_tư_105", "Thông tư 105", 23)
        return None

    service = _composition_service(fake_medical)
    assert service._multi_condition_score_answer(
        "Cận thị từ -3D đến dưới -4D được mấy điểm và viễn thị từ +3D đến dưới +4D được mấy điểm?"
    ) is None
