"""LangGraph spine for the default chat path (parity port of the cascade).

Each node delegates to the existing ``GroundedQAService`` helpers and
assembles the exact result dicts the cascade returns, so enabling the
graph (``CHAT_GRAPH=1``) must not change answers — only orchestration.
Any failure or empty result falls back to the untouched cascade.
"""

from __future__ import annotations

import time
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.grounding.answer_evidence_selector import (
    apply_document_page_guard,
    apply_page_anchor_guard,
    select_cited_evidence,
)
from app.grounding.authoritative_answer_selector import (
    document_ids_from_query,
    restrict_to_documents,
)
from app.grounding.authority_gate import (
    FIDELITY_CAVEAT_MESSAGE,
    FIDELITY_REFUSAL_MESSAGE,
    gate_answer,
    gate_context,
    strip_embedded_scope_refusal,
)
from app.grounding.claim_verifier import verify_evidence_claims
from app.grounding.text_format import to_plain_text
from app.guards.scope_guard import scope_refusal_message
from app.llm.prompt_templates import STRICT_LEGAL_SYSTEM_PROMPT, GroundedPromptBuilder
from app.services.qa_service import needs_grounded_retry, normalize_medical_query


class ChatState(TypedDict, total=False):
    query: str
    top_k_retrieval: int
    top_k_rerank: int
    filter_superseded: bool
    t_start: float
    result: dict[str, Any] | None
    candidates: list[dict[str, Any]]
    top_chunks: list[dict[str, Any]]
    latency_retrieval_ms: float
    latency_rerank_ms: float
    complexity: str
    llm_result: dict[str, Any]


def _total_ms(state: ChatState) -> float:
    return round((time.time() - state["t_start"]) * 1000, 1)


def build_chat_graph(service: Any):
    """Compile the chat StateGraph around an existing GroundedQAService."""

    def scope_node(state: ChatState) -> dict[str, Any]:
        refusal = scope_refusal_message(state["query"])
        if refusal is None:
            return {}
        return {"result": {
            "query": state["query"],
            "answer": refusal,
            "citations": [],
            "provider": "scope_guard",
            "model": "rule-based",
            "complexity": "simple",
            "latency_retrieval_ms": 0.0,
            "latency_rerank_ms": 0.0,
            "latency_total_ms": _total_ms(state),
        }}

    def deterministic_early(state: ChatState) -> dict[str, Any]:
        query = state["query"]
        decision = service._deterministic_decision_answer(query)
        if decision is not None:
            answer, doc_id, doc_name, page = decision
            return {"result": {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "snippet": service._citation_snippet(answer),
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Quyết định",
                    "source_tier": "A",
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": _total_ms(state),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }}
        medical = service._medical_row_answer(query) or service._authoritative_score_answer(query)
        if medical is not None:
            answer, doc_id, doc_name, page = medical
            return {"result": {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "snippet": service._citation_snippet(answer),
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                    "is_table": True,
                    "source_tier": "A",
                    "rerank_score": 0.0,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": _total_ms(state),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }}
        multi_score = service._multi_condition_score_answer(query)
        if multi_score is not None:
            answer, citations = multi_score
            return {"result": {
                "query": query,
                "answer": answer,
                "citations": citations,
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": _total_ms(state),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }}
        visual = service._visual_acuity_answer(query)
        if visual is not None:
            answer, fact = visual
            return {"result": {
                "query": query,
                "answer": answer,
                "citations": [{
                    "id": str(fact.get("id")),
                    "document_id": fact.get("document_id", "thông_tư_105"),
                    "document_name": "Thông tư 105",
                    "page_number": int(fact.get("page") or 23),
                    "breadcrumb": f"Thông tư 105 > Bảng phụ lục (trang {fact.get('page')})",
                    "is_table": True,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": _total_ms(state),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
            }}
        document_rule = service._document_rule_answer(query, [])
        if document_rule is not None:
            answer, doc_id, doc_name, page = document_rule
            return {"result": {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "snippet": service._citation_snippet(answer),
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Văn bản",
                    "is_table": False,
                    "source_tier": "A",
                    "rerank_score": 0.0,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": _total_ms(state),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }}
        deterministic_doc = service._deterministic_document_answer(query)
        if deterministic_doc is not None:
            answer, doc_id, doc_name, page = deterministic_doc
            return {"result": {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "snippet": service._citation_snippet(answer),
                    "source_tier": "A",
                    "verification_status": "verified_canonical_rule",
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Mục I",
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": _total_ms(state),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
            }}
        return {}

    def retrieve(state: ChatState) -> dict[str, Any]:
        t_ret = time.time()
        candidates = service._prepare_candidates(
            state["query"], state["top_k_retrieval"], state["filter_superseded"]
        )
        candidates = apply_document_page_guard(state["query"], candidates)
        candidates = apply_page_anchor_guard(state["query"], candidates)
        candidates = restrict_to_documents(candidates, document_ids_from_query(state["query"]))
        return {
            "candidates": candidates,
            "latency_retrieval_ms": (time.time() - t_ret) * 1000,
        }

    def _late_result(state: ChatState, answer: str, citation: dict[str, Any]) -> dict[str, Any]:
        return {"result": {
            "query": state["query"],
            "answer": answer,
            "citations": [citation],
            "provider": "deterministic_offline",
            "model": "rule-based",
            "complexity": "simple",
            "latency_retrieval_ms": round(state["latency_retrieval_ms"], 1),
            "latency_rerank_ms": 0.0,
            "latency_total_ms": _total_ms(state),
            "claim_verification": {"passed": True, "checked": 0, "missing": []},
            "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
        }}

    def deterministic_late(state: ChatState) -> dict[str, Any]:
        query = state["query"]
        candidates = state["candidates"]
        table_rule = service._table_rule_answer(query, candidates)
        if table_rule is not None:
            answer, doc_id, doc_name, page = table_rule
            return _late_result(state, answer, {
                "document_id": doc_id,
                "document_name": doc_name,
                    "snippet": service._citation_snippet(answer),
                "page_number": page,
                "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                "is_table": True,
                "source_tier": "B",
                "rerank_score": 0.0,
            })
        document_rule = service._document_rule_answer(query, candidates)
        if document_rule is not None:
            answer, doc_id, doc_name, page = document_rule
            return _late_result(state, answer, {
                "document_id": doc_id,
                "document_name": doc_name,
                    "snippet": service._citation_snippet(answer),
                "page_number": page,
                "breadcrumb": f"{doc_name} > Văn bản",
                "is_table": False,
                "source_tier": "A",
                "rerank_score": 0.0,
            })
        legal_fact = service._legal_fact_answer(query, candidates)
        if legal_fact is not None:
            answer, doc_id, doc_name, page = legal_fact
            return _late_result(state, answer, {
                "document_id": doc_id,
                "document_name": doc_name,
                    "snippet": service._citation_snippet(answer),
                "page_number": page,
                "breadcrumb": f"{doc_name} > Văn bản",
                "is_table": False,
                "source_tier": "A",
                "rerank_score": 0.0,
            })
        candidate = service._candidate_score_answer(query, candidates)
        if candidate is not None:
            answer, doc_id, doc_name, page = candidate
            return _late_result(state, answer, {
                "document_id": doc_id,
                "document_name": doc_name,
                    "snippet": service._citation_snippet(answer),
                "page_number": page,
                "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                "is_table": True,
                "source_tier": "B",
                "rerank_score": 0.0,
            })
        section = service._section_answer(query, candidates)
        if section is not None:
            answer, doc_id, doc_name, page, source_tier = section
            return _late_result(state, answer, {
                "document_id": doc_id,
                "document_name": doc_name,
                    "snippet": service._citation_snippet(answer),
                "page_number": page,
                "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                "is_table": True,
                "source_tier": source_tier,
                "rerank_score": 0.0,
            })
        return {}

    def rerank_gate(state: ChatState) -> dict[str, Any]:
        query = state["query"]
        t_rerank = time.time()
        top_chunks = service.reranker.rerank(
            query=query, candidates=state["candidates"], top_k=state["top_k_rerank"]
        )
        latency_rerank_ms = (time.time() - t_rerank) * 1000
        top_chunks = service._merge_graph_chunks(top_chunks, service._graph_candidates(query))
        normalized_query = normalize_medical_query(query)
        top_chunks = service._augment_with_normalized_query(
            query, normalized_query, top_chunks, state["top_k_retrieval"], state["top_k_rerank"]
        )
        top_chunks = service._sanitize_chunks(top_chunks, query)
        context_gate = gate_context(query, top_chunks)
        result = None
        if context_gate["passed"] is False:
            result = {
                "query": query,
                "answer": FIDELITY_REFUSAL_MESSAGE,
                "citations": [],
                "provider": "fidelity_gate",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": round(state["latency_retrieval_ms"], 1),
                "latency_rerank_ms": round(latency_rerank_ms, 1),
                "latency_total_ms": _total_ms(state),
                "claim_verification": {"passed": False, "checked": 0, "missing": []},
                "fidelity_gate": context_gate,
            }
        return {
            "top_chunks": top_chunks,
            "latency_rerank_ms": latency_rerank_ms,
            "result": result,
        }

    def generate(state: ChatState) -> dict[str, Any]:
        query = state["query"]
        top_chunks = state["top_chunks"]
        complexity = service.model_router.classify_complexity(query, top_chunks)
        user_prompt = service._with_chain_summary(
            service._append_version_notes(
                GroundedPromptBuilder.build_qa_prompt(query, top_chunks), top_chunks
            ),
            query,
        )
        compact_prompt = service._compact_prompt(query, top_chunks)
        llm_result = service.model_router.generate(
            prompt=user_prompt,
            system_prompt=STRICT_LEGAL_SYSTEM_PROMPT,
            complexity=complexity,
            temperature=0.0,
            compact_prompt=compact_prompt,
        )
        timeout_result = service._timeout_rule_result(
            query,
            top_chunks,
            llm_result,
            latency_retrieval_ms=round(state.get("latency_retrieval_ms", 0.0), 1),
            latency_rerank_ms=round(state.get("latency_rerank_ms", 0.0), 1),
            latency_total_ms=_total_ms(state),
            complexity=complexity,
        )
        if timeout_result is not None:
            return {"result": timeout_result}
        if needs_grounded_retry(llm_result.get("content", ""), top_chunks):
            retry_suffix = (
                "\n\nCác đoạn trên có chứa dữ liệu liên quan. Hãy nêu giá trị cụ thể "
                "từ bảng hoặc điều khoản và trích dẫn; nếu vẫn thiếu, nêu rõ phần nào thiếu."
            )
            llm_result = service.model_router.generate(
                prompt=user_prompt + retry_suffix,
                system_prompt=STRICT_LEGAL_SYSTEM_PROMPT,
                complexity=complexity,
                temperature=0.0,
                compact_prompt=compact_prompt + retry_suffix,
            )
        return {"complexity": complexity, "llm_result": llm_result}

    def verify(state: ChatState) -> dict[str, Any]:
        query = state["query"]
        top_chunks = state["top_chunks"]
        llm_result = state["llm_result"]
        answer = strip_embedded_scope_refusal(
            to_plain_text(service._repair_answer(llm_result.get("content", "")))
        )
        answer_gate = gate_answer(answer, top_chunks)
        if answer_gate["passed"] is False:
            answer = answer + "\n\n" + FIDELITY_CAVEAT_MESSAGE
        claim_verification = verify_evidence_claims(answer, top_chunks)
        citations = service._build_citations(
            select_cited_evidence(answer, top_chunks)
            or service._cited_chunks(answer, top_chunks)
        )
        return {"result": {
            "query": query,
            "answer": answer,
            "citations": citations,
            "provider": llm_result.get("provider", "unknown"),
            "model": llm_result.get("model", "unknown"),
            "complexity": state["complexity"],
            "latency_retrieval_ms": round(state["latency_retrieval_ms"], 1),
            "latency_rerank_ms": round(state["latency_rerank_ms"], 1),
            "latency_total_ms": _total_ms(state),
            "claim_verification": claim_verification,
            "fidelity_gate": answer_gate,
        }}

    def _route_done_or_next(next_name: str):
        def _route(state: ChatState) -> str:
            return END if state.get("result") is not None else next_name
        return _route

    graph = StateGraph(ChatState)
    graph.add_node("scope", scope_node)
    graph.add_node("deterministic_early", deterministic_early)
    graph.add_node("retrieve", retrieve)
    graph.add_node("deterministic_late", deterministic_late)
    graph.add_node("rerank_gate", rerank_gate)
    graph.add_node("generate", generate)
    graph.add_node("verify", verify)
    graph.set_entry_point("scope")
    graph.add_conditional_edges("scope", _route_done_or_next("deterministic_early"))
    graph.add_conditional_edges(
        "deterministic_early", _route_done_or_next("retrieve")
    )
    graph.add_edge("retrieve", "deterministic_late")
    graph.add_conditional_edges(
        "deterministic_late", _route_done_or_next("rerank_gate")
    )
    graph.add_conditional_edges("rerank_gate", _route_done_or_next("generate"))
    graph.add_conditional_edges("generate", _route_done_or_next("verify"))
    graph.add_edge("verify", END)
    return graph.compile()
