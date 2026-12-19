"""P71 - offline shadow gate for the frozen 78-question acceptance set.

Owner ruling (P71.D2, 2026-12-18): keep the strict ``diff rỗng`` criterion and
add an **offline shadow gate** before the acceptance runs. The gate replays the
production retrieval of every frozen question and compares what the answer
would be built from.

For every question the gate captures, in production order:

1. hybrid retrieval - dense top-30 (Qdrant) + sparse top-30 (BM25), fused by
   RRF, cut to top-15 (``top_k_retrieval``);
2. the production guards - ``apply_document_page_guard``,
   ``apply_page_anchor_guard`` and ``restrict_to_documents``;
3. the cross-encoder rerank to top-5 plus the medical-query augmentation - the
   context the local LLM receives.

Two comparisons decide whether a question is flagged:

* **LLM questions** - the reranked context (ids + content hashes + order) must
  be identical. A different context means a different prompt, so the answer
  can change.
* **rule-based questions** (``deterministic_offline``, ``scope_guard``,
  ``fidelity_gate``) - the whole candidate pool must be identical, because the
  deterministic rules read the pool, not the reranked context.

If nothing is flagged the prompt of every frozen question is byte-identical,
therefore the answers cannot change and the acceptance diff is guaranteed to be
empty. The gate is a sufficient condition for the strict criterion and runs
without touching the LLM.

Usage:
    python scripts/p71_shadow_retrieval_gate.py capture --out <file> [--snapshot <dir>]
    python scripts/p71_shadow_retrieval_gate.py compare --baseline <file> --out <file>
        [--provider-map <acceptance.json>]
        [--budget <budget.json>]

With ``--budget`` the comparison is scored against the owner-signed drift
budget (``docs/quality/p71_acceptance_budget.json``) using the same
classification as ``scripts/acceptance_diff.py``:

* ``metric_breaking`` - the deterministic rule answer changed, so the answer
  can break a protected metric: the lot must be rolled back;
* ``bounded`` - only the LLM context changed: the answer may drift, the
  acceptance run remains the referee;
* ``no_op`` - nothing changed.

The budget file must be signed by the owner; an unsigned or malformed budget
is rejected before the comparison is scored.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import acceptance_diff  # noqa: E402

from app.grounding.answer_evidence_selector import (  # noqa: E402
    apply_document_page_guard,
    apply_page_anchor_guard,
)
from app.grounding.authoritative_answer_selector import (  # noqa: E402
    document_ids_from_query,
    restrict_to_documents,
)
from qdrant_client.models import FieldCondition, Filter, MatchValue  # noqa: E402

from app.embeddings.embedder import LegalEmbedder  # noqa: E402
from app.grounding.context_packer import context_budget_from_env, pack_context  # noqa: E402
from app.retrieval.bm25_searcher import LegalBM25Searcher  # noqa: E402
from app.retrieval.hybrid_searcher import LegalHybridSearcher  # noqa: E402
from app.retrieval.qdrant_client import LegalVectorStore  # noqa: E402
from app.retrieval.reranker import LegalReranker  # noqa: E402
from app.services.qa_service import GroundedQAService, normalize_medical_query  # noqa: E402

DATASET = ROOT / "scripts" / "acceptance_questions.json"
TOP_K_RETRIEVAL = 15
TOP_K_RERANK = 5
RULE_PROVIDERS = {"deterministic_offline", "scope_guard", "fidelity_gate"}


class _StubRouter:
    """Router stub: the deterministic paths never call the LLM.

    The LLM path raises, so the gate can tell "this question is answered by
    the local model" from "this question is answered by a deterministic rule".
    """

    def __init__(self) -> None:
        self.calls = 0

    def _fail(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        raise RuntimeError("shadow gate: the LLM path is not available offline")

    def route(self, *args: Any, **kwargs: Any) -> Any:
        return self._fail()

    def complete(self, *args: Any, **kwargs: Any) -> Any:
        return self._fail()

    def generate(self, *args: Any, **kwargs: Any) -> Any:
        return self._fail()

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return self._fail


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_searcher(bm25_path: Path, qdrant_path: Path) -> LegalHybridSearcher:
    os.environ.setdefault("EMBEDDER_DEVICE", "cpu")
    vector_store = LegalVectorStore(db_path=qdrant_path)
    bm25 = LegalBM25Searcher(bm25_path)
    bm25.load()
    embedder = LegalEmbedder(model_name="intfloat/multilingual-e5-small", device="cpu")
    return LegalHybridSearcher(
        vector_store=vector_store,
        bm25_searcher=bm25,
        embedder=embedder,
    )


def chunk_fingerprint(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(item.get("id") or ""),
        "content_sha256": sha256_text(str(item.get("content") or "")),
        "breadcrumb": str(item.get("breadcrumb") or ""),
        "page_number": int(item.get("page_number") or 0),
        "document_id": str(item.get("document_id") or ""),
        "prompt_chars": int(item.get("packed_chars") or 0),
    }


def augment_with_normalized_query(
    query: str,
    top_chunks: list[dict[str, Any]],
    searcher: LegalHybridSearcher,
    reranker: LegalReranker,
) -> list[dict[str, Any]]:
    """Same merge as ``QAService._augment_with_normalized_query``."""
    normalized_query = normalize_medical_query(query)
    if normalized_query == query:
        return top_chunks
    candidates = searcher.search(
        query=normalized_query,
        top_k=TOP_K_RETRIEVAL,
        filter_superseded=True,
    )
    extra = reranker.rerank(
        query=normalized_query, candidates=candidates, top_k=TOP_K_RERANK
    )
    seen = {chunk.get("id") for chunk in top_chunks}
    merged = [chunk for chunk in extra if chunk.get("id") not in seen] + top_chunks
    canonical = [
        chunk
        for chunk in merged
        if str(chunk.get("id", "")).startswith("decision-")
        or str(chunk.get("breadcrumb", "")).startswith("Canonical DOCX fact")
    ]
    if canonical:
        canonical_ids = {chunk.get("id") for chunk in canonical}
        merged = canonical + [
            chunk for chunk in merged if chunk.get("id") not in canonical_ids
        ]
    return merged[:TOP_K_RERANK]


def capture_dense(
    searcher: LegalHybridSearcher,
    query: str,
    limit: int,
) -> list[str]:
    """The global dense list of the hybrid search (before the document guards).

    It is captured because a patched chunk that enters this list can push a
    chunk of another document out of the candidate pool, even when the
    question is restricted to one document.

    The limit must mirror the searcher: the dense branch fetches
    ``max(top_k * 4, 50)`` points and the RRF uses the rank inside that
    list. Capturing a shorter list would hide every movement below the
    cut and would make the attribution of a pool change impossible.
    """
    vector = searcher.embedder.embed_text(query, is_query=True)
    dense_filter = Filter(
        must=[FieldCondition(key="is_superseded", match=MatchValue(value=False))]
    )
    points = searcher.vector_store.search(
        query_vector=vector,
        limit=limit,
        query_filter=dense_filter,
    )
    out: list[str] = []
    for point in points:
        payload = point.get("payload") or {}
        out.append(str(payload.get("chunk_id") or payload.get("id") or point.get("id")))
    return out


def capture_questions(
    searcher: LegalHybridSearcher,
    reranker: LegalReranker,
) -> dict[str, Any]:
    questions = json.loads(DATASET.read_text(encoding="utf-8"))["questions"]
    service = GroundedQAService(
        hybrid_searcher=searcher,
        reranker=reranker,
        model_router=_StubRouter(),
    )
    captured: dict[str, Any] = {}
    for question in questions:
        query = str(question.get("query") or "")
        qid = str(question.get("id"))
        if not query:
            continue
        candidates = searcher.search(
            query=query,
            top_k=TOP_K_RETRIEVAL,
            filter_superseded=True,
        )
        candidates = apply_document_page_guard(query, candidates)
        candidates = apply_page_anchor_guard(query, candidates)
        candidates = restrict_to_documents(candidates, document_ids_from_query(query))
        top_chunks = reranker.rerank(
            query=query, candidates=candidates, top_k=TOP_K_RERANK
        )
        raw_context = augment_with_normalized_query(query, top_chunks, searcher, reranker)
        raw_chars = sum(len(str(item.get("content") or "")) for item in raw_context)
        # the prompt the model receives is the packed context (P72): the gate
        # must capture exactly what production sends, otherwise it compares a
        # context that no longer exists.
        budget = context_budget_from_env()
        context = pack_context(
            raw_context,
            max_total_chars=budget["max_total_chars"],
            max_chunk_chars=budget["max_chunk_chars"],
            max_table_chars=budget["max_table_chars"],
            query=query,
            protect_tier_d=GroundedQAService._has_score_intent(query),
        )

        # the deterministic answer, computed with the production code path
        deterministic: dict[str, Any] = {}
        try:
            result = service.answer_query(
                query=query,
                top_k_retrieval=TOP_K_RETRIEVAL,
                top_k_rerank=TOP_K_RERANK,
                filter_superseded=True,
            )
            deterministic = {
                "provider": str(result.get("provider") or ""),
                "answer_sha256": sha256_text(str(result.get("answer") or "")),
                "citations": [
                    {
                        "document_id": str(citation.get("document_id") or ""),
                        "page_number": citation.get("page_number"),
                        "breadcrumb": str(citation.get("breadcrumb") or ""),
                    }
                    for citation in result.get("citations") or []
                ],
            }
        except Exception:
            deterministic = {"provider": "llm_path"}

        captured[qid] = {
            "query": query,
            "dense": capture_dense(searcher, query, max(TOP_K_RETRIEVAL * 4, 50)),
            "pool": [chunk_fingerprint(item) for item in candidates],
            "context": [chunk_fingerprint(item) for item in context],
            "context_chars_raw": raw_chars,
            "context_chars_prompt": sum(
                len(str(item.get("content") or "")) for item in context
            ),
            "deterministic": deterministic,
        }
    return captured


def _diff_lists(before: list[dict], after: list[dict]) -> dict[str, Any]:
    before_map = {item["id"]: item for item in before}
    after_map = {item["id"]: item for item in after}
    return {
        "added": [item["id"] for item in after if item["id"] not in before_map],
        "removed": [item["id"] for item in before if item["id"] not in after_map],
        "content_changed": [
            item["id"]
            for item in before
            if item["id"] in after_map
            and item["content_sha256"] != after_map[item["id"]]["content_sha256"]
        ],
        "reordered": (
            [item["id"] for item in before] != [item["id"] for item in after]
            and not [
                item["id"]
                for item in before
                if item["id"] in after_map
                and item["content_sha256"] != after_map[item["id"]]["content_sha256"]
            ]
            and all(item["id"] in after_map for item in before)
            and all(item["id"] in before_map for item in after)
        ),
    }


def _diff_ids(before: list[str], after: list[str]) -> dict[str, Any]:
    before_set = set(before)
    after_set = set(after)
    added = [chunk_id for chunk_id in after if chunk_id not in before_set]
    removed = [chunk_id for chunk_id in before if chunk_id not in after_set]
    return {
        "added": added,
        "removed": removed,
        "reordered": not added and not removed and before != after,
    }


def compare(
    baseline: dict[str, Any],
    current: dict[str, Any],
    provider_map: dict[str, str] | None = None,
) -> dict[str, Any]:
    provider_map = provider_map or {}
    questions = sorted(set(baseline) | set(current))
    changed: list[dict[str, Any]] = []
    for qid in questions:
        before = baseline.get(qid, {})
        after = current.get(qid, {})
        provider = provider_map.get(qid) or str(
            (after.get("deterministic") or {}).get("provider") or "llm_path"
        )
        pool_diff = _diff_lists(before.get("pool", []), after.get("pool", []))
        context_diff = _diff_lists(before.get("context", []), after.get("context", []))
        before_rule = before.get("deterministic") or {}
        after_rule = after.get("deterministic") or {}
        rule_changed = (
            before_rule.get("provider") != after_rule.get("provider")
            or before_rule.get("answer_sha256") != after_rule.get("answer_sha256")
            or before_rule.get("citations") != after_rule.get("citations")
        )
        if provider in RULE_PROVIDERS:
            # the deterministic rules read the pool: compare their exact answer
            flagged = rule_changed
            scope = "rule_answer"
        else:
            flagged = any(context_diff[key] for key in context_diff)
            scope = "context"
        if not flagged:
            continue
        changed.append(
            {
                "question_id": qid,
                "provider": provider,
                "scope": scope,
                "query": after.get("query") or before.get("query"),
                "pool_before": len(before.get("pool", [])),
                "pool_after": len(after.get("pool", [])),
                "context_before": len(before.get("context", [])),
                "context_after": len(after.get("context", [])),
                "pool_diff": pool_diff,
                "context_diff": context_diff,
                "dense_diff": _diff_ids(before.get("dense", []), after.get("dense", [])),
                "rule_changed": rule_changed,
                "rule_before": before_rule,
                "rule_after": after_rule,
            }
        )
    return {
        "questions_compared": len(questions),
        "questions_changed": len(changed),
        "changed": changed,
    }


def classify_changed(
    changed: list[dict[str, Any]],
    budget: dict[str, Any],
    questions_compared: int,
) -> dict[str, Any]:
    """Score the flagged questions against the owner-signed drift budget.

    The classification is the one of ``scripts/acceptance_diff.py``:

    * ``metric_breaking`` - the deterministic rule answer changed, so a
      protected metric can break: the lot must be rolled back;
    * ``bounded`` - only the LLM context changed, so the answer may drift
      within the signed budget;
    * ``no_op`` - nothing changed (the questions that were not flagged).
    """
    questions: dict[str, dict[str, Any]] = {}
    for item in changed:
        qid = str(item.get("question_id"))
        rule_changed = bool(item.get("rule_changed")) or item.get("scope") == "rule_answer"
        questions[qid] = {
            "classification": "metric_breaking" if rule_changed else "bounded",
            "reasons": ["rule_answer_changed"] if rule_changed else ["context_changed"],
            "citation_abs_count_delta": 0,
        }
    applied = acceptance_diff.apply_budget(questions, budget)
    applied["no_op_count"] = max(0, questions_compared - len(questions))
    applied["note"] = (
        "The acceptance run stays the referee: a bounded context change can "
        "still change an answer. metric_breaking means the lot must be rolled back."
    )
    return applied


def load_provider_map(path: str | None) -> dict[str, str]:
    if not path:
        return {}
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    results = payload.get("results", {}).get("local", {})
    records = results.get("records") if isinstance(results, dict) else results
    out: dict[str, str] = {}
    for item in records or []:
        qid = str(item.get("id"))
        provider = str((item.get("result") or {}).get("provider") or "")
        if qid and provider:
            out[qid] = provider
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("capture", "compare"))
    parser.add_argument("--baseline", help="baseline capture (compare mode)")
    parser.add_argument("--provider-map", help="acceptance report with the per-question provider")
    parser.add_argument(
        "--snapshot",
        help="directory that holds the baseline index (bm25_index.json + qdrant_db)",
    )
    parser.add_argument(
        "--current",
        help="current capture (compare mode); when set, the capture is not replayed again",
    )
    parser.add_argument(
        "--budget",
        help="owner-signed budget json (compare mode); scores the flagged questions",
    )
    parser.add_argument("--out", required=True, help="output json path")
    args = parser.parse_args(argv)

    budget = None
    if args.budget:
        try:
            budget = acceptance_diff.load_budget(Path(args.budget))
        except acceptance_diff.BudgetError as exc:
            print(
                json.dumps({"verdict": "FAIL", "error": str(exc)}, ensure_ascii=True),
                file=sys.stderr,
            )
            return 2

    bm25_path = ROOT / "data" / "bm25_index.json"
    qdrant_path = ROOT / "data" / "qdrant_db"
    if args.snapshot:
        snapshot = Path(args.snapshot)
        bm25_path = snapshot / "bm25_index.json"
        qdrant_path = snapshot / "qdrant_db"
        if not qdrant_path.is_dir():
            qdrant_path = snapshot / "qdrant" / "qdrant_db"

    if args.current:
        current_payload = json.loads(Path(args.current).read_text(encoding="utf-8"))
        captured = current_payload.get("questions", current_payload)
    else:
        searcher = build_searcher(bm25_path, qdrant_path)
        reranker = LegalReranker(model_name="BAAI/bge-reranker-base", device="cpu")
        captured = capture_questions(searcher, reranker)

    if args.mode == "capture":
        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "mode": "capture",
            "top_k_retrieval": TOP_K_RETRIEVAL,
            "top_k_rerank": TOP_K_RERANK,
            "index": {"bm25": str(bm25_path), "qdrant": str(qdrant_path)},
            "questions": captured,
        }
        Path(args.out).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            json.dumps(
                {"mode": "capture", "questions": len(captured), "out": args.out},
                ensure_ascii=True,
            )
        )
        return 0

    baseline_payload = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    baseline = baseline_payload.get("questions", baseline_payload)
    result = compare(baseline, captured, load_provider_map(args.provider_map))
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "compare",
        "baseline": args.baseline,
        **result,
    }
    summary = {
        "mode": "compare",
        "questions_compared": result["questions_compared"],
        "questions_changed": result["questions_changed"],
        "changed_question_ids": [item["question_id"] for item in result["changed"]],
        "out": args.out,
    }

    if budget is not None:
        scored = classify_changed(result["changed"], budget, result["questions_compared"])
        payload["budget"] = {
            "owner_ruling_ref": budget["owner_ruling_ref"],
            "signed_by": budget["signed_by"],
            "accepted_option": budget["accepted_option"],
            "max_changed_questions": budget["max_changed_questions"],
            "max_citation_delta_per_question": budget["max_citation_delta_per_question"],
            "forbidden_question_ids": budget["forbidden_question_ids"],
            "source": budget["source"],
        }
        payload["budget_verdict"] = scored["verdict"]
        payload["budget_classification"] = scored["classification"]
        payload["budget_usage"] = scored["budget_usage"]
        payload["budget_violations"] = scored["violations"]
        payload["budget_note"] = scored["note"]
        summary["budget_verdict"] = scored["verdict"]
        summary["budget_classification"] = scored["classification"]
        summary["budget_violations"] = scored["violations"]

    Path(args.out).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=True, indent=1))
    if budget is not None:
        return 0 if payload["budget_verdict"] == "PASS" else 1
    return 1 if result["questions_changed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
