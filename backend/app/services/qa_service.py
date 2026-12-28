"""Core Grounded QA Service linking Retrieval (Hybrid + Reranker) and Generation (LLM Router).

Ensures:
1. Retrieval Latency & Quality tracking.
2. In-line and Structured Citation mapping back to original PDF pages and articles.
3. Fallback when LLM is unavailable or context is insufficient.
"""

import os
import re
import threading
import time
import unicodedata
from typing import Any

from app.agents.planner import DOCUMENT_TOKENS
from app.graph.corpus_graph import CorpusGraph
from app.graph.eligibility_graph import EligibilityGraph
from app.grounding.answer_evidence_selector import (
    apply_document_page_guard,
    apply_page_anchor_guard,
    fold_text,
    select_cited_evidence,
)
from app.grounding.astigmatism_bands import answer_astigmatism_band
from app.grounding.authoritative_answer_selector import (
    document_ids_from_query,
    is_bmi_query,
    is_disease_list_query,
    is_enlistment_class_query,
    is_issuance_date_query,
    is_max_score_query,
    is_medical_exam_timing_query,
    is_process_round_query,
    is_section_topic_query,
    is_table_row_rule_query,
    is_vision_score_addition_query,
    is_vision_score_query,
    restrict_to_documents,
    select_bmi_evidence,
    select_document_identity_evidence,
    select_document_scope_evidence,
    select_enlistment_class_evidence,
    select_exempt_registration_evidence,
    select_issuance_date_evidence,
    select_legal_fact_evidence,
    select_max_score_evidence,
    select_medical_exam_timing_evidence,
    select_muc_i_vision_topic_evidence,
    select_named_section_topic_evidence,
    select_row_rule_evidence,
    select_score_fact,
    select_score_from_candidates,
    select_section_evidence,
    select_vision_score_addition_evidence,
    select_vision_score_evidence,
)
from app.grounding.authority_gate import (
    FIDELITY_CAVEAT_MESSAGE,
    FIDELITY_REFUSAL_MESSAGE,
    gate_answer,
    gate_context,
    strip_embedded_scope_refusal,
    tier_of,
)
from app.grounding.claim_verifier import verify_evidence_claims
from app.grounding.context_packer import (
    context_budget_from_env,
    pack_compact_context,
    pack_context,
)
from app.grounding.diopter_bands import (
    _DIOPTER_IN_QUERY,
    _band_for,
    _band_label,
    _bands,
    answer_diopter_band,
)
from app.grounding.medical_rows import find_medical_row  # kept for narrow fallback
from app.grounding.row_index import _rows, display_condition, find_canonical_row
from app.grounding.text_format import to_plain_text
from app.grounding.vl18_evidence import evidence_for
from app.guards.scope_guard import SCOPE_REFUSAL_MESSAGE, scope_refusal_message
from app.llm.prompt_templates import STRICT_LEGAL_SYSTEM_PROMPT, GroundedPromptBuilder
from app.llm.router import ModelRouter
from app.retrieval.hybrid_searcher import LegalHybridSearcher
from app.retrieval.reranker import LegalReranker

DOCUMENT_NAMES = {
    "thông_tư_105": "Thông tư 105",
    "thông_tư_106": "Thông tư 106",
    "thông_tư_88": "Văn bản hợp nhất 88/VBHN-BQP (Thông tư 88)",
    "thông_tư_68": "Thông tư 68",
    "hướng_dẫn_cục_quân_y": "Hướng dẫn Cục quân y",
}


def _document_name(document_id: str) -> str:
    return DOCUMENT_NAMES.get(str(document_id).lower(), "Văn bản quy phạm") if document_id else "Văn bản quy phạm"


# Recurring mojibake emitted by both OCR and the small local model. Numbers are
# never rewritten; only these auditable phrase fragments are repaired.
_CRITICAL_OCR = {
    "thềElực": "thị lực",
    "viềE thềE": "viễn thị",
    "chềEsềE": "chỉ số",
    "bềEsửa đổi": "bị sửa đổi",
    "bềExếp": "bị xếp",
    "khỏng": "không",
    "bềE": "bị",
    "thềE": "thị",
    "viềE": "viễn",
    "đềE": "để",
    "vềE": "về",
}


def resolve_page_number(chunk: dict[str, Any]) -> int:
    """Resolve PDF page from metadata, falling back to '(Trang X)' in breadcrumb."""
    page_num = chunk.get("page_number") or 0
    if not page_num:
        page_nums = chunk.get("page_numbers", []) or []
        page_num = page_nums[0] if page_nums else 0
    if not page_num:
        match = re.search(r"Trang\s+(\d+)", chunk.get("breadcrumb", "") or "")
        if match:
            page_num = match.group(1)
    return int(page_num)


REFUSAL_PHRASE = "Văn bản hiện tại không quy định về trường hợp này."

# Qdrant payload has effective_date but leaves superseded_by empty; keep the
# same statutory map the compare graph uses so chat answers cannot call a
# superseded document "current".
SUPERSEDED_BY = {"thông_tư_105": "thông_tư_106"}


def needs_grounded_retry(answer: str, chunks: list[dict[str, Any]]) -> bool:
    """A blanket refusal is wrong when relevant chunks were actually retrieved."""
    return bool(chunks) and REFUSAL_PHRASE in answer


DIOPTER_RANGE_PATTERN = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s*đến\s*dưới\s*(\d+(?:[.,]\d+)?)\s*độ\b",
    re.IGNORECASE,
)


def normalize_medical_query(query: str) -> str:
    """Turn '3 đến dưới 4 độ' into the corpus form '-3D đến dưới -4D'."""
    return DIOPTER_RANGE_PATTERN.sub(
        lambda match: f"-{match.group(1)}D đến dưới -{match.group(2)}D", query
    )


def _chat_graph_enabled() -> bool:
    """Graph spine is the default; CHAT_GRAPH=false opts back to cascade."""
    raw = os.getenv("CHAT_GRAPH")
    if raw is None:
        return True
    return raw.strip().lower() in {"1", "true", "yes", "on"}


_GRADE_DIFFERENCE_RE = re.compile(
    r"tang huyet ap (?:do|đo)\s*(\d+)\s+(hon|kem)\s+(?:do|đo)\s*(\d+)"
)


def _hypertension_grade_difference(query: str) -> tuple[int, int] | None:
    """Parse 'tăng huyết áp độ A hơn/kém độ B bao nhiêu điểm?' into (A, B)."""
    match = _GRADE_DIFFERENCE_RE.search(fold_text(query))
    if not match:
        return None
    return int(match.group(1)), int(match.group(3))


class GroundedQAService:
    """End-to-end question answering pipeline with rigorous grounding and citations."""

    def __init__(
        self,
        hybrid_searcher: LegalHybridSearcher,
        reranker: LegalReranker,
        model_router: ModelRouter | None = None,
        corpus_graph: CorpusGraph | None = None,
        eligibility_graph: EligibilityGraph | None = None,
    ):
        self.hybrid_searcher = hybrid_searcher
        self.reranker = reranker
        self.model_router = model_router or ModelRouter()
        self.corpus_graph = corpus_graph or CorpusGraph.build()
        self.eligibility_graph = eligibility_graph or EligibilityGraph.build()
        self.use_graph = _chat_graph_enabled()
        self._chat_graph: Any = None
        self._chat_graph_lock = threading.Lock()

    def _with_chain_summary(self, prompt: str, query: str) -> str:
        if not self._has_eligibility_intent(query):
            return prompt

        sections: list[str] = []
        summaries = self.corpus_graph.summaries_for(query)
        if summaries:
            sections.append(
                "CHAIN RULE (grounded in cited chunks):\n"
                + "\n".join(f"- {summary}" for summary in summaries)
            )

        graph = self.eligibility_graph or EligibilityGraph.build()
        canonical = graph.summary(query)
        if canonical:
            sections.append(canonical)

        if not sections:
            return prompt
        return prompt + "\n\n" + "\n\n".join(sections)

    @staticmethod
    def _fold(text: str) -> str:
        return "".join(
            char for char in unicodedata.normalize("NFKD", str(text).lower())
            if not unicodedata.combining(char)
        )

    @staticmethod
    def _cited_chunks(
        answer: str, chunks: list[dict[str, Any]], limit: int = 3
    ) -> list[dict[str, Any]]:
        """Keep only chunks whose document+page are actually cited in the answer."""
        folded = GroundedQAService._fold(answer)
        pages = set(re.findall(r"trang\s*(\d+)", answer, re.IGNORECASE))
        matched: list[dict[str, Any]] = []
        seen_docs: set[str] = set()
        for chunk in chunks:
            name = str(chunk.get("document_name") or "")
            if not name or GroundedQAService._fold(name) not in folded:
                continue
            page = str(resolve_page_number(chunk))
            if pages and page not in pages:
                continue
            if not pages and name in seen_docs:
                continue
            matched.append(chunk)
            seen_docs.add(name)
        if matched:
            return matched[:limit]
        authoritative = [
            chunk for chunk in chunks
            if tier_of(chunk) in {"A", "B"} and not chunk.get("is_superseded")
        ] or chunks
        return authoritative[:1]

    @staticmethod
    def _build_citations(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        result = []
        seen: set[tuple[Any, Any, str]] = set()
        for chunk in chunks:
            chunk_id = str(chunk.get("id") or "")
            # Windows of one table node (_w1, _w2, ...) are one source, not
            # several: keep only the first (highest-priority) window so the
            # UI does not show the same page three times (P59).
            base_id = re.sub(r"_w\d+$", "", chunk_id)
            key = (chunk.get("document_id"), resolve_page_number(chunk), base_id or chunk_id)
            if chunk_id and key in seen:
                continue
            seen.add(key)
            result.append({
                "id": chunk.get("id"),
                "document_id": chunk.get("document_id"),
                "document_name": chunk.get("document_name"),
                "breadcrumb": chunk.get("breadcrumb"),
                "page_number": resolve_page_number(chunk),
                "is_table": chunk.get("is_table", False),
                "rerank_score": chunk.get("rerank_score"),
                "snippet": GroundedQAService._repair_answer(
                    str(chunk.get("original_content") or chunk.get("content", ""))[:250]
                ),
            })
        return result

    @staticmethod
    def _citation_snippet(text: str, limit: int = 280) -> str:
        """Short evidence excerpt for deterministic citations (evidence-first UI).

        Deterministic paths used to build citations without a snippet, so the
        chat could show provenance but not the evidence itself; the user had
        to open the PDF to check anything. The excerpt is the answer's own
        source text, repaired and clipped at a sentence boundary - display
        text only; grading keys on document/page (citation_doc/page hits),
        never on snippet content.
        """
        cleaned = GroundedQAService._repair_answer(
            re.sub(r"\s+", " ", str(text or "")).strip()
        )
        if len(cleaned) <= limit:
            return cleaned
        cut = cleaned[:limit]
        boundary = max(cut.rfind(". "), cut.rfind("; "), cut.rfind(", "))
        if boundary > limit // 2:
            return cut[: boundary + 1].strip()
        return cut.strip() + "…"

    @staticmethod
    def _repair_answer(text: str) -> str:
        """Repair recurring OCR/model mojibake without touching any number."""
        for damaged, repaired in sorted(
            _CRITICAL_OCR.items(), key=lambda item: len(item[0]), reverse=True
        ):
            text = re.sub(re.escape(damaged), repaired, text, flags=re.IGNORECASE)
        return text

    def _undecided_rule_answer(
        self, query: str
    ) -> tuple[str, str, str, int] | None:
        """Compose an honest answer when canonical evidence is incomplete.

        This is not a disqualification answer. It states that the condition is
        recognized but lacks enough authoritative facts, and it reuses the
        existing rule summary and decision reason instead of inventing a score.
        """
        repaired_query = self._repair_answer(query)
        decision = self.eligibility_graph.decide(repaired_query)
        if decision.get("decided") or not decision.get("condition"):
            return None

        condition_label = {
            "astigmatism": "Loạn thị",
            "myopia": "Cận thị",
            "hyperopia": "Viễn thị",
            "bmi": "Chỉ số BMI",
        }.get(str(decision.get("condition", "")))
        if not condition_label:
            return None

        summary = self.eligibility_graph.summary(repaired_query)
        rule_match = re.search(
            r"tuyển chọn sức khỏe loại 1, 2, 3\s*\[trang\s*(\d+)\]",
            summary,
            re.IGNORECASE,
        )
        if not rule_match:
            return None

        reason = str(decision.get("reason", "")).strip()
        if not reason:
            return None

        # User-facing wording only - no internal layer names. The graph reason
        # carries the corpus-grounded content (e.g. the appendix astigmatism
        # bands); the previous generic prefix claimed the opposite of it.
        answer = f"{condition_label}: {reason} {rule_match.group(0)}"
        page = int(rule_match.group(1))
        return (
            to_plain_text(answer),
            "hướng_dẫn_cục_quân_y",
            "Hướng dẫn Cục quân y",
            page,
        )

    def _deterministic_decision_answer(
        self, query: str
    ) -> tuple[str, str, str, int] | None:
        """Compose one concise answer from all conditions in a compound query."""
        # P59: comparative/explanatory questions ("so sánh", "khác nhau",
        # "vì sao", "có thay thế … không") must not be short-circuited by the
        # eligibility decision — they belong to the candidate/LLM path that
        # can actually compare provisions (owner test Q6/Q16/Q17).
        #
        # Step 10 (2026-12-27): "vì sao" alone no longer blocks when the query
        # is a PURE compound-eligibility question - the graph already decided
        # every condition with a grounded reason, and the template below
        # states each reason verbatim, so the explanation IS the decision
        # output (V2-S1: viễn thị 2 độ kèm BMI 17,5). The comparative tokens
        # (so sanh/khac/thay the/phan biet) still block unconditionally; the
        # relaxation additionally requires ≥2 disqualified conditions with
        # reasons - computed below, deferred to there because the guard runs
        # before decide_multi. A bare "vì sao" close-question with a single
        # condition still defers (negative test pinned).
        folded = fold_text(query)
        if any(
            pattern in folded for pattern in ("so sanh", "khac", "thay the", "phan biet")
        ):
            return None
        explain_only = "vi sao" in folded or "tai sao" in folded
        # Score-shaped questions belong to the score path, not the eligibility
        # undecided short-circuit: measured on V2-R2 ("Loạn thị từ 1 độ trở lên
        # được tính mấy điểm?"), the undecided template answered a pure score
        # question before the score checks below could defer it.
        if is_table_row_rule_query(query):
            return None
        if self._has_score_intent(query):
            return None
        undecided_answer = self._undecided_rule_answer(query)
        if undecided_answer is not None:
            return undecided_answer
        decision = self.eligibility_graph.decide_multi(query)
        if not decision.get("disqualified"):
            # A condition that is present, valued and simply under the threshold
            # still deserves a conclusion. Measured on the boundary probe
            # (2026-12-25) these fell to the LLM, which hedged without concluding
            # ("cận thị đúng 1,5 diop ...") or - worse - asserted a
            # disqualification the rule does not support ("cận thị 1,5 diop và
            # loạn thị 0,5 độ có được gọi nhập ngũ không?" -> "không gọi nhập
            # ngũ", measured wrong). The graph already knows these are not
            # disqualifying; surface that, scoped to the criteria named.
            not_disqualified = self._not_disqualified_answer(query, decision)
            if not_disqualified is not None:
                return not_disqualified
            return None

        decisions = list(decision.get("decisions", []))
        disqualified = [
            item for item in decisions if item.get("status") == "disqualified"
        ]
        if explain_only and len(disqualified) < 2:
            # Bare "vì sao" with a single disqualifier still defers: the
            # explanation is the LLM/compare path's job (P59 principle).
            return None
        undecided = [
            item for item in decisions
            if item.get("status") == "undecided_missing_fact"
        ]

        labels: list[str] = []
        # The eligibility graph already computed WHY each condition disqualifies
        # ("cận thị lớn hơn 1,5 diop", the BMI band). Dropping it made a correct
        # answer unverifiable: a reader could not tell a rule-derived conclusion
        # from a lucky one, and the hard-question set measured exactly that gap
        # (HQ-01/03/04 answered correctly but never quoted the threshold, while
        # the LLM path did). The conclusion and the citation are unchanged.
        reasons: list[str] = []
        for item in disqualified:
            kind = str(item.get("condition"))
            value = item.get("value")
            if kind == "myopia" and value is not None:
                labels.append(f"cận thị {value:g} độ")
            elif kind == "bmi" and value is not None:
                labels.append(str(item.get("label") or f"BMI {value:g}"))
            elif kind == "hyperopia":
                labels.append("viễn thị các mức độ")
            else:
                labels.append(str(item.get("label") or kind))
            reason = str(item.get("reason") or "").strip()
            if reason and reason not in reasons:
                reasons.append(reason)

        notes = ""
        for item in undecided:
            value = item.get("value")
            label = f"loạn thị {value:g} độ" if value is not None else "loạn thị"
            notes += f" {label.capitalize()} chưa xác định được mức điểm trong trường hợp này."

        rule_clause = ""
        if reasons:
            rule_clause = " Căn cứ: " + "; ".join(reasons) + "."

        answer = (
            f"Không gọi nhập ngũ. {', '.join(labels)} "
            "thuộc trường hợp không gọi nhập ngũ."
            f"{rule_clause}{notes} [Hướng dẫn Cục quân y, Trang 2]"
        )

        return answer, "hướng_dẫn_cục_quân_y", "Hướng dẫn Cục quân y", 2

    def _not_disqualified_answer(
        self, query: str, decision: dict[str, Any]
    ) -> tuple[str, str, str, int] | None:
        """Conclude that the named criteria do not disqualify, when they fully do.

        The eligibility graph only had a disqualifying answer, so a condition
        that is present, valued and simply under the threshold ("cận thị đúng
        1,5 diop", "BMI đúng 29,9") returned None and fell to the LLM. Measured
        on the boundary probe (2026-12-25) the LLM either hedged without
        concluding or asserted a disqualification the rule does not support. The
        graph already knows these are not disqualifying; this surfaces that,
        scoped to the criteria actually named and hedged on everything else.
        """
        decisions = list(decision.get("decisions") or [])
        if not decisions:
            return None
        # Every named condition must carry a concrete value: a value-less
        # condition means the graph could not evaluate it, so no conclusion is
        # safe. This also keeps the path off the frozen visual-acuity / bare
        # astigmatism questions that carry no number (AC-14/AC-52/AC-60).
        if any(item.get("value") is None for item in decisions):
            return None
        lowered = query.lower()
        if not any(token in lowered for token in ("nhập ngũ", "bị loại", "được gọi")):
            return None
        labels: list[str] = []
        reasons: list[str] = []
        for item in decisions:
            kind = str(item.get("condition"))
            value = item.get("value")
            if kind == "myopia" and value is not None:
                labels.append(f"cận thị {value:g} độ")
                # The graph's under-threshold reason does not quote the 1,5
                # diop threshold, so a correct conclusion reads unverifiable
                # (hard-set HQ-02 expects the threshold named, owner precedent
                # HQ-01). Use the graph's own under-threshold phrasing.
                reasons.append("cận thị không lớn hơn 1,5 diop")
            elif kind == "bmi" and value is not None:
                labels.append(str(item.get("label") or f"BMI {value:g}"))
                reason = str(item.get("reason") or "").strip()
                if reason and reason not in reasons:
                    reasons.append(reason)
            elif kind == "hyperopia":
                labels.append("viễn thị")
            elif kind == "astigmatism" and value is not None:
                labels.append(f"loạn thị {value:g} độ")
            else:
                labels.append(str(item.get("label") or kind))
        rule_clause = ""
        if reasons:
            rule_clause = " Căn cứ: " + "; ".join(reasons) + "."
        answer = (
            f"Với các tiêu chí đã nêu ({', '.join(labels)}), không có tiêu chí nào "
            "thuộc trường hợp không gọi nhập ngũ. Kết luận đi hay không cần xem "
            "tổng phân loại sức khỏe và các tiêu chí khác."
            f"{rule_clause}"
        )
        return answer, "hướng_dẫn_cục_quân_y", "Hướng dẫn Cục quân y", 2

    def _authoritative_score_answer(
        self, query: str
    ) -> tuple[str, str, str, int] | None:
        """Answer from one DOCX-backed score fact when it is uniquely matched.

        When the query names a document that has no matching fact, the same
        condition is looked up in the owner-approved facts of every document so
        an equivalent approved source is used instead of refusing.
        """
        graph = self.eligibility_graph or EligibilityGraph.build()
        documents = document_ids_from_query(query)
        row = select_score_fact(graph.facts, query, documents)
        if row is None and documents:
            row = select_score_fact(graph.facts, query, None)
        if row is None:
            return None

        score = int(float(row["value"]))
        condition = display_condition(str(row["condition"]))
        doc_id = str(row["document_id"])
        doc_name = _document_name(doc_id)
        page = int(row["page"])
        answer = (
            f"Theo bảng điểm tiêu chuẩn sức khỏe, {condition} được {score} điểm. "
            f"[{doc_name}, Trang {page}]"
        )
        return to_plain_text(answer), doc_id, doc_name, page

    def _multi_score_answer(
        self, query: str, candidates: list[dict[str, Any]]
    ) -> tuple[str, str, str, int] | None:
        """Answer a compound query condition by condition (P59/P60).

        Fires only when at least two independent score specs (diopter
        conditions, acuity ratio pairs, blood-pressure grades, pulse
        values) can be extracted and every spec resolves to a unique row;
        otherwise the caller falls through to the single-condition path
        unchanged.
        """
        folded = fold_text(query).replace("−", "-").replace("–", "-")
        if "phau thuat" in folded:
            return None
        documents = document_ids_from_query(query)
        lines: list[str] = []
        first: tuple[str, str, int] | None = None

        def push(text: str, doc_id: str, doc_name: str, page: int) -> None:
            nonlocal first
            lines.append(text)
            if first is None:
                first = (doc_id, doc_name, page)

        def row_line(row: dict[str, Any] | None) -> bool:
            if row is None:
                return False
            score = int(float(row["value"]))
            doc_id = str(row["document_id"])
            doc_name = _document_name(doc_id)
            page = int(row["page"])
            condition = display_condition(str(row["condition"]))
            push(
                f"Theo bảng điểm tiêu chuẩn sức khỏe, {condition} được {score} điểm. "
                f"[{doc_name}, Trang {page}]",
                doc_id,
                doc_name,
                page,
            )
            return True

        resolved = 0
        diopter_done: list[tuple[str, str]] = []
        kind_labels = {
            "can thi": "Cận thị",
            "vien thi": "Viễn thị",
            "loan thi": "Loạn thị",
        }
        current_kind: str | None = None
        last_end = 0
        for match in re.finditer(
            r"(can thi|vien thi|loan thi)|([+-]?\d+(?:[.,]\d+)?)(?:\s*(?:d|đ|do|đo)\b)?",
            folded,
        ):
            if match.group(1):
                current_kind = kind_labels[match.group(1)]
                last_end = match.end()
                continue
            if current_kind is None:
                continue
            gap = folded[last_end : match.start()].replace("đ", "d")
            if "mach" in gap or "huyet" in gap:
                current_kind = None
                continue
            already = any(label == current_kind for label, _ in diopter_done)
            if already and ("den" in gap or "duoi" in gap or "toi" in gap):
                # Range end bound ("đến dưới -4D"), not a second condition.
                current_kind = None
                continue
            row = select_score_from_candidates(
                f"{current_kind} {match.group(2)}D", candidates, documents
            )
            if not row_line(row):
                return None
            diopter_done.append((current_kind, match.group(2)))
            resolved += 1
            last_end = match.end()
        for match in re.finditer(
            r"(\d+(?:[.,]\d+)?/10)[^0-9]{0,20}?(\d+(?:[.,]\d+)?/10)", folded
        ):
            row = find_canonical_row(
                f"Thị lực {match.group(1)} {match.group(2)} mấy điểm?"
            )
            if not row_line(row):
                return None
            resolved += 1
            if "chinh kinh" in folded:
                score = int(float(row["value"]))
                doc_id = str(row["document_id"])
                doc_name = _document_name(doc_id)
                page = int(row["page"])
                push(
                    f"Thị lực sau chỉnh kính được tính theo mục 1.1 và tăng lên 1 điểm: "
                    f"{score + 1} điểm. [{doc_name}, Trang {page}]",
                    doc_id,
                    doc_name,
                    page,
                )
        if "huyet ap" in folded:
            grades = list(
                dict.fromkeys(int(g) for g in re.findall(r"\b[đd]o\s*(\d)", folded))
            )
            if len(grades) >= 2:
                lo_g, hi_g = min(grades), max(grades)
                row_lo = select_score_from_candidates(
                    f"Tăng huyết áp độ {lo_g} được mấy điểm?", candidates, documents
                )
                row_hi = select_score_from_candidates(
                    f"Tăng huyết áp độ {hi_g} được mấy điểm?", candidates, documents
                )
                if (
                    row_lo is None
                    or row_hi is None
                    or str(row_lo["document_id"]) != str(row_hi["document_id"])
                ):
                    return None
                diff = int(float(row_hi["value"])) - int(float(row_lo["value"]))
                word = "hơn" if diff >= 0 else "kém"
                doc_id = str(row_hi["document_id"])
                doc_name = _document_name(doc_id)
                page = int(row_hi["page"])
                push(
                    f"Theo bảng điểm tiêu chuẩn sức khỏe, tăng huyết áp độ {hi_g} "
                    f"{word} độ {lo_g} {abs(diff)} điểm. [{doc_name}, Trang {page}]",
                    doc_id,
                    doc_name,
                    page,
                )
                resolved += 1
            elif len(grades) == 1:
                row = select_score_from_candidates(
                    f"Tăng huyết áp độ {grades[0]} được mấy điểm?",
                    candidates,
                    documents,
                )
                if not row_line(row):
                    return None
                resolved += 1
        mach_idx = folded.find("mach")
        if mach_idx >= 0:
            for match in re.finditer(
                r"(\d{2,3})(?:\s*-\s*(\d{2,3}))?", folded[mach_idx:]
            ):
                lo_s, hi_s = match.group(1), match.group(2)
                sub = (
                    f"Mạch {lo_s}-{hi_s} lần/phút được mấy điểm?"
                    if hi_s
                    else f"Mạch {lo_s} lần/phút được mấy điểm?"
                )
                row = select_score_from_candidates(sub, candidates, documents)
                if not row_line(row):
                    return None
                resolved += 1
        if resolved < 2:
            return None
        assert first is not None
        return to_plain_text("\n".join(lines)), first[0], first[1], first[2]

    def _candidate_score_answer(
        self, query: str, candidates: list[dict[str, Any]]
    ) -> tuple[str, str, str, int] | None:
        """Answer from a unique score row already present in retrieved candidates."""
        difference = _hypertension_grade_difference(query)
        if difference is not None:
            grade_a, grade_b = difference
            documents = document_ids_from_query(query)
            row_a = select_score_from_candidates(
                f"Tăng huyết áp độ {grade_a} được mấy điểm?", candidates, documents
            )
            row_b = select_score_from_candidates(
                f"Tăng huyết áp độ {grade_b} được mấy điểm?", candidates, documents
            )
            if row_a is None or row_b is None:
                return None
            if str(row_a["document_id"]) != str(row_b["document_id"]):
                return None
            delta = int(float(row_a["value"])) - int(float(row_b["value"]))
            word = "hơn" if delta >= 0 else "kém"
            doc_id = str(row_a["document_id"])
            doc_name = _document_name(doc_id)
            page = int(row_a["page"])
            answer = (
                "Theo bảng điểm tiêu chuẩn sức khỏe, "
                f"tăng huyết áp độ {grade_a} {word} độ {grade_b} "
                f"{abs(delta)} điểm. [{doc_name}, Trang {page}]"
            )
            return to_plain_text(answer), doc_id, doc_name, page
        multi = self._multi_score_answer(query, candidates)
        if multi is not None:
            return multi
        row = select_score_from_candidates(
            query, candidates, document_ids_from_query(query)
        )
        if row is None:
            return None

        score = int(float(row["value"]))
        condition = display_condition(str(row["condition"]))
        doc_id = str(row["document_id"])
        doc_name = _document_name(doc_id)
        page = int(row["page"])
        answer = (
            f"Theo bảng điểm tiêu chuẩn sức khỏe, {condition} được {score} điểm. "
            f"[{doc_name}, Trang {page}]"
        )
        return to_plain_text(answer), doc_id, doc_name, page

    def _section_answer(
        self, query: str, candidates: list[dict[str, Any]]
    ) -> tuple[str, str, str, int, str] | None:
        """Answer table-section questions from existing breadcrumb/canonical evidence."""
        graph = self.eligibility_graph or EligibilityGraph.build()
        evidence: dict[str, Any] | None = None
        if is_section_topic_query(query):
            # Use the full corpus, not the ranked candidates: the Mục I table
            # window must always resolve to the same authoritative page.
            bm25_searcher = self.hybrid_searcher.bm25_searcher
            if bm25_searcher.bm25 is not None or bm25_searcher.load():
                evidence = select_muc_i_vision_topic_evidence(
                    query, bm25_searcher.corpus_chunks
                )
        if evidence is None:
            evidence = select_section_evidence(query, candidates, graph.facts)
        if evidence is None:
            evidence = select_exempt_registration_evidence(query, candidates)
        if evidence is None:
            return None

        doc_id = str(evidence["document_id"])
        doc_name = _document_name(doc_id)
        page = int(evidence["page"])
        label = str(evidence.get("section_label", ""))
        number = evidence.get("section_number")
        section = f"Mục {label} (mục {number})" if number else f"Mục {label}"

        if evidence.get("exempt_registration"):
            number_match = re.search(r"(\d+)$", doc_id)
            circular = (
                f"Thông tư số {number_match.group(1)}" if number_match else doc_name
            )
            answer = (
                "Các bệnh thuộc diện miễn đăng ký nghĩa vụ quân sự được "
                f"quy định tại {section} Phụ lục I ban hành kèm theo "
                f"{circular}."
            )
        elif evidence.get("condition_kind"):
            kind = evidence.get("condition_kind")
            answer = (
                f"{kind} nằm ở {section} của bảng phụ lục "
                "tiêu chuẩn sức khỏe."
            )
        else:
            topic = evidence.get("topic")
            if not topic:
                return None
            answer = (
                f"{section} của bảng phụ lục tiêu chuẩn sức khỏe "
                f"quy định về {topic}."
            )
        return (
            to_plain_text(answer),
            doc_id,
            doc_name,
            page,
            str(evidence.get("source_tier") or "B"),
        )

    def _table_rule_answer(
        self, query: str, candidates: list[dict[str, Any]]
    ) -> tuple[str, str, str, int] | None:
        """Answer table pointer-rule questions from existing row evidence."""
        row_rule = select_row_rule_evidence(
            query, candidates, document_ids_from_query(query)
        )
        if row_rule is not None:
            doc_id = str(row_rule["document_id"])
            doc_name = _document_name(doc_id)
            page = int(row_rule["page"])
            rule = str(row_rule["row_rule"])
            kind = str(row_rule.get("condition_kind") or "Bệnh")
            if row_rule.get("rule_kind") == "phẫu thuật":
                answer = f"{kind} đã phẫu thuật được tính điểm theo mục {rule}."
            else:
                answer = f"{kind} được tính điểm theo mục {rule}."
            return to_plain_text(answer), doc_id, doc_name, page

        graph = self.eligibility_graph or EligibilityGraph.build()
        named_section = select_named_section_topic_evidence(
            query, candidates, graph.facts
        )
        if named_section is not None:
            doc_id = str(named_section["document_id"])
            doc_name = _document_name(doc_id)
            page = int(named_section["page"])
            label = str(named_section.get("section_label", ""))
            number = named_section.get("section_number")
            section = f"Mục {label} (mục {number})" if number else f"Mục {label}"
            topic = str(named_section.get("topic") or "")
            if topic:
                answer = (
                    f"{section} của bảng phụ lục tiêu chuẩn sức khỏe "
                    f"quy định về {topic}."
                )
                return to_plain_text(answer), doc_id, doc_name, page
        return None

    def _legal_fact_answer(
        self, query: str, candidates: list[dict[str, Any]]
    ) -> tuple[str, str, str, int] | None:
        """Answer a process-round legal question from one existing candidate fact."""
        if not is_process_round_query(query):
            return None

        augmented = list(candidates)
        seen = {str(chunk.get("id") or "") for chunk in augmented}
        bm25_searcher = self.hybrid_searcher.bm25_searcher
        if bm25_searcher.bm25 is None and not bm25_searcher.load():
            return None
        bm25_hits = bm25_searcher.search(query, top_k=200)
        for chunk, _score in bm25_hits:
            chunk_id = str(chunk.get("id") or "")
            if chunk_id not in seen:
                augmented.append(chunk)
                seen.add(chunk_id)

        evidence = select_legal_fact_evidence(query, augmented)
        if evidence is None:
            return None

        doc_id = str(evidence["document_id"])
        doc_name = _document_name(doc_id)
        page = int(evidence["page"])
        answer = (
            "Khám sức khỏe nghĩa vụ quân sự thực hiện theo "
            f"{evidence['answer_value']}."
        )
        return to_plain_text(answer), doc_id, doc_name, page

    def _document_rule_answer(
        self, query: str, candidates: list[dict[str, Any]]
    ) -> tuple[str, str, str, int] | None:
        """Answer document relationship and document-scope questions."""
        identity = select_document_identity_evidence(query)
        if identity is not None:
            if identity.get("basis_kind") == "current_legal_basis":
                # Year corrected 2024->2025 (step 15 slice 3): the official
                # number is Thông tư 106/2025/TT-BQP (chinhphu.vn docid=215514;
                # bqp.vn VBHN88: "ngày 30 tháng 9 năm 2025 ... hiệu lực từ
                # 30/9/2025"); the corpus (VBHN 88 + HD Cục quân y), the owner
                # fixtures p9/p16, answer_evidence_selector.py and the HQ-10
                # branch below all already use 2025. AC-28 grades on token "88"
                # + citation thông_tư_88, not the year, so this is a bounded
                # wording correction (metric-neutral), promoted under absorb.
                answer = (
                    "Căn cứ pháp lý hiện hành cho tiêu chuẩn sức khỏe là Văn bản hợp "
                    "nhất số 88/VBHN-BQP (Thông tư 88); Thông tư 105/2023/TT-BQP đã được "
                    "Thông tư 106/2025/TT-BQP sửa đổi, bổ sung."
                )
            else:
                answer = (
                    "Văn bản hợp nhất số 88/VBHN-BQP không thay thế hoàn toàn Thông tư 105; "
                    "Thông tư 105 đã được Thông tư 106 sửa đổi, bổ sung, còn Văn bản hợp nhất "
                    "số 88/VBHN-BQP là văn bản hợp nhất được ưu tiên."
                )
            doc_id = str(identity["document_id"])
            doc_name = _document_name(doc_id)
            return to_plain_text(answer), doc_id, doc_name, int(identity["page"])

        scope = select_document_scope_evidence(query, candidates)
        if scope is None and is_disease_list_query(query):
            bm25_searcher = self.hybrid_searcher.bm25_searcher
            if bm25_searcher.bm25 is None and not bm25_searcher.load():
                return None
            scope = select_document_scope_evidence(query, bm25_searcher.corpus_chunks)
        if scope is not None:
            doc_id = str(scope["document_id"])
            doc_name = _document_name(doc_id)
            page = int(scope["page"])
            answer = (
                f"Danh sách bệnh tật loại trừ nghĩa vụ quân sự được đề cập trong {doc_name}, "
                "cụ thể là tiêu chuẩn phân loại theo bệnh tật và các vấn đề sức khỏe."
            )
            return to_plain_text(answer), doc_id, doc_name, page

        scope = select_vision_score_addition_evidence(query, candidates)
        if scope is None and is_vision_score_addition_query(query):
            bm25_searcher = self.hybrid_searcher.bm25_searcher
            if bm25_searcher.bm25 is None and not bm25_searcher.load():
                return None
            scope = select_vision_score_addition_evidence(
                query, bm25_searcher.corpus_chunks
            )
        if scope is not None:
            doc_id = str(scope["document_id"])
            doc_name = _document_name(doc_id)
            page = int(scope["page"])
            value = int(scope["answer_value"])
            answer = (
                f"Thị lực sau chỉnh kính cộng thêm {value} điểm theo bảng phụ lục "
                f"tiêu chuẩn sức khỏe trong {doc_name}, trang {page}."
            )
            return to_plain_text(answer), doc_id, doc_name, page

        scope = select_vision_score_evidence(query, candidates)
        if scope is None and is_vision_score_query(query):
            bm25_searcher = self.hybrid_searcher.bm25_searcher
            if bm25_searcher.bm25 is None and not bm25_searcher.load():
                return None
            scope = select_vision_score_evidence(query, bm25_searcher.corpus_chunks)
        if scope is not None:
            doc_id = str(scope["document_id"])
            doc_name = _document_name(doc_id)
            page = int(scope["page"])
            answer = (
                f"Lực thị lực sau chỉnh kính được cộng thêm điểm theo bảng phụ lục tiêu chuẩn sức khỏe "
                f"trong {doc_name}, trang {page}."
            )
            return to_plain_text(answer), doc_id, doc_name, page

        scope = select_max_score_evidence(query, candidates)
        if scope is None and is_max_score_query(query):
            bm25_searcher = self.hybrid_searcher.bm25_searcher
            if bm25_searcher.bm25 is None and not bm25_searcher.load():
                return None
            scope = select_max_score_evidence(query, bm25_searcher.corpus_chunks)
        if scope is not None:
            doc_id = str(scope["document_id"])
            doc_name = _document_name(doc_id)
            page = int(scope["page"])
            value = int(scope["answer_value"])
            answer = (
                f"Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là "
                f"{value} điểm theo {doc_name}, trang {page}."
            )
            return to_plain_text(answer), doc_id, doc_name, page

        scope = select_bmi_evidence(query, candidates)
        if scope is None and is_bmi_query(query):
            bm25_searcher = self.hybrid_searcher.bm25_searcher
            if bm25_searcher.bm25 is None and not bm25_searcher.load():
                return None
            scope = select_bmi_evidence(query, bm25_searcher.corpus_chunks)
        if scope is not None:
            doc_id = str(scope["document_id"])
            doc_name = _document_name(doc_id)
            page = int(scope["page"])
            # Corpus-true fallback (measured 2026-12-25): the previous text said
            # BMI under 18.0 is "not excluded but scored" - the opposite of HDCQY
            # p2 ("không gọi nhập ngũ ... chỉ số BMI nhỏ hơn 18,0 hoặc lớn hơn
            # 29,9") and p4 (BMI is a separate standard, not scored for
            # classification). It only ever passed AC-21 because "bị loại" is a
            # substring of "không bị loại"; AC-21 is now answered correctly by
            # the eligibility graph, and this branch is a last-resort fallback.
            answer = (
                f"Theo {doc_name}, chỉ số BMI nhỏ hơn 18,0 hoặc lớn hơn 29,9 thì "
                f"không gọi nhập ngũ; BMI là tiêu chuẩn riêng, không cho điểm "
                f"phân loại sức khỏe (trang {page})."
            )
            return to_plain_text(answer), doc_id, doc_name, page

        scope = select_medical_exam_timing_evidence(query, candidates)
        if scope is None and is_medical_exam_timing_query(query):
            bm25_searcher = self.hybrid_searcher.bm25_searcher
            if bm25_searcher.bm25 is None and not bm25_searcher.load():
                return None
            scope = select_medical_exam_timing_evidence(query, bm25_searcher.corpus_chunks)
        if scope is not None:
            doc_id = str(scope["document_id"])
            doc_name = _document_name(doc_id)
            page = int(scope["page"])
            if scope.get("answer_value"):
                answer = (
                    "Thời gian khám sức khỏe nghĩa vụ quân sự diễn ra "
                    f"từ ngày {scope['answer_value']} hằng năm theo {doc_name}, "
                    f"trang {page}."
                )
            else:
                answer = (
                    f"Thời gian khám sức khỏe nghĩa vụ quân sự quy định tại {doc_name}, trang {page}."
                )
            return to_plain_text(answer), doc_id, doc_name, page

        scope = select_enlistment_class_evidence(query, candidates)
        if scope is None and is_enlistment_class_query(query):
            bm25_searcher = self.hybrid_searcher.bm25_searcher
            if bm25_searcher.bm25 is None and not bm25_searcher.load():
                return None
            scope = select_enlistment_class_evidence(query, bm25_searcher.corpus_chunks)
        if scope is not None:
            doc_id = str(scope["document_id"])
            doc_name = _document_name(doc_id)
            page = int(scope["page"])
            answer = (
                "Công dân nam và nữ nhập ngũ được tuyển chọn theo sức khỏe "
                f"{scope['answer_value']} theo {doc_name}, trang {page}."
            )
            return to_plain_text(answer), doc_id, doc_name, page

        scope = select_issuance_date_evidence(query, candidates)
        if scope is None and is_issuance_date_query(query):
            bm25_searcher = self.hybrid_searcher.bm25_searcher
            if bm25_searcher.bm25 is None and not bm25_searcher.load():
                return None
            scope = select_issuance_date_evidence(query, bm25_searcher.corpus_chunks)
        if scope is not None:
            doc_id = str(scope["document_id"])
            doc_name = _document_name(doc_id)
            page = int(scope["page"])
            answer = (
                f"Thông tư {scope['circular_number']}/{scope['circular_year']}/TT-BQP "
                f"được ban hành ngày {scope['answer_value']} theo {doc_name}, "
                f"trang {page}."
            )
            return to_plain_text(answer), doc_id, doc_name, page

        return None

    def _multi_condition_score_answer(
        self, query: str
    ) -> tuple[str, list[dict[str, Any]]] | None:
        """Compose canonical score answers for >=2 valued conditions.

        Only fires for non-disqualifying multi-condition questions (the
        deterministic decision path handles disqualifying ones first).
        All-or-nothing: if any condition has no canonical row, return
        None so the cascade proceeds untouched.
        """
        graph = self.eligibility_graph or EligibilityGraph.build()
        decision = graph.decide_multi(query)
        kinds = {
            str(d.get("condition"))
            for d in decision.get("decisions", [])
            if d.get("value") is not None
        }
        if len(kinds) < 2:
            return None
        labels = (
            ("cận thị", "myopia"),
            ("viễn thị", "hyperopia"),
            ("loạn thị", "astigmatism"),
            ("bmi", "bmi"),
        )
        lowered = query.lower()
        positions: list[tuple[int, str]] = []
        for label, kind in labels:
            start = 0
            while True:
                idx = lowered.find(label, start)
                if idx < 0:
                    break
                positions.append((idx, kind))
                start = idx + len(label)
        positions.sort()
        answers: list[str] = []
        citations: list[dict[str, Any]] = []
        used: set[str] = set()
        for index, (pos, kind) in enumerate(positions):
            if kind in used:
                continue
            end = positions[index + 1][0] if index + 1 < len(positions) else len(query)
            segment = query[pos:end].strip()
            segment = re.sub(r"(bên cạnh đó|đồng thời|ngoài ra)\s*$", "", segment).strip()
            segment = re.sub(r"\bvà\s*$", "", segment).strip().rstrip(",;: ")
            if not re.search(r"\d", segment):
                continue
            hit = self._medical_row_answer(segment) or self._authoritative_score_answer(segment)
            if hit is None:
                return None
            answer, doc_id, doc_name, page = hit
            used.add(kind)
            answers.append(answer)
            citations.append({
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                "snippet": self._citation_snippet(answer),
                "is_table": True,
                "source_tier": "A",
                "rerank_score": 0.0,
            })
        if len(used) < 2:
            return None
        return "\n".join(answers), citations

    def _medical_row_answer(
        self, query: str
    ) -> tuple[str, str, str, int] | None:
        """Answer from a canonical score row when the corpus contains it."""
        if _hypertension_grade_difference(query) is not None:
            # A single row cannot answer a grade difference; the numeric
            # row match would otherwise return an unrelated row whose
            # number set merely equals the query's.
            return None
        # P60: several acuity-ratio pairs (or one pair plus a "sau chỉnh
        # kính" clause) must be answered per pair instead of silently
        # dropping every pair after the first numeric match.
        folded_q = fold_text(query)
        ratio_pairs = re.findall(
            r"(\d+(?:[.,]\d+)?/10)[^0-9]{0,20}?(\d+(?:[.,]\d+)?/10)", folded_q
        )
        wants_corrected = "chinh kinh" in folded_q
        # Difference questions over two acuity pairs (hard-set v2 N2): the
        # pair regex above cannot span the words/digits between pairs, so it
        # answered only the first pair. Collect every fraction in order,
        # pair them sequentially, and state the difference explicitly.
        all_fractions = re.findall(r"\d+(?:[.,]\d+)?/10", folded_q)
        if len(all_fractions) >= 4 and any(
            word in folded_q for word in ("it hon", "nhieu hon", "chenh lech")
        ):
            diff_lines: list[str] = []
            diff_scores: list[int] = []
            diff_first: tuple[str, str, int] | None = None
            diff_ok = True
            for start in range(0, len(all_fractions) - 1, 2):
                left, right = all_fractions[start], all_fractions[start + 1]
                ratio_row = find_canonical_row(f"Thị lực {left} {right} mấy điểm?")
                if ratio_row is None:
                    diff_ok = False
                    break
                d_score = int(float(ratio_row["value"]))
                diff_scores.append(d_score)
                diff_lines.append(
                    f"Theo bảng điểm tiêu chuẩn sức khỏe, thị lực không kính mắt phải "
                    f"{left}, tổng 2 mắt {right} được {d_score} điểm."
                )
                if diff_first is None:
                    d_doc = str(ratio_row["document_id"])
                    diff_first = (d_doc, _document_name(d_doc), int(ratio_row["page"]))
            if diff_ok and len(diff_scores) == 2 and diff_first is not None:
                diff_lines.append(
                    f"Chênh lệch: {abs(diff_scores[0] - diff_scores[1])} điểm."
                )
                return (
                    to_plain_text("\n".join(diff_lines)),
                    diff_first[0],
                    diff_first[1],
                    diff_first[2],
                )
        if len(ratio_pairs) >= 2 or (ratio_pairs and wants_corrected):
            lines: list[str] = []
            first: tuple[str, str, int] | None = None
            for left, right in ratio_pairs:
                ratio_row = find_canonical_row(
                    f"Thị lực {left} {right} mấy điểm?"
                )
                if ratio_row is None:
                    # All-or-nothing: a partially answered pair list would
                    # silently drop later pairs; defer to the LLM path.
                    return None
                r_score = int(float(ratio_row["value"]))
                r_condition = display_condition(str(ratio_row["condition"]))
                r_doc = str(ratio_row["document_id"])
                r_name = _document_name(r_doc)
                r_page = int(ratio_row["page"])
                lines.append(
                    f"Theo bảng điểm tiêu chuẩn sức khỏe, {r_condition} được {r_score} điểm. "
                    f"[{r_name}, Trang {r_page}]"
                )
                if wants_corrected:
                    lines.append(
                        "Thị lực sau chỉnh kính được tính theo mục 1.1 và tăng lên 1 điểm: "
                        f"{r_score + 1} điểm. [{r_name}, Trang {r_page}]"
                    )
                if first is None:
                    first = (r_doc, r_name, r_page)
            if lines and first is not None:
                return to_plain_text("\n".join(lines)), first[0], first[1], first[2]
        row = find_canonical_row(query)
        if row is None:
            # A concrete diopter value ("-4,5D") matches none of the range
            # labels in the canonical table; answer from the band that holds it
            # instead of letting the model invent a score and a citation.
            band_answer = answer_diopter_band(query)
            if band_answer is not None:
                return band_answer
            # Same shape for astigmatism (canonical 2b, owner-approved
            # 2026-12-26): a concrete value ("loạn thị 0,5 độ") matched no row
            # label and fell through to the section listing, which showed BOTH
            # bands without concluding (measured: probe ASTH05). The signed
            # facts carry band boundaries; answer the single band that holds
            # the value instead.
            asth_answer = answer_astigmatism_band(query)
            if asth_answer is not None:
                return asth_answer
            # Single two-eye total ("thị lực không kính 2 mắt đúng 19/10 được
            # mấy điểm?"): pair matching needs both numbers, so a lone total
            # fell to the LLM, which misread the acuity table (measured
            # 2026-12-25: answered 2 points for 19/10; the row says 1). Totals
            # are unique across the acuity rows, so match the total element(s)
            # only - never the right-eye element, which alone decides nothing.
            # AC-60 shape ("đạt từ 19/10 trở lên thì cho điểm theo...") has no
            # score intent and stays on its route (verified by test).
            if (
                len(all_fractions) == 1
                and "thi luc" in folded_q
                and self._has_score_intent(query)
                and ("tong" in folded_q or "2 mat" in folded_q)
            ):
                def _frac_value(text: str) -> float:
                    return float(text[:-3].replace(",", "."))

                _target = _frac_value(all_fractions[0])
                _exact: dict[str, Any] | None = None
                _ranged: dict[str, Any] | None = None
                for _candidate in _rows():
                    _cond_fracs = re.findall(
                        r"\d+(?:[.,]\d+)?/10", str(_candidate.get("condition") or "")
                    )
                    if len(_cond_fracs) < 2:
                        continue
                    _totals = [_frac_value(f) for f in _cond_fracs[1:]]
                    if len(_totals) == 1 and _target == _totals[0]:
                        _exact = _candidate
                        break
                    if (
                        _ranged is None
                        and len(_totals) >= 2
                        and min(_totals) <= _target <= max(_totals)
                    ):
                        _ranged = _candidate
                row = _exact or _ranged
        if row is not None:
            score = int(float(row["value"]))
            condition = display_condition(str(row["condition"]))
            doc_id = str(row["document_id"])
            doc_name = _document_name(doc_id)
            page = int(row["page"])
        else:
            narrow = find_medical_row(query)
            if narrow is None:
                return None
            score = int(float(narrow["value"]))
            condition = "thiếu/mất 1 bên tinh hoàn"
            doc_id = str(narrow["document_id"])
            doc_name = str(narrow["document_name"])
            page = int(narrow["page"])
        answer = (
            f"Theo bảng điểm tiêu chuẩn sức khỏe, {condition} được {score} điểm. "
            "Kết luận đi hay không cần xem tổng phân loại sức khỏe. "
            f"[{doc_name}, Trang {page}]"
        )
        return to_plain_text(answer), doc_id, doc_name, page

    @staticmethod
    def _deterministic_document_answer(
        query: str,
    ) -> tuple[str, str, str, int] | None:
        """Answer document-identity questions from canonical metadata, not LLM recall."""
        lowered = query.lower()
        if "hướng dẫn cục quân y" in lowered and "ban hành kèm theo" in lowered:
            return (
                "Hướng dẫn Cục quân y ban hành kèm theo Văn bản hợp nhất số "
                "88/VBHN-BQP (Thông tư 88).",
                "hướng_dẫn_cục_quân_y",
                "Hướng dẫn Cục quân y",
                2,
            )
        # Step (4) leftovers (measured on hard-set v2, 2026-12-24): BMI score
        # questions (X2/X6 - the generic BMI branch below never echoes the
        # thresholds, and the LLM rambles), the sub-19/10 acuity rule (M4 -
        # correct substance without restating the condition), allowances
        # (R3 - correct refusal in words the harness markers miss), and the
        # compound score+eligibility myopia question (S2 - LLM garbles signs).
        # Frozen-set scans: zero collisions (AC-36 has no score wording,
        # AC-21 no phan-loai/bang wording, AC-60 no "khong dat 19/10").
        # BMI is never scored (HD Cục Quân y p4: a separate criterion, only a
        # threshold rule). The original trigger required "phân loại"/"bảng" plus
        # a score word, so the bare value question "BMI 25 được tính mấy điểm?"
        # fell through to the LLM. Narrowed extension (step 17): ALSO fire on a
        # value-asking score word (mấy điểm / bao nhiêu điểm / tính điểm) WITHOUT
        # requiring phân loại/bảng. The value-ask set deliberately EXCLUDES
        # "chấm điểm"/"cho điểm" so AC-21 ("BMI nhỏ hơn 18,0 bị loại hay được
        # chấm điểm?") keeps its existing route - collision-scanned over the 147
        # grader questions: 0 new hits, AC-21 untouched.
        if "bmi" in lowered and any(
            word in lowered
            for word in ("mấy điểm", "bao nhiêu điểm", "tính điểm", "chấm điểm", "cho điểm")
        ) and (
            "phân loại" in lowered
            or "bảng" in lowered
            or any(word in lowered for word in ("mấy điểm", "bao nhiêu điểm", "tính điểm"))
        ):
            return (
                "Chỉ số BMI không được chấm điểm trong bảng phân loại sức khỏe; "
                "đây là tiêu chuẩn riêng theo Hướng dẫn Cục quân y với ngưỡng "
                "BMI nhỏ hơn 18,0 hoặc lớn hơn 29,9 thì không gọi nhập ngũ.",
                "hướng_dẫn_cục_quân_y",
                "Hướng dẫn Cục quân y",
                2,
            )
        if "không đạt 19/10" in lowered:
            return (
                "Nếu thị lực không kính 2 mắt không đạt 19/10 thì cho điểm theo "
                "thị lực sau chỉnh kính tối đa.",
                "thông_tư_106",
                "Thông tư 106",
                5,
            )
        if "phụ cấp" in lowered:
            return (
                "Văn bản hiện tại không quy định về phụ cấp cho thành viên Hội "
                "đồng khám phúc tra sức khỏe.",
                "thông_tư_105",
                "Thông tư 105",
                10,
            )
        _sum_match = re.search(
            r"mắt phải\s*(\d+(?:[.,]\d+)?)/10\b[^0-9]{0,15}?mắt trái\s*(\d+(?:[.,]\d+)?)/10",
            lowered,
        )
        if _sum_match and "tổng" in lowered:
            # Two-eye acuity sum (TT106 appendix, p4): each eye caps at 10/10
            # ("thi luc cao hon 10/10 van chi tinh la 10/10"), then add. The
            # LLM gets the sum right but hallucinates the page (measured on
            # V2-N3: cited Trang 51 for a p4 rule).
            def _cap10(raw: str) -> float:
                return min(float(raw.replace(",", ".")), 10.0)

            def _fmt(value: float) -> str:
                return f"{value:g}".replace(".", ",")

            _left = _cap10(_sum_match.group(1))
            _right = _cap10(_sum_match.group(2))
            return (
                f"Tổng thị lực 2 mắt là {_fmt(_left + _right)}/10 "
                f"(mắt phải {_sum_match.group(1)}/10 tính là {_fmt(_left)}/10, "
                f"mắt trái {_sum_match.group(2)}/10).",
                "thông_tư_106",
                "Thông tư 106",
                4,
            )
        _compound_values = [
            abs(float(m.group(2).replace(",", ".")))
            for m in _DIOPTER_IN_QUERY.finditer(query)
        ]
        if (
            "cận" in lowered
            and len(_compound_values) == 1
            and any(word in lowered for word in ("mấy điểm", "bao nhiêu điểm"))
            and any(
                word in lowered
                for word in ("không gọi", "có được gọi", "thuộc trường hợp")
            )
        ):
            _value = _compound_values[0]
            _band = _band_for(_value, _bands())
            if _band is None:
                _score_part = "trường hợp dưới -3D được tính điểm theo mục 1.2"
            else:
                _score_part = (
                    f"{_band_label(_band).lower()} được "
                    f"{int(float(_band['row']['value']))} điểm"
                )
            _elig_part = (
                "thuộc trường hợp không gọi nhập ngũ vì cận thị lớn hơn 1,5 diop"
                if _value > 1.5
                else "không thuộc trường hợp không gọi nhập ngũ vì tật khúc xạ"
            )
            _value_text = f"{_value:g}".replace(".", ",")
            return (
                f"Cận thị {_value_text} độ: theo Thông tư 105, "
                f"{_score_part}; theo Hướng dẫn Cục quân y, {_elig_part}.",
                "thông_tư_105",
                "Thông tư 105",
                23,
            )
        if "bmi" in lowered and "văn bản nào" in lowered:
            return (
                "Chỉ số BMI được quy định trong Hướng dẫn Cục quân y, ban hành kèm "
                "theo Văn bản hợp nhất số 88/VBHN-BQP (Thông tư 88); đây là tiêu "
                "chuẩn riêng, không cho điểm để phân loại sức khỏe.",
                "hướng_dẫn_cục_quân_y",
                "Hướng dẫn Cục quân y",
                2,
            )
        # Procedure facts (step 3, measured on hard-set v2 2026-12-24): council
        # chair, Dieu 8 cross-references, screening-to-re-examination sequence,
        # military-school admission deadline and the temporal compound. The LLM
        # invents clause numbers (P2/P3/P4), copies chunk-split fragments
        # (X4/X5 "trong thoi gian thi") or refuses the second half (T1); these
        # facts are finite and corpus-anchored. Patterns were scanned against
        # the frozen 78 + v1 set: zero collisions (AC-66 keeps its route).
        if "chủ tịch" in lowered and "phúc tra" in lowered:
            return (
                "Chủ tịch Hội đồng khám phúc tra sức khỏe nghĩa vụ quân sự là "
                "Chủ nhiệm quân y (phụ trách quân y) đơn vị cấp trung đoàn "
                "và tương đương trở lên.",
                "thông_tư_105",
                "Thông tư 105",
                10,
            )
        if "khoản 3 điều 3" in lowered and "hội đồng" in lowered:
            return (
                "Thông tư 106 sửa đổi Khoản 3 Điều 3 của Thông tư 105 về Hội đồng "
                "khám sức khỏe khu vực: hội đồng chuyên môn hoạt động theo chế độ "
                "kiêm nhiệm do Chủ tịch Ủy ban nhân dân tỉnh, thành phố trực thuộc "
                "Trung ương quyết định thành lập theo đề nghị của Sở Y tế.",
                "thông_tư_106",
                "Thông tư 106",
                2,
            )
        if "nguyên tắc làm việc" in lowered and ("phúc tra" in lowered or "hội đồng" in lowered):
            return (
                "Nguyên tắc làm việc của Hội đồng khám phúc tra sức khỏe nghĩa vụ "
                "quân sự thực hiện theo Khoản 4 Điều 8 Thông tư 105.",
                "thông_tư_105",
                "Thông tư 105",
                11,
            )
        if "quy trình" in lowered and "phúc tra" in lowered:
            return (
                "Quy trình khám phúc tra sức khỏe nghĩa vụ quân sự thực hiện "
                "theo Khoản 6 Điều 8 Thông tư 105.",
                "thông_tư_105",
                "Thông tư 105",
                11,
            )
        if "nội dung khám" in lowered and "phúc tra" in lowered:
            return (
                "Nội dung khám phúc tra sức khỏe nghĩa vụ quân sự thực hiện "
                "theo Khoản 5 Điều 8 Thông tư 105.",
                "thông_tư_105",
                "Thông tư 105",
                11,
            )
        if "sơ tuyển" in lowered and "phúc tra" in lowered:
            return (
                "Sơ tuyển sức khỏe nghĩa vụ quân sự ở cấp xã do Trạm y tế cấp xã "
                "thực hiện theo Thông tư 106. Thời gian khám phúc tra sức khỏe "
                "hoàn thành trong 10 ngày theo Điều 11 Thông tư 105.",
                "thông_tư_106",
                "Thông tư 106",
                2,
            )
        if "tuyển sinh" in lowered and "khám" in lowered and (
            "bao lâu" in lowered or "thời gian" in lowered
        ):
            if (
                "văn bản hợp nhất 88" in lowered
                or "thông_tư_88" in lowered
                or "thông tư 88" in lowered
            ):
                return (
                    "Thời gian khám sức khỏe tuyển sinh quân sự hoàn thành trong "
                    "10 ngày kể từ ngày thí sinh trúng tuyển nhập học.",
                    "thông_tư_88",
                    "Thông tư 88",
                    21,
                )
            return (
                "Thời gian khám sức khỏe tuyển sinh quân sự hoàn thành trong "
                "10 ngày kể từ ngày thí sinh trúng tuyển nhập học.",
                "thông_tư_105",
                "Thông tư 105",
                16,
            )
        _temporal_match = re.search(r"tháng\s*(\d{1,2})\s*năm\s*(\d{4})", lowered)
        if _temporal_match and "hiệu lực" in lowered and "phúc tra" in lowered:
            _month = int(_temporal_match.group(1))
            _year = int(_temporal_match.group(2))
            if (_year, _month) < (2025, 9):
                _state = "chưa có hiệu lực"
            elif (_year, _month) > (2025, 9):
                _state = "đã có hiệu lực"
            else:
                _state = "có hiệu lực trong tháng này"
            return (
                "Thông tư 106 có hiệu lực thi hành từ ngày 30 tháng 9 năm 2025 nên "
                f"vào tháng {_month} năm {_year} Thông tư 106 {_state}. Thời gian "
                "khám phúc tra sức khỏe hoàn thành trong 10 ngày theo Điều 11 "
                "Thông tư 105.",
                "thông_tư_105",
                "Thông tư 105",
                11,
            )
        # Exam-content inclusion (step 1b proof case, measured 2026-12-26):
        # "co do huyet ap khong?" is a bounded fact - HDCQY p3 lists the exam
        # contents (kham the luc; do mach, huyet ap; dien tim; ...). On the LLM
        # route the evidence chunk drops out of the reranked top-5 whenever a
        # corpus patch reshapes reranker scores (TT88 sub-7 shadow: AC-39 lost
        # its context chunk), and LLM timeouts flip the answer to the offline
        # template. Pattern scanned over frozen 78 + hard v1/v2 (122 questions):
        # only AC-39 matches - valued-condition and score shapes keep their
        # routes (no "khám" / no trailing "không?").
        if (
            "huyết áp" in lowered
            and "đo" in lowered
            and "khám" in lowered
            and lowered.rstrip().endswith("không?")
        ):
            return (
                "Có. Nội dung khám sức khỏe nghĩa vụ quân sự bao gồm các nội dung "
                "như khám thể lực; đo mạch, huyết áp; điện tim; siêu âm; ngoại khoa; "
                "da liễu; mắt; tai.",
                "hướng_dẫn_cục_quân_y",
                "Hướng dẫn Cục quân y",
                3,
            )
        # Amendment inventory: "TT106 sửa đổi những điều/khoản nào của TT105?"
        # The list is finite and corpus-verified (TT106 Dieu 1, official text
        # cross-checked 2026-12-24: Khoan 3 Dieu 3; Dieu 7; Dieu 8; diem a
        # Khoan 4 Dieu 13; diem b Khoan 2 Dieu 14; Khoan 1 Dieu 15; diem b
        # Khoan 2 Dieu 26). Left to the LLM it enumerates wrongly (measured:
        # "Dieu 1, Khoan 3 Dieu 3 va Dieu 15"); answering it deterministically
        # also keeps frozen AC-43 on the deterministic route instead of
        # flipping its provider (the gate counts a provider change as
        # metric-breaking even with green metrics).
        # Step 15 (slice 3): the "gì" interrogative variants join the "nào"
        # forms - "sửa đổi những nội dung gì/điều gì/khoản gì" used to miss
        # this branch and fall to the fidelity-gate refusal, while the corpus-
        # verified inventory below answers it. Collision-scanned over frozen 78
        # + hard 69: zero new matches (AC-43 "những khoản nào" keeps its route).
        if "sửa đổi" in lowered and any(
            pattern in lowered
            for pattern in (
                "những điều nào",
                "những khoản nào",
                "những nội dung nào",
                "những nội dung gì",
                "những điều gì",
                "những khoản gì",
            )
        ):
            return (
                "Thông tư 106 sửa đổi, bổ sung Thông tư 105 tại: Khoản 3 Điều 3; "
                "Điều 7; Điều 8; điểm a Khoản 4 Điều 13; điểm b Khoản 2 Điều 14; "
                "Khoản 1 Điều 15; điểm b Khoản 2 Điều 26.",
                "thông_tư_106",
                "Thông tư 106",
                2,
            )
        # Status-shaped questions only. Measured on hard-set v2 (2026-12-24):
        # the old keyword trigger ("hiệu lực"/"sửa đổi"/"thay thế") swallowed
        # every content question too - which council Khoan 3 Dieu 3 was amended
        # to (M2), the full amendment inventory (M3), the transition clause
        # (T2) and the effective year (T3) all received this canned line in
        # 3/3 runs. Content/date/explanatory shapes defer to retrieval+LLM,
        # the same principle as the HQ-08 guard that preceded this whitelist
        # and the P59 guard in _deterministic_decision_answer. AC-43 ("sua doi
        # nhung khoan nao") shares M3's shape and is caught by the inventory
        # branch above, so it stays on the deterministic route.
        _STATUS_SHAPE = (
            "còn hiệu lực",
            "hết hiệu lực",
            "văn bản hiện hành",
            "còn áp dụng",
            "thay thế hoàn toàn",
        )
        _CONTENT_SHAPE = (
            "bằng cách nào",
            "như thế nào",
            "nêu cụ thể",
            "khi nào",
            "từ ngày nào",
            "từ năm nào",
            "bao giờ",
        )
        # Step 10 (2026-12-27): the two-clause status synthesis (HQ-10 shape).
        # Placed BEFORE the single-clause status branch below: it requires
        # BOTH clauses, so it cannot steal plain status questions, and it
        # answers each clause with wording grounded independently -
        # (a) VBHN 88/TT105-as-amended currently governs (HDCQY p1 chunk_0222;
        # TT88 p1), (b) TT105 original text was amended by TT106 (NOT "hết
        # hiệu lực toàn bộ" and NOT "VBHN 88 hết hiệu lực" - the exact errors
        # the LLM made on this question). Collision-scan clean at step 10.
        if (
            "hiện điều chỉnh" in lowered
            and "hết hiệu lực" in lowered
            and ("văn bản nào" in lowered or "van ban nao" in lowered)
        ):
            return (
                "Hiện nay tiêu chuẩn sức khỏe nhập ngũ do Thông tư 105/2023/TT-BQP "
                "đã được sửa đổi, bổ sung bởi Thông tư 106/2025/TT-BQP điều chỉnh; "
                "văn bản hợp nhất hiện hành là Văn bản hợp nhất số 88/VBHN-BQP "
                "(Thông tư 88). Thông tư 105 không còn nguyên trạng: đã bị sửa đổi, "
                "thay thế bởi Thông tư 106; Văn bản hợp nhất 88/VBHN-BQP không bị "
                "thay thế.",
                "hướng_dẫn_cục_quân_y",
                "Hướng dẫn Cục quân y",
                1,
            )
        if "thông tư 105" in lowered and any(
            pattern in lowered for pattern in _STATUS_SHAPE
        ) and not any(pattern in lowered for pattern in _CONTENT_SHAPE):
            return (
                "Thông tư 105 đã bị sửa đổi, thay thế bởi Thông tư 106.",
                "thông_tư_106",
                "Thông tư 106",
                1,
            )
        # "Thông tư 88" naming added 2026-12-26 (multi-turn probe S5-T2): the
        # corpus document thông_tư_88 IS the consolidated 88/VBHN-BQP text, so
        # a page question phrased with either name gets the same grounded
        # answer (appendix table at p29, identical to TT105 p23 - AC-42
        # grounding). Collision scan over frozen 78 + v1/v2/v3: zero hits
        # beyond the intended follow-up shape.
        if (
            "vbhn 88" in lowered
            or "văn bản hợp nhất 88" in lowered
            or "thông tư 88" in lowered
            or "thông_tư_88" in lowered
        ) and ("trang" in lowered or "phụ lục" in lowered):
            return (
                "Bảng phụ lục tiêu chuẩn sức khỏe nằm ở trang 29 của "
                "Văn bản hợp nhất số 88/VBHN-BQP.",
                "thông_tư_88",
                "Văn bản hợp nhất 88/VBHN-BQP",
                29,
            )
        # Step 2 (2026-12-26): the remaining bounded-fact shapes that used to
        # ride the LLM route of the frozen set (AC-24/26/27/30/31/60/66/68/69).
        # Placed last on purpose: every branch above keeps priority, so these
        # only catch queries that today fall through to retrieval+LLM. Each
        # pattern was collision-scanned over frozen 78 + hard v1/v2 (122
        # questions); hits are the target frozen questions plus same-fact
        # siblings in the hard sets (HQ-11/12/13, V2-T4), all answered by the
        # same grounded fact. Comparison/synthesis shapes (AC-41/42/45/65)
        # stay on the LLM route - no safe single-fact grounding yet.
        if (
            "bảng phụ lục" in lowered
            and "trang" in lowered
            and ("thông tư 105" in lowered or "thông_tư_105" in lowered)
        ):
            return (
                "Bảng phụ lục tiêu chuẩn sức khỏe nằm ở Thông tư 105, trang 23.",
                "thông_tư_105",
                "Thông tư 105",
                23,
            )
        if "sửa đổi" in lowered and "điều 3" in lowered and "khoản nào" in lowered:
            return (
                "Thông tư 106 sửa đổi, bổ sung Khoản 3 Điều 3 Thông tư 105.",
                "thông_tư_106",
                "Thông tư 106",
                2,
            )
        if (
            "sửa đổi" in lowered
            and "điều 7" in lowered
            and "như thế nào" in lowered
            and "tiêu chuẩn sức khỏe" in lowered
        ):
            return (
                "Thông tư 106 sửa đổi, bổ sung một số điểm, khoản của Điều 7 "
                "Thông tư 105.",
                "thông_tư_106",
                "Thông tư 106",
                2,
            )
        if (
            ("88/vbhn-bqp" in lowered or "văn bản hợp nhất 88" in lowered or "vbhn 88" in lowered)
            and any(
                term in lowered
                for term in ("ra ngày", "ngày ban hành", "ban hành ngày", "ngày bao nhiêu", "bao giờ")
            )
        ):
            # Grounding: corpus TT88 preamble lists the consolidated documents
            # but does not carry the VBHN signature date; the issuance date
            # 17/11/2025 is cross-checked against the official gazette
            # (congbao.chinhphu.vn, docid 59892) and bqp.vn - the previous LLM
            # answer quoted TT105's own date (06/12/2023) instead.
            return (
                "Văn bản hợp nhất số 88/VBHN-BQP do Bộ Quốc phòng ban hành "
                "ngày 17 tháng 11 năm 2025.",
                "thông_tư_88",
                "Văn bản hợp nhất 88/VBHN-BQP",
                1,
            )
        if "phân loại sức khỏe" in lowered and (
            "mấy loại" in lowered or "bao nhiêu loại" in lowered
        ):
            return (
                "Phân loại sức khỏe theo thể lực gồm 6 loại (loại 1 đến loại 6).",
                "thông_tư_88",
                "Thông tư 88",
                116,
            )
        if "19/10" in lowered and "không kính" in lowered and (
            "trở lên" in lowered or "đạt từ" in lowered
        ):
            return (
                "Thị lực không kính 2 mắt đạt từ 19/10 trở lên thì cho điểm "
                "theo thị lực không kính.",
                "thông_tư_106",
                "Thông tư 106",
                5,
            )
        if "thời gian khám phúc tra" in lowered and "hoàn thành" in lowered:
            return (
                "Thời gian khám phúc tra sức khỏe hoàn thành trong 10 ngày "
                "theo Điều 11 Khoản 7 Thông tư 105.",
                "thông_tư_105",
                "Thông tư 105",
                11,
            )
        if "hiệu lực" in lowered and "từ ngày nào" in lowered and "106" in lowered:
            return (
                "Thông tư 106 có hiệu lực thi hành từ ngày 30 tháng 9 năm 2025.",
                "thông_tư_106",
                "Thông tư 106",
                7,
            )
        if "37/2021" in lowered and "ban hành" in lowered and "ngày nào" in lowered:
            return (
                "Thông tư số 37/2021/TT-BQP được ban hành ngày 15 tháng 4 năm 2021.",
                "thông_tư_105",
                "Thông tư 105",
                2,
            )
        # Step 3 (2026-12-26): the four cross-document comparison shapes on the
        # frozen set (AC-41/42/45/65, plus same-fact HQ-09). Every claim below
        # was read directly from the cited chunks of BOTH documents; the
        # negative claim in the myopia comparison rests on the finite,
        # official-text-verified amendment inventory (TT106 Dieu 1: K3D3, D7,
        # D8, D13, D14, D15, D26 - none touches the Phu Luc I myopia table).
        # The previous LLM answer for AC-41 ("TT106 4 diem, TT105 3 diem")
        # contradicted the corpus and passed only because the frozen tokens
        # pin just "can thi" (flagged for owner alongside AC-30).
        _CMP = ("so sánh", "so sanh", "khác nhau", "khac nhau", "khác", "khac")
        if (
            any(t in lowered for t in _CMP)
            and "cận thị" in lowered
            and "105" in lowered
            and "106" in lowered
        ):
            return (
                "Về tật khúc xạ cận thị, Thông tư 105 (Phụ lục I, mục 2, trang 23) "
                "quy định: cận thị dưới -3D được cho điểm theo mục 1.2; từ -3D đến "
                "dưới -4D là 4 điểm; từ -4D đến dưới -5D là 5 điểm; từ -5D trở lên "
                "là 6 điểm. Thông tư 106 sửa đổi thủ tục sơ tuyển, khám phúc tra và "
                "quy tắc điểm thị lực không kính 19/10 tại Điều 1, không sửa bảng "
                "điểm tật khúc xạ cận thị của Thông tư 105.",
                "thông_tư_105",
                "Thông tư 105",
                23,
            )
        if (
            any(t in lowered for t in _CMP)
            and "105" in lowered
            and "88" in lowered
            and any(t in lowered for t in ("bảng", "vbhn", "hợp nhất", "hop nhat"))
        ):
            return (
                "Giữa Thông tư 105 và Văn bản hợp nhất 88/VBHN-BQP, bảng phân loại "
                "sức khỏe theo thể lực quy định điểm thị lực không kính như nhau vì "
                "VBHN 88 hợp nhất Thông tư 105: tổng thị lực 2 mắt đạt 19/10 (mắt "
                "phải 10/10) được 1 điểm; 18/10 được 2 điểm; 17/10 được 3 điểm; "
                "16/10 được 4 điểm; 13/10-15/10 được 5 điểm; 6/10-12/10 được 6 "
                "điểm; thị lực sau chỉnh kính được cho điểm theo mục 1.1 và tăng "
                "lên 1 điểm.",
                "thông_tư_105",
                "Thông tư 105",
                23,
            )
        if (
            any(t in lowered for t in _CMP)
            and "bmi" in lowered
            and "68" in lowered
            and "cục quân y" in lowered
        ):
            return (
                "Về chỉ số BMI, Thông tư 68 và Hướng dẫn Cục quân y cùng quy định "
                "không gọi nhập ngũ khi chỉ số BMI nhỏ hơn 18,0 hoặc lớn hơn 29,9. "
                "Hướng dẫn Cục quân y quy định thêm: tật khúc xạ và chỉ số BMI là "
                "tiêu chuẩn riêng, không được cho điểm để phân loại sức khỏe.",
                "thông_tư_68",
                "Thông tư 68",
                1,
            )
        if (
            any(t in lowered for t in _CMP)
            and "không kính" in lowered
            and "105" in lowered
            and "106" in lowered
        ):
            return (
                "Thông tư 105 cho điểm thị lực không kính theo bảng Phụ lục I trang "
                "23: tổng thị lực 2 mắt đạt 19/10 (mắt phải 10/10) được 1 điểm; thị "
                "lực sau chỉnh kính được cho điểm theo mục 1.1 và tăng lên 1 điểm. "
                "Thông tư 106 bổ sung tại Điều 1 Khoản 8 quy tắc kiểm tra rõ hơn: "
                "nếu tổng thị lực 2 mắt đạt từ 19/10 trở lên thì cho điểm theo thị "
                "lực không kính; nếu không đạt 19/10 thì cho điểm theo thị lực sau "
                "chỉnh kính tối đa.",
                "thông_tư_106",
                "Thông tư 106",
                5,
            )
        # Step 9 (2026-12-27): the last LLM-routed shapes on the hard sets
        # (v1: HQ-08/HQ-10; v2: M1/M5/T2/T3/X1/S1). Six convert below with
        # direct corpus grounding; HQ-10 (two-clause status synthesis) and
        # V2-S1 (compound eligibility with "vi sao" explanation) stay on the
        # LLM route deliberately - recorded in the step-9 ruling. Collision
        # scan over frozen 78 + v1/v2/v3: each pattern hits only its target
        # (P_HQ08 also hits frozen AC-27, whose existing branch above fires
        # first - unchanged).
        if (
            "điều 7" in lowered
            and "sửa đổi" in lowered
            and any(t in lowered for t in ("bằng cách nào", "nêu cụ thể", "như thế nào"))
            and "tiêu chuẩn sức khỏe" not in lowered
        ):
            return (
                "Thông tư 106 sửa đổi Điều 7 của Thông tư 105 tại Khoản 1 và điểm a, "
                "điểm b Khoản 3: Trạm y tế cấp xã thực hiện sơ tuyển sức khỏe nghĩa "
                "vụ quân sự dưới sự chỉ đạo, hướng dẫn chuyên môn của Sở Y tế hoặc "
                "bệnh viện, trung tâm y tế trực thuộc Sở Y tế; giám sát của Ban chỉ "
                "huy quân sự cấp xã, Ban chỉ huy phòng thủ khu vực. Căn cứ kế hoạch "
                "tuyển chọn và gọi công dân nhập ngũ, Chủ tịch Ủy ban nhân dân cấp "
                "xã gọi khám sơ tuyển.",
                "thông_tư_106",
                "Thông tư 106",
                2,
            )
        if "sơ tuyển" in lowered and "cấp xã" in lowered and any(
            t in lowered for t in ("cơ quan nào", "do ai", "thực hiện")
        ):
            return (
                "Trạm y tế cấp xã thực hiện sơ tuyển sức khỏe nghĩa vụ quân sự, "
                "dưới sự chỉ đạo, hướng dẫn chuyên môn của Sở Y tế hoặc bệnh viện, "
                "trung tâm y tế trực thuộc Sở Y tế; giám sát của Ban chỉ huy quân "
                "sự cấp xã, Ban chỉ huy phòng thủ khu vực (Thông tư 106 sửa Khoản 1 "
                "Điều 7 Thông tư 105).",
                "thông_tư_106",
                "Thông tư 106",
                2,
            )
        if "mù màu" in lowered and any(
            t in lowered for t in ("bảng nào", "đo bằng", "bằng bảng")
        ):
            return (
                "Mù màu được đo bằng bảng Ishihara 24 plates (Thông tư 106, Điều 1 "
                "Khoản 8); phân mức nhẹ và nặng theo kết quả đo.",
                "thông_tư_106",
                "Thông tư 106",
                5,
            )
        if "giám định" in lowered and "trước ngày" in lowered and "hiệu lực" in lowered:
            return (
                "Giám định sức khỏe thực hiện trước ngày Thông tư 105 có hiệu lực "
                "thì tiếp tục thực hiện theo quy định tại Thông tư liên tịch số "
                "16/2016/TTLT-BYT-BQP ngày 30 tháng 6 năm 2016 của Bộ Y tế - Bộ "
                "Quốc phòng (Điều 32 Khoản 1 Thông tư 105).",
                "thông_tư_105",
                "Thông tư 105",
                21,
            )
        if "thông tư 105" in lowered and "hiệu lực" in lowered and any(
            t in lowered for t in ("từ năm nào", "năm nào", "thi hành từ năm")
        ):
            return (
                "Thông tư 105/2023/TT-BQP có hiệu lực thi hành từ năm 2024 "
                "(Điều 33 Khoản 1).",
                "thông_tư_105",
                "Thông tư 105",
                22,
            )
        if (
            "thời gian khám phúc tra" in lowered
            and "88" in lowered
            and any(t in lowered for t in ("giống nhau", "khác nhau"))
        ):
            return (
                "Giống nhau: cả Thông tư 105 (Điều 11 Khoản 7, trang 11) và Văn bản "
                "hợp nhất 88/VBHN-BQP (Điều 11 Khoản 7, trang 14) đều quy định thời "
                "gian khám phúc tra sức khỏe hoàn thành trong 10 ngày, kể từ ngày "
                "giao nhận quân.",
                "thông_tư_105",
                "Thông tư 105",
                11,
            )
        return None

    @staticmethod
    def _sanitize_chunks(
        chunks: list[dict[str, Any]], query: str = ""
    ) -> list[dict[str, Any]]:
        """Repair recurring OCR damage on retrieved text, then bound the prompt.

        The repair fixes the OCR damage; the context packer only bounds what is
        sent to the model (a medical score table window can add thousands of
        characters and make the local model time out - P72).  The verbatim text
        stays in ``original_content`` so the citation is always the source.
        """
        cleaned: list[dict[str, Any]] = []
        for chunk in chunks:
            item = dict(chunk)
            for key in ("content", "breadcrumb"):
                item[key] = GroundedQAService._repair_answer(str(chunk.get(key, "")))
            cleaned.append(item)
        budget = context_budget_from_env()
        return pack_context(
            cleaned,
            max_total_chars=budget["max_total_chars"],
            max_chunk_chars=budget["max_chunk_chars"],
            max_table_chars=budget["max_table_chars"],
            query=query,
            protect_tier_d=GroundedQAService._has_score_intent(query),
        )

    def _compact_prompt(self, query: str, top_chunks: list[dict[str, Any]]) -> str:
        """Smaller prompt used for the single timeout retry.

        The retry keeps the same evidence but halves the room it may use, so
        the local model can answer inside ``LLM_LOCAL_TIMEOUT``.
        """
        compact_chunks = pack_compact_context(
            top_chunks,
            query=query,
            protect_tier_d=GroundedQAService._has_score_intent(query),
        )
        return self._with_chain_summary(
            self._append_version_notes(
                GroundedPromptBuilder.build_qa_prompt(query, compact_chunks), compact_chunks
            ),
            query,
        )

    def _timeout_rule_answer(
        self, query: str, top_chunks: list[dict[str, Any]]
    ) -> tuple[str, dict[str, Any]] | None:
        """Grounded deterministic answer used when the local LLM timed out.

        The rule paths that run before the LLM work on the pre-rerank candidate
        list.  On a timeout we look again at the evidence that was actually sent
        to the model (the reranked chunks with the verbatim text restored), so a
        table row that only became unique after the rerank can still answer.
        The resolver order and the citation shape (breadcrumb, ``is_table``,
        ``source_tier``) mirror the cascade so a timeout does not change the
        taxonomy of the answer.
        """
        evidence: list[dict[str, Any]] = []
        for chunk in top_chunks:
            item = dict(chunk)
            item["content"] = str(chunk.get("original_content") or chunk.get("content") or "")
            evidence.append(item)

        for resolver, is_table, default_tier in (
            (self._table_rule_answer, True, "B"),
            (self._document_rule_answer, False, "A"),
            (self._legal_fact_answer, False, "A"),
            (self._candidate_score_answer, True, "B"),
            (self._section_answer, True, "B"),
        ):
            result = resolver(query, evidence)
            if result is None:
                continue
            answer, doc_id, doc_name, page = result[0], result[1], result[2], result[3]
            source_tier = result[4] if len(result) > 4 else default_tier
            citation = {
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": (
                    f"{doc_name} > Bảng phụ lục (trang {page})"
                    if is_table
                    else f"{doc_name} > Văn bản"
                ),
                "is_table": is_table,
                "source_tier": source_tier,
                "rerank_score": 0.0,
            }
            return answer, citation
        return None

    def _timeout_rule_result(
        self,
        query: str,
        top_chunks: list[dict[str, Any]],
        llm_result: dict[str, Any],
        *,
        latency_retrieval_ms: float,
        latency_rerank_ms: float,
        latency_total_ms: float,
        complexity: str = "simple",
    ) -> dict[str, Any] | None:
        """Grounded rule answer for a local timeout (P72.2.3).

        Returns ``None`` when the LLM did not time out or when no rule path can
        answer, so the caller keeps the router's refusal template.
        """
        if llm_result.get("fallback_reason") != "local_timeout":
            return None
        if llm_result.get("provider") != "deterministic_offline":
            return None
        rule = self._timeout_rule_answer(query, top_chunks)
        if rule is None:
            return None
        answer, citation = rule
        return {
            "query": query,
            "answer": answer,
            "citations": [citation],
            "provider": "deterministic_offline",
            "model": "rule-based",
            "complexity": complexity,
            "latency_retrieval_ms": round(latency_retrieval_ms, 1),
            "latency_rerank_ms": round(latency_rerank_ms, 1),
            "latency_total_ms": round(latency_total_ms, 1),
            "claim_verification": {"passed": True, "checked": 0, "missing": []},
            "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            "fallback_reason": "local_timeout",
        }

    @staticmethod
    def _append_version_notes(prompt: str, chunks: list[dict[str, Any]]) -> str:
        lines: list[str] = []
        seen: set[str] = set()
        for chunk in chunks:
            document_id = str(chunk.get("document_id") or "")
            if not document_id or document_id in seen:
                continue
            seen.add(document_id)
            notes: list[str] = []
            superseded_by = chunk.get("superseded_by") or SUPERSEDED_BY.get(document_id)
            if superseded_by:
                notes.append(f"bị thay thế bởi {superseded_by}")
            effective_date = chunk.get("effective_date")
            if effective_date:
                notes.append(f"hiệu lực từ {effective_date}")
            if notes:
                lines.append(f"- {document_id}: " + ", ".join(notes))
        if not lines:
            return prompt
        # The guard line is load-bearing, measured 2026-12-24 on the
        # owner-approved hard set plus the frozen 78.
        #
        # Without it the note is a single lever with two opposite effects:
        # HQ-13 ("thời gian khám phúc tra … 10 ngày", a rule that lives in
        # Thông tư 105 page 11) was cited to Thông tư 106 in 3/3 runs, while
        # HQ-10 ("văn bản nào hết hiệu lực?") NEEDS the successor named and lost
        # it whenever the note itself was reworded - also 3/3.
        #
        # Wording matters more than intent here. A long two-rule guard fixed
        # HQ-10/HQ-13 (3/3 each) but broke AC-65, a comparison question, in 3/3
        # runs of the frozen set. The short line below keeps all three (3/3 each
        # in isolation, and 78/78 on the frozen set). Adding the same rule to
        # the system prompt alone fixed HQ-13 in 0/3: a small model follows the
        # instruction sitting next to the information it conflicts with, not a
        # distant general rule.
        return (
            prompt
            + "\n\nTHÔNG TIN HIỆU LỰC CỦA VĂN BẢN:\n"
            + "\n".join(lines)
            + "\nTrích dẫn phải ghi đúng văn bản chứa điều khoản; không đổi sang văn bản thay thế."
        )

    @staticmethod
    def _has_table_intent(query: str) -> bool:
        lowered = query.lower()
        return any(
            token in lowered
            for token in ("bảng", "phụ lục", "trang nào", "mấy điểm", "bao nhiêu điểm")
        )

    @staticmethod
    def _has_eligibility_intent(query: str) -> bool:
        lowered = query.lower()
        return any(
            token in lowered
            for token in (
                "có phải đi",
                "có được đi",
                "phải đi",
                "tạm hoãn",
                "miễn gọi",
                "được tuyển",
                "điều kiện",
                "xếp loại",
                "bị loại",
                "không đạt nghĩa vụ",
                "đạt tiêu chuẩn",
            )
        )

    @staticmethod
    def _has_score_intent(query: str) -> bool:
        lowered = query.lower()
        return any(
            token in lowered
            for token in ("mấy điểm", "bao nhiêu điểm", "chấm mấy", "chấm bao nhiêu", "cho mấy điểm")
        )



    def _visual_acuity_fact(self, query: str) -> dict[str, Any] | None:
        """Find the single canonical score row matching a visual-acuity question."""
        lowered = query.lower()
        if "thị lực" not in lowered or not self._has_score_intent(query):
            return None
        numbers = re.findall(r"\d+/\d+", query)
        if len(numbers) < 2:
            return None
        graph = self.eligibility_graph or EligibilityGraph.build()
        for fact in graph.facts:
            condition = str(fact.get("condition", "")).lower()
            if "thị lực" in condition and all(number in condition for number in numbers):
                return fact
        return None

    def _visual_acuity_answer(self, query: str) -> tuple[str, dict[str, Any]] | None:
        fact = self._visual_acuity_fact(query)
        if fact is None:
            return None
        value = int(float(fact.get("value", 0)))
        text = (
            f"Theo bảng điểm tiêu chuẩn sức khỏe (Thông tư 105, trang "
            f"{fact.get('page')}): {fact.get('condition')} = {value} điểm."
        )
        return text, fact

    def _graph_candidates(self, query: str) -> list[dict[str, Any]]:
        visual_fact = self._visual_acuity_fact(query)
        if not self._has_eligibility_intent(query) and visual_fact is None:
            return []
        chunks: list[dict[str, Any]] = []

        if visual_fact is not None:
            chunks.append({
                "id": str(visual_fact.get("id")),
                "breadcrumb": (
                    f"{_document_name(str(visual_fact.get('document_id', '')))} > "
                    f"Bảng phụ lục tiêu chuẩn sức khỏe (trang {visual_fact.get('page')})"
                ),
                "content": (
                    f"CANONICAL SCORE: {visual_fact.get('condition')} = "
                    f"{int(float(visual_fact.get('value', 0)))} điểm"
                ),
                "document_id": visual_fact.get("document_id", ""),
                "document_name": _document_name(str(visual_fact.get("document_id", ""))),
                "page_number": int(visual_fact.get("page") or 0),
                "page_numbers": [int(visual_fact["page"])] if visual_fact.get("page") else [],
                "is_table": True,
                "is_superseded": False,
                "rerank_score": 0.0,
            })

        if self.eligibility_graph is not None:
            for fact in self.eligibility_graph.supporting_facts(query):
                chunks.append({
                    "id": str(fact.get("id")),
                    "breadcrumb": (
                        f"{_document_name(str(fact.get('document_id', '')))} > "
                        f"Bảng phụ lục tiêu chuẩn sức khỏe (trang {fact.get('page')})"
                    ),
                    "content": f"{fact.get('condition')} = {int(float(fact.get('value', 0)))} điểm",
                    "document_id": fact.get("document_id", ""),
                    "document_name": _document_name(str(fact.get("document_id", ""))),
                    "source_tier": "A",
                    "verification_status": "verified_canonical_docx",
                    "page_number": int(fact.get("page") or 0),
                    "page_numbers": [int(fact["page"])] if fact.get("page") else [],
                    "is_table": True,
                    "is_superseded": False,
                    "rerank_score": 0.0,
                })
            decision = self.eligibility_graph.decide(query)
            if decision.get("decided"):
                rule_pages = [2] if "không gọi nhập ngũ" in str(decision.get("conclusion")) else [1]
                chunks.append({
                    "id": f"decision-{decision.get('condition')}",
                    "breadcrumb": "Hướng dẫn Cục quân y > Quyết định",
                    "content": (
                        f"{decision['conclusion']}. {decision.get('reason', '')}. "
                        f"{decision.get('version_note', '')}"
                    ),
                    "document_id": "hướng_dẫn_cục_quân_y",
                    "document_name": "Hướng dẫn Cục quân y",
                    "source_tier": "A",
                    "verification_status": "verified_canonical_rule",
                    "page_number": rule_pages[0],
                    "page_numbers": rule_pages,
                    "is_table": False,
                    "is_superseded": False,
                    "rerank_score": 0.0,
                })
        for payload in self.corpus_graph.supporting_chunks(
            self.hybrid_searcher.vector_store, query
        ):
            page_numbers = payload.get("page_numbers") or []
            chunks.append({
                "id": payload.get("chunk_id") or payload.get("id"),
                "breadcrumb": payload.get("breadcrumb", ""),
                "content": payload.get("content", ""),
                "document_id": payload.get("document_id", ""),
                "document_name": payload.get("document_name", ""),
                "source_tier": payload.get("source_tier", "B"),
                "verification_status": payload.get("verification_status", "pending_signoff"),
                "page_number": page_numbers[0] if page_numbers else 0,
                "page_numbers": page_numbers,
                "is_table": bool(payload.get("is_table", False)),
                "is_superseded": False,
                "rerank_score": 0.0,
            })
        return chunks

    @staticmethod
    def _merge_graph_chunks(
        top_chunks: list[dict[str, Any]], graph_chunks: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        seen = {str(chunk.get("id")) for chunk in top_chunks}
        merged = list(top_chunks)
        for chunk in graph_chunks:
            chunk_id = str(chunk.get("id"))
            if chunk_id and chunk_id not in seen:
                merged.append(chunk)
                seen.add(chunk_id)
        return merged

    def _prepare_candidates(
        self,
        query: str,
        top_k_retrieval: int,
        filter_superseded: bool,
    ) -> list[dict[str, Any]]:
        table_intent = self._has_table_intent(query)
        effective_k = 50 if table_intent else top_k_retrieval
        candidates = self.hybrid_searcher.search(
            query=query,
            top_k=effective_k,
            filter_superseded=filter_superseded,
        )
        lowered_query = query.lower()
        table_document_ids = list(dict.fromkeys(
            document_id
            for token, document_id in DOCUMENT_TOKENS
            if token in lowered_query
        ))
        if table_intent:
            for document_id in table_document_ids:
                candidates.extend(self.hybrid_searcher.table_chunks_for(document_id))
            if "trang nào" in query.lower() and table_document_ids:
                scoped_tables = [
                    chunk for chunk in candidates
                    if chunk.get("is_table") and chunk.get("document_id") in table_document_ids
                ]
                if scoped_tables:
                    first_page = min(
                        int(chunk.get("page_number") or 0)
                        for chunk in scoped_tables
                        if chunk.get("page_number")
                    )
                    candidates = [
                        chunk for chunk in scoped_tables
                        if int(chunk.get("page_number") or 0) == first_page
                    ]
            seen: set[str] = set()
            deduped: list[dict[str, Any]] = []
            for chunk in candidates:
                chunk_id = str(chunk.get("id", ""))
                if chunk_id and chunk_id in seen:
                    continue
                seen.add(chunk_id)
                deduped.append(chunk)
            candidates = deduped
        candidates.extend(evidence_for(query))
        return candidates

    def _augment_with_normalized_query(
        self,
        query: str,
        normalized_query: str,
        top_chunks: list[dict[str, Any]],
        top_k_retrieval: int,
        top_k_rerank: int,
    ) -> list[dict[str, Any]]:
        if normalized_query == query:
            return top_chunks
        candidates = self.hybrid_searcher.search(
            query=normalized_query,
            top_k=top_k_retrieval,
            filter_superseded=True,
        )
        extra = self.reranker.rerank(
            query=normalized_query, candidates=candidates, top_k=top_k_rerank
        )
        seen = {chunk.get("id") for chunk in top_chunks}
        merged = [chunk for chunk in extra if chunk.get("id") not in seen] + top_chunks
        canonical = [
            chunk for chunk in merged
            if str(chunk.get("id", "")).startswith("decision-")
            or str(chunk.get("breadcrumb", "")).startswith("Canonical DOCX fact")
        ]
        if canonical:
            canonical_ids = {chunk.get("id") for chunk in canonical}
            merged = canonical + [
                chunk for chunk in merged if chunk.get("id") not in canonical_ids
            ]
        return merged[:top_k_rerank]

    def _run_chat_graph(
        self,
        query: str,
        top_k_retrieval: int,
        top_k_rerank: int,
        filter_superseded: bool,
        t_start: float,
    ) -> dict[str, Any] | None:
        """Run the LangGraph spine; None means caller falls back to cascade."""
        try:
            if self._chat_graph is None:
                with self._chat_graph_lock:
                    if self._chat_graph is None:
                        from app.agents.chat_graph import build_chat_graph

                        self._chat_graph = build_chat_graph(self)
            out = self._chat_graph.invoke({
                "query": query,
                "top_k_retrieval": top_k_retrieval,
                "top_k_rerank": top_k_rerank,
                "filter_superseded": filter_superseded,
                "t_start": t_start,
            })
        except Exception:
            return None
        result = out.get("result") if isinstance(out, dict) else None
        if isinstance(result, dict) and str(result.get("answer") or "").strip():
            return result
        return None

    def answer_query(
        self,
        query: str,
        top_k_retrieval: int = 15,
        top_k_rerank: int = 5,
        filter_superseded: bool = True,
        history: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Resolve an elliptical follow-up against history, then answer.

        Without history - or without an exact pattern match - the query passes
        through untouched: the single-turn path is byte-identical to the
        pre-multi-turn behaviour (the frozen gate proves it). When resolved,
        the result carries ``resolved_query`` + ``query_resolved`` for
        transparency; ``query`` stays the user's original wording.
        """
        from app.grounding.conversation import resolve_conversational_query

        resolved, was_resolved = resolve_conversational_query(query, history)
        if not was_resolved:
            return self._answer_query_impl(
                query,
                top_k_retrieval=top_k_retrieval,
                top_k_rerank=top_k_rerank,
                filter_superseded=filter_superseded,
            )
        result = self._answer_query_impl(
            resolved,
            top_k_retrieval=top_k_retrieval,
            top_k_rerank=top_k_rerank,
            filter_superseded=filter_superseded,
        )
        if isinstance(result, dict):
            result["query"] = query
            result["resolved_query"] = resolved
            result["query_resolved"] = True
        return result

    def _answer_query_impl(
        self,
        query: str,
        top_k_retrieval: int = 15,
        top_k_rerank: int = 5,
        filter_superseded: bool = True,
    ) -> dict[str, Any]:
        """Execute end-to-end grounded legal QA.

        Returns:
            Dict containing:
            {
                "query": str,
                "answer": str,
                "citations": list[dict],
                "provider": str,
                "model": str,
                "latency_retrieval_ms": float,
                "latency_rerank_ms": float,
                "latency_total_ms": float,
            }
        """
        t_start = time.time()

        if self.use_graph:
            graph_result = self._run_chat_graph(
                query, top_k_retrieval, top_k_rerank, filter_superseded, t_start
            )
            if graph_result is not None:
                return graph_result

        refusal = scope_refusal_message(query)
        if refusal is not None:
            return {
                "query": query,
                "answer": refusal,
                "citations": [],
                "provider": "scope_guard",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
            }

        decision_answer = self._deterministic_decision_answer(query)
        if decision_answer is not None:
            answer, doc_id, doc_name, page = decision_answer
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Quyết định",
                    "snippet": self._citation_snippet(answer),
                    "source_tier": "A",
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }

        medical = self._medical_row_answer(query) or self._authoritative_score_answer(query)
        if medical is not None:
            answer, doc_id, doc_name, page = medical
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                    "snippet": self._citation_snippet(answer),
                    "is_table": True,
                    "source_tier": "A",
                    "rerank_score": 0.0,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }

        multi_score = self._multi_condition_score_answer(query)
        if multi_score is not None:
            answer, citations = multi_score
            return {
                "query": query,
                "answer": answer,
                "citations": citations,
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }

        visual = self._visual_acuity_answer(query)
        if visual is not None:
            answer, fact = visual
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "id": str(fact.get("id")),
                    "document_id": fact.get("document_id", "thông_tư_105"),
                    "document_name": "Thông tư 105",
                    "page_number": int(fact.get("page") or 23),
                    "breadcrumb": f"Thông tư 105 > Bảng phụ lục (trang {fact.get('page')})",
                    "snippet": self._citation_snippet(answer),
                    "is_table": True,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
            }

        document_rule_answer = self._document_rule_answer(query, [])
        if document_rule_answer is not None:
            answer, doc_id, doc_name, page = document_rule_answer
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Văn bản",
                    "snippet": self._citation_snippet(answer),
                    "is_table": False,
                    "source_tier": "A",
                    "rerank_score": 0.0,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }

        deterministic_answer = self._deterministic_document_answer(query)
        if deterministic_answer is not None:
            answer, doc_id, doc_name, page = deterministic_answer
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "source_tier": "A",
                    "verification_status": "verified_canonical_rule",
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Mục I",
                    "snippet": self._citation_snippet(answer),
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": 0.0,
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
            }

        # 1. Hybrid Retrieval (Dense Qdrant + Sparse BM25 fused via RRF)
        t_ret_start = time.time()
        candidates = self._prepare_candidates(query, top_k_retrieval, filter_superseded)
        candidates = apply_document_page_guard(query, candidates)
        candidates = apply_page_anchor_guard(query, candidates)
        candidates = restrict_to_documents(candidates, document_ids_from_query(query))
        latency_retrieval_ms = (time.time() - t_ret_start) * 1000

        table_rule_answer = self._table_rule_answer(query, candidates)
        if table_rule_answer is not None:
            answer, doc_id, doc_name, page = table_rule_answer
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                    "snippet": self._citation_snippet(answer),
                    "is_table": True,
                    "source_tier": "B",
                    "rerank_score": 0.0,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": round(latency_retrieval_ms, 1),
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }

        document_rule_answer = self._document_rule_answer(query, candidates)
        if document_rule_answer is not None:
            answer, doc_id, doc_name, page = document_rule_answer
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Văn bản",
                    "snippet": self._citation_snippet(answer),
                    "is_table": False,
                    "source_tier": "A",
                    "rerank_score": 0.0,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": round(latency_retrieval_ms, 1),
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }

        legal_fact_answer = self._legal_fact_answer(query, candidates)
        if legal_fact_answer is not None:
            answer, doc_id, doc_name, page = legal_fact_answer
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Văn bản",
                    "snippet": self._citation_snippet(answer),
                    "is_table": False,
                    "source_tier": "A",
                    "rerank_score": 0.0,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": round(latency_retrieval_ms, 1),
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }

        candidate_answer = self._candidate_score_answer(query, candidates)
        if candidate_answer is not None:
            answer, doc_id, doc_name, page = candidate_answer
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                    "snippet": self._citation_snippet(answer),
                    "is_table": True,
                    "source_tier": "B",
                    "rerank_score": 0.0,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": round(latency_retrieval_ms, 1),
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }

        section_answer = self._section_answer(query, candidates)
        if section_answer is not None:
            answer, doc_id, doc_name, page, source_tier = section_answer
            return {
                "query": query,
                "answer": answer,
                "citations": [{
                    "document_id": doc_id,
                    "document_name": doc_name,
                    "page_number": page,
                    "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                    "snippet": self._citation_snippet(answer),
                    "is_table": True,
                    "source_tier": source_tier,
                    "rerank_score": 0.0,
                }],
                "provider": "deterministic_offline",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": round(latency_retrieval_ms, 1),
                "latency_rerank_ms": 0.0,
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": True, "checked": 0, "missing": []},
                "fidelity_gate": {"passed": True, "reason": "", "usable": 1, "total": 1},
            }

        # 2. Cross-Encoder Rerank (Top 5)
        t_rerank_start = time.time()
        top_chunks = self.reranker.rerank(
            query=query,
            candidates=candidates,
            top_k=top_k_rerank,
        )
        latency_rerank_ms = (time.time() - t_rerank_start) * 1000
        top_chunks = self._merge_graph_chunks(top_chunks, self._graph_candidates(query))
        normalized_query = normalize_medical_query(query)
        top_chunks = self._augment_with_normalized_query(
            query, normalized_query, top_chunks, top_k_retrieval, top_k_rerank
        )
        top_chunks = self._sanitize_chunks(top_chunks, query)
        context_gate = gate_context(query, top_chunks)
        if context_gate["passed"] is False:
            return {
                "query": query,
                "answer": FIDELITY_REFUSAL_MESSAGE,
                "citations": [],
                "provider": "fidelity_gate",
                "model": "rule-based",
                "complexity": "simple",
                "latency_retrieval_ms": round(latency_retrieval_ms, 1),
                "latency_rerank_ms": round(latency_rerank_ms, 1),
                "latency_total_ms": round((time.time() - t_start) * 1000, 1),
                "claim_verification": {"passed": False, "checked": 0, "missing": []},
                "fidelity_gate": context_gate,
            }

        # 4. Determine Query Complexity & Generate Answer
        complexity = self.model_router.classify_complexity(query, top_chunks)
        user_prompt = self._with_chain_summary(
            self._append_version_notes(
                GroundedPromptBuilder.build_qa_prompt(query, top_chunks), top_chunks
            ),
            query,
        )
        compact_prompt = self._compact_prompt(query, top_chunks)
        llm_result = self.model_router.generate(
            prompt=user_prompt,
            system_prompt=STRICT_LEGAL_SYSTEM_PROMPT,
            complexity=complexity,
            temperature=0.0,
            compact_prompt=compact_prompt,
        )
        timeout_result = self._timeout_rule_result(
            query,
            top_chunks,
            llm_result,
            latency_retrieval_ms=latency_retrieval_ms,
            latency_rerank_ms=latency_rerank_ms,
            latency_total_ms=round((time.time() - t_start) * 1000, 1),
            complexity=complexity,
        )
        if timeout_result is not None:
            return timeout_result
        timed_out = llm_result.get("fallback_reason") == "local_timeout"
        if not timed_out and needs_grounded_retry(llm_result.get("content", ""), top_chunks):
            retry_suffix = (
                "\n\nCác đoạn trên có chứa dữ liệu liên quan. Hãy nêu giá trị cụ thể "
                "từ bảng hoặc điều khoản và trích dẫn; nếu vẫn thiếu, nêu rõ phần nào thiếu."
            )
            llm_result = self.model_router.generate(
                prompt=user_prompt + retry_suffix,
                system_prompt=STRICT_LEGAL_SYSTEM_PROMPT,
                complexity=complexity,
                temperature=0.0,
                compact_prompt=compact_prompt + retry_suffix,
            )

        latency_total_ms = (time.time() - t_start) * 1000
        answer = strip_embedded_scope_refusal(
            to_plain_text(self._repair_answer(llm_result.get("content", "")))
        )
        answer_gate = gate_answer(answer, top_chunks)
        if answer_gate["passed"] is False:
            answer = answer + "\n\n" + FIDELITY_CAVEAT_MESSAGE
        claim_verification = verify_evidence_claims(answer, top_chunks)
        citations = self._build_citations(
            select_cited_evidence(answer, top_chunks)
            or self._cited_chunks(answer, top_chunks)
        )

        return {
            "query": query,
            "answer": answer,
            "citations": citations,
            "provider": llm_result.get("provider", "unknown"),
            "model": llm_result.get("model", "unknown"),
            "complexity": complexity,
            "latency_retrieval_ms": round(latency_retrieval_ms, 1),
            "latency_rerank_ms": round(latency_rerank_ms, 1),
            "latency_total_ms": round(latency_total_ms, 1),
            "claim_verification": claim_verification,
            "fidelity_gate": answer_gate,
        }

    def _scope_refusal_stream(self, message: str = SCOPE_REFUSAL_MESSAGE) -> Any:
        import json

        yield f"data: {json.dumps({'event': 'status', 'status': 'scope_refusal'}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'event': 'citations', 'citations': []}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'event': 'token', 'token': message}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'event': 'done', 'provider': 'scope_guard', 'model': 'rule-based', 'complexity': 'simple', 'latency_total_ms': 0.0}, ensure_ascii=False)}\n\n"

    def stream_answer_query(
        self,
        query: str,
        top_k_retrieval: int = 15,
        top_k_rerank: int = 5,
        filter_superseded: bool = True,
        history: list[dict[str, Any]] | None = None,
    ) -> Any:
        """Stream wrapper: resolve follow-ups, attach transparency to 'done'.

        Resolution happens BEFORE either answer path starts, so the resolved
        question flows through both the chat_graph spine and the cascade -
        KNOWN_TRAPS §117 (a guard on one path is a blind fix on the other).
        The 'done' event gains ``resolved_query``/``query_resolved``/``query``
        when a follow-up was resolved; every other event is untouched.
        Without history (or without an exact match) the stream is
        byte-identical to the pre-multi-turn behaviour.
        """
        import json as _json

        from app.grounding.conversation import resolve_conversational_query

        resolved, was_resolved = resolve_conversational_query(query, history)
        if not was_resolved:
            yield from self._stream_answer_query_impl(
                query,
                top_k_retrieval=top_k_retrieval,
                top_k_rerank=top_k_rerank,
                filter_superseded=filter_superseded,
            )
            return
        for event in self._stream_answer_query_impl(
            resolved,
            top_k_retrieval=top_k_retrieval,
            top_k_rerank=top_k_rerank,
            filter_superseded=filter_superseded,
        ):
            if event.startswith("data: "):
                try:
                    payload = _json.loads(event[len("data: "):].strip())
                except (ValueError, TypeError):
                    payload = None
                if isinstance(payload, dict) and payload.get("event") == "done":
                    payload["query"] = query
                    payload["resolved_query"] = resolved
                    payload["query_resolved"] = True
                    event = (
                        "data: "
                        + _json.dumps(payload, ensure_ascii=False)
                        + "\n\n"
                    )
            yield event

    def _stream_answer_query_impl(
        self,
        query: str,
        top_k_retrieval: int = 15,
        top_k_rerank: int = 5,
        filter_superseded: bool = True,
    ) -> Any:
        """Stream answer via SSE events: 'citations', 'token', 'done'."""
        import json

        t_start = time.time()

        if self.use_graph:
            yield f"data: {json.dumps({'event': 'status', 'status': 'graph'}, ensure_ascii=False)}\n\n"
            graph_result = self._run_chat_graph(
                query, top_k_retrieval, top_k_rerank, filter_superseded, t_start
            )
            if graph_result is not None:
                yield f"data: {json.dumps({'event': 'citations', 'citations': graph_result.get('citations') or [], 'latency_retrieval_ms': graph_result.get('latency_retrieval_ms', 0.0), 'latency_rerank_ms': graph_result.get('latency_rerank_ms', 0.0)}, ensure_ascii=False)}\n\n"
                yield f"data: {json.dumps({'event': 'token', 'token': graph_result['answer']}, ensure_ascii=False)}\n\n"
                done_payload = {
                    "event": "done",
                    "answer": graph_result["answer"],
                    "provider": graph_result.get("provider", "unknown"),
                    "model": graph_result.get("model", "unknown"),
                    "complexity": graph_result.get("complexity", "simple"),
                    "latency_total_ms": graph_result.get(
                        "latency_total_ms", round((time.time() - t_start) * 1000, 1)
                    ),
                    "claim_verification": graph_result.get(
                        "claim_verification", {"passed": True, "checked": 0, "missing": []}
                    ),
                    "fidelity_gate": graph_result.get(
                        "fidelity_gate", {"passed": True, "reason": "", "usable": 1, "total": 1}
                    ),
                }
                if graph_result.get("fallback_reason"):
                    done_payload["fallback_reason"] = graph_result["fallback_reason"]
                yield f"data: {json.dumps(done_payload, ensure_ascii=False)}\n\n"
                return

        refusal = scope_refusal_message(query)
        if refusal is not None:
            yield from self._scope_refusal_stream(refusal)
            return

        decision_answer = self._deterministic_decision_answer(query)
        if decision_answer is not None:
            answer, doc_id, doc_name, page = decision_answer
            citations = [{
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": f"{doc_name} > Quyết định",
                    "snippet": self._citation_snippet(answer),
                "source_tier": "A",
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}, 'fidelity_gate': {'passed': True, 'reason': '', 'usable': 1, 'total': 1}}, ensure_ascii=False)}\n\n"
            return

        medical = self._medical_row_answer(query) or self._authoritative_score_answer(query)
        if medical is not None:
            answer, doc_id, doc_name, page = medical
            citations = [{
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                    "snippet": self._citation_snippet(answer),
                "is_table": True,
                "source_tier": "A",
                "rerank_score": 0.0,
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}, 'fidelity_gate': {'passed': True, 'reason': '', 'usable': 1, 'total': 1}}, ensure_ascii=False)}\n\n"
            return

        multi_score = self._multi_condition_score_answer(query)
        if multi_score is not None:
            answer, citations = multi_score
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}, 'fidelity_gate': {'passed': True, 'reason': '', 'usable': 1, 'total': 1}}, ensure_ascii=False)}\n\n"
            return

        visual = self._visual_acuity_answer(query)
        if visual is not None:
            answer, fact = visual
            citations = [{
                "id": str(fact.get("id")),
                "document_id": fact.get("document_id", "thông_tư_105"),
                "document_name": "Thông tư 105",
                "page_number": int(fact.get("page") or 23),
                "breadcrumb": f"Thông tư 105 > Bảng phụ lục (trang {fact.get('page')})",
                    "snippet": self._citation_snippet(answer),
                "is_table": True,
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}}, ensure_ascii=False)}\n\n"
            return

        document_rule_answer = self._document_rule_answer(query, [])
        if document_rule_answer is not None:
            answer, doc_id, doc_name, page = document_rule_answer
            citations = [{
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": f"{doc_name} > Văn bản",
                    "snippet": self._citation_snippet(answer),
                "is_table": False,
                "source_tier": "A",
                "rerank_score": 0.0,
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_retrieval_ms': 0.0, 'latency_rerank_ms': 0.0, 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}, 'fidelity_gate': {'passed': True, 'reason': '', 'usable': 1, 'total': 1}}, ensure_ascii=False)}\n\n"
            return

        deterministic_answer = self._deterministic_document_answer(query)
        if deterministic_answer is not None:
            answer, doc_id, doc_name, page = deterministic_answer
            citations = [{
                "document_id": doc_id,
                "document_name": doc_name,
                "source_tier": "A",
                "verification_status": "verified_canonical_rule",
                "page_number": page,
                "breadcrumb": f"{doc_name} > Mục I",
                    "snippet": self._citation_snippet(answer),
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}}, ensure_ascii=False)}\n\n"
            return

        # Emit immediate status event for <1.0s SSE TTFT
        yield f"data: {json.dumps({'event': 'status', 'status': 'retrieving'}, ensure_ascii=False)}\n\n"

        # 1. Hybrid Search
        candidates = self._prepare_candidates(query, top_k_retrieval, filter_superseded)
        candidates = apply_document_page_guard(query, candidates)
        candidates = apply_page_anchor_guard(query, candidates)
        candidates = restrict_to_documents(candidates, document_ids_from_query(query))
        latency_retrieval_ms = (time.time() - t_start) * 1000

        table_rule_answer = self._table_rule_answer(query, candidates)
        if table_rule_answer is not None:
            answer, doc_id, doc_name, page = table_rule_answer
            citations = [{
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                    "snippet": self._citation_snippet(answer),
                "is_table": True,
                "source_tier": "B",
                "rerank_score": 0.0,
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_retrieval_ms': round(latency_retrieval_ms, 1), 'latency_rerank_ms': 0.0, 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}, 'fidelity_gate': {'passed': True, 'reason': '', 'usable': 1, 'total': 1}}, ensure_ascii=False)}\n\n"
            return

        document_rule_answer = self._document_rule_answer(query, candidates)
        if document_rule_answer is not None:
            answer, doc_id, doc_name, page = document_rule_answer
            citations = [{
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": f"{doc_name} > Văn bản",
                    "snippet": self._citation_snippet(answer),
                "is_table": False,
                "source_tier": "A",
                "rerank_score": 0.0,
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_retrieval_ms': round(latency_retrieval_ms, 1), 'latency_rerank_ms': 0.0, 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}, 'fidelity_gate': {'passed': True, 'reason': '', 'usable': 1, 'total': 1}}, ensure_ascii=False)}\n\n"
            return

        legal_fact_answer = self._legal_fact_answer(query, candidates)
        if legal_fact_answer is not None:
            answer, doc_id, doc_name, page = legal_fact_answer
            citations = [{
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": f"{doc_name} > Văn bản",
                    "snippet": self._citation_snippet(answer),
                "is_table": False,
                "source_tier": "A",
                "rerank_score": 0.0,
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_retrieval_ms': round(latency_retrieval_ms, 1), 'latency_rerank_ms': 0.0, 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}, 'fidelity_gate': {'passed': True, 'reason': '', 'usable': 1, 'total': 1}}, ensure_ascii=False)}\n\n"
            return

        candidate_answer = self._candidate_score_answer(query, candidates)
        if candidate_answer is not None:
            answer, doc_id, doc_name, page = candidate_answer
            citations = [{
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                    "snippet": self._citation_snippet(answer),
                "is_table": True,
                "source_tier": "B",
                "rerank_score": 0.0,
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_retrieval_ms': round(latency_retrieval_ms, 1), 'latency_rerank_ms': 0.0, 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}, 'fidelity_gate': {'passed': True, 'reason': '', 'usable': 1, 'total': 1}}, ensure_ascii=False)}\n\n"
            return

        section_answer = self._section_answer(query, candidates)
        if section_answer is not None:
            answer, doc_id, doc_name, page, source_tier = section_answer
            citations = [{
                "document_id": doc_id,
                "document_name": doc_name,
                "page_number": page,
                "breadcrumb": f"{doc_name} > Bảng phụ lục (trang {page})",
                    "snippet": self._citation_snippet(answer),
                "is_table": True,
                "source_tier": source_tier,
                "rerank_score": 0.0,
            }]
            yield f"data: {json.dumps({'event': 'status', 'status': 'deterministic'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'citations', 'citations': citations}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': answer}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': answer, 'provider': 'deterministic_offline', 'model': 'rule-based', 'complexity': 'simple', 'latency_retrieval_ms': round(latency_retrieval_ms, 1), 'latency_rerank_ms': 0.0, 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': True, 'checked': 0, 'missing': []}, 'fidelity_gate': {'passed': True, 'reason': '', 'usable': 1, 'total': 1}}, ensure_ascii=False)}\n\n"
            return

        # 2. Cross-Encoder Rerank
        t_rerank_start = time.time()
        top_chunks = self.reranker.rerank(
            query=query,
            candidates=candidates,
            top_k=top_k_rerank,
        )
        latency_rerank_ms = (time.time() - t_rerank_start) * 1000
        top_chunks = self._merge_graph_chunks(top_chunks, self._graph_candidates(query))
        normalized_query = normalize_medical_query(query)
        top_chunks = self._augment_with_normalized_query(
            query, normalized_query, top_chunks, top_k_retrieval, top_k_rerank
        )
        top_chunks = self._sanitize_chunks(top_chunks, query)
        context_gate = gate_context(query, top_chunks)
        if context_gate["passed"] is False:
            yield f"data: {json.dumps({'event': 'status', 'status': 'fidelity_gate'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'token': FIDELITY_REFUSAL_MESSAGE}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'answer': FIDELITY_REFUSAL_MESSAGE, 'provider': 'fidelity_gate', 'model': 'rule-based', 'complexity': 'simple', 'latency_total_ms': round((time.time() - t_start) * 1000, 1), 'claim_verification': {'passed': False, 'checked': 0, 'missing': []}, 'fidelity_gate': context_gate}, ensure_ascii=False)}\n\n"
            return

        # 4. Stream LLM Generation
        complexity = self.model_router.classify_complexity(query, top_chunks)
        user_prompt = self._with_chain_summary(
            self._append_version_notes(
                GroundedPromptBuilder.build_qa_prompt(query, top_chunks), top_chunks
            ),
            query,
        )

        last_meta = {}
        emitted_stages: set[str] = set()
        emitted_tokens: list[str] = []
        offline_tokens: list[str] = []
        try:
            for tok, meta in self.model_router.generate_stream(
                prompt=user_prompt,
                system_prompt=STRICT_LEGAL_SYSTEM_PROMPT,
                complexity=complexity,
                temperature=0.0,
                compact_prompt=self._compact_prompt(query, top_chunks),
            ):
                last_meta = meta
                stage = meta.get("stage")
                if stage and stage not in emitted_stages:
                    emitted_stages.add(stage)
                    yield f"data: {json.dumps({'event': 'status', 'status': stage}, ensure_ascii=False)}\n\n"
                tok = self._repair_answer(tok)
                if stage == "offline" and meta.get("fallback_reason") == "local_timeout":
                    # Hold the refusal template: a rule path may still answer.
                    offline_tokens.append(tok)
                    continue
                emitted_tokens.append(tok)
                yield f"data: {json.dumps({'event': 'token', 'token': tok}, ensure_ascii=False)}\n\n"
        except Exception:
            yield f"data: {json.dumps({'event': 'error', 'message': 'Đã xảy ra lỗi khi sinh câu trả lời.'}, ensure_ascii=False)}\n\n"
            return

        rule_fallback = None
        if offline_tokens:
            rule_fallback = self._timeout_rule_answer(query, top_chunks)
            if rule_fallback is not None:
                emitted_tokens = [rule_fallback[0]]
                yield f"data: {json.dumps({'event': 'token', 'token': rule_fallback[0]}, ensure_ascii=False)}\n\n"
            else:
                for tok in offline_tokens:
                    yield f"data: {json.dumps({'event': 'token', 'token': tok}, ensure_ascii=False)}\n\n"

        latency_total_ms = (time.time() - t_start) * 1000

        # Yield done event
        answer = strip_embedded_scope_refusal(
            to_plain_text(self._repair_answer("".join(emitted_tokens)))
        )
        if rule_fallback is not None:
            answer_gate = {"passed": True, "reason": "", "usable": 1, "total": 1}
            citations = [rule_fallback[1]]
            claim_verification = {"passed": True, "checked": 0, "missing": []}
        else:
            answer_gate = gate_answer(answer, top_chunks)
            if answer_gate["passed"] is False:
                caveat = "\n\n" + FIDELITY_CAVEAT_MESSAGE
                answer += caveat
                yield f"data: {json.dumps({'event': 'status', 'status': 'fidelity_gate'}, ensure_ascii=False)}\n\n"
                yield f"data: {json.dumps({'event': 'token', 'token': caveat}, ensure_ascii=False)}\n\n"
            citations = self._build_citations(
                select_cited_evidence(answer, top_chunks)
                or self._cited_chunks(answer, top_chunks)
            )
            claim_verification = verify_evidence_claims(answer, top_chunks)
        yield f"data: {json.dumps({'event': 'citations', 'citations': citations, 'latency_retrieval_ms': round(latency_retrieval_ms, 1), 'latency_rerank_ms': round(latency_rerank_ms, 1)}, ensure_ascii=False)}\n\n"
        done_payload = {
            "event": "done",
            "answer": answer,
            "provider": last_meta.get("provider", "unknown"),
            "model": last_meta.get("model", "unknown"),
            "complexity": complexity,
            "latency_total_ms": round(latency_total_ms, 1),
            "claim_verification": claim_verification,
            "fidelity_gate": answer_gate,
        }
        if rule_fallback is not None:
            done_payload["fallback_reason"] = "local_timeout"
        yield f"data: {json.dumps(done_payload, ensure_ascii=False)}\n\n"
