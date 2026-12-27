# -*- coding: utf-8 -*-
"""Multi-turn baseline: what the current stateless system does with follow-ups.

Step 7 measurement slice (plan 122626_07), extended by step 15 (plan
122626_15) with a third mode that runs the REAL resolver. For every turn of
every probe sequence, classify the answer the DETERMINISTIC layer gives, in the
production cascade order (document -> decision -> row/score -> [retrieval+LLM]):

  * raw      - the turn's elliptical follow-up exactly as the current
               stateless API receives it (no context);
  * resolver - the ACTUAL rule-based resolver output: ``resolve_conversational_query``
               runs against the history of previous user turns (exactly as
               ``qa_service.answer_query`` wires it), then the cascade answers the
               resolved question;
  * resolved - the hand-resolved standalone question, i.e. the UPPER BOUND of
               what a rule-based resolver could achieve.

The raw->resolver gap is the value the resolver adds; the resolver->ceiling gap
is the resolver's remaining pattern deficit (e.g. chained resolution on 3+ turn
chains, where the previous turn is itself elliptical). If the ceiling is low, the
resolver is not the problem and we stop (plan section 2).

Read-only w.r.t. the running system: in-process GroundedQAService with mocked
collaborators (the deterministic layer never touches retrieval/LLM for these
questions; a question that reaches no deterministic path is reported as
llm_path, which is what production degrades to).

Usage:
    python scripts/multiturn_baseline.py
        --probes scripts/multiturn_probes.json
        --out data/exports/analysis/multiturn_baseline.json
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.grounding.conversation import resolve_conversational_query  # noqa: E402
from app.services.qa_service import GroundedQAService  # noqa: E402


def _service() -> GroundedQAService:
    searcher = Mock()
    searcher.search.return_value = []
    reranker = Mock()
    reranker.rerank.return_value = []
    router = Mock()
    router.classify_complexity.return_value = "simple"
    return GroundedQAService(hybrid_searcher=searcher, reranker=reranker, model_router=router)


def deterministic_answer(qa: GroundedQAService, query: str) -> tuple[str, str | None]:
    """First deterministic path that answers, in production cascade order."""
    result = GroundedQAService._deterministic_document_answer(query)
    if result is not None:
        return "document", str(result[0])
    result = qa._deterministic_decision_answer(query)
    if result is not None:
        return "decision", str(result[0])
    result = qa._medical_row_answer(query)
    if result is not None:
        return "row", str(result[0])
    result = qa._authoritative_score_answer(query)
    if result is not None:
        return "score", str(result[0])
    return "llm_path", None


def classify(answer_text: str | None, expected_tokens: list[str]) -> str:
    if answer_text is None:
        return "none"
    if all(token in answer_text for token in expected_tokens):
        return "correct"
    return "wrong"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probes", default=str(ROOT / "scripts/multiturn_probes.json"))
    parser.add_argument(
        "--out",
        default=str(ROOT / "data/exports/analysis/multiturn_baseline.json"),
    )
    args = parser.parse_args(argv)

    probes = json.loads(Path(args.probes).read_text(encoding="utf-8"))
    qa = _service()
    results: list[dict[str, Any]] = []
    totals = {"raw": {}, "resolver": {}, "resolved": {}}

    for sequence in probes["sequences"]:
        # History of previous USER turns in this sequence, in production shape
        # (list of {role, content}); the resolver reads only the last user turn.
        history: list[dict[str, Any]] = []
        for turn in sequence["turns"]:
            row: dict[str, Any] = {
                "sequence": sequence["id"],
                "topic": sequence["topic"],
                "turn": turn["turn"],
                "query": turn["query"],
                "resolved_query": turn["resolved_query"],
                "expected_tokens": turn["expected_tokens"],
            }
            # The ACTUAL resolver output for this turn (resolved against the
            # history of previous user turns, exactly as production wires it).
            resolver_query, was_resolved = resolve_conversational_query(
                turn["query"], history or None
            )
            row["resolver_query"] = resolver_query
            row["was_resolved"] = was_resolved
            mode_queries = {
                "raw": turn["query"],
                "resolver": resolver_query,
                "resolved": turn["resolved_query"],
            }
            for mode in ("raw", "resolver", "resolved"):
                path, answer = deterministic_answer(qa, mode_queries[mode])
                verdict = classify(answer, turn["expected_tokens"])
                totals[mode][verdict] = totals[mode].get(verdict, 0) + 1
                if turn["turn"] > 1:
                    totals[mode].setdefault("_followup", 0)
                    totals[mode]["_followup"] += 1
                    totals[mode].setdefault(f"_followup_{verdict}", 0)
                    totals[mode][f"_followup_{verdict}"] += 1
                row[mode] = {
                    "path": path,
                    "verdict": verdict,
                    "answer": (answer or "")[:200],
                }
            results.append(row)
            # This turn's raw query joins the history for the next turn.
            history.append({"role": "user", "content": turn["query"]})

    followup_total = totals["raw"].get("_followup", 0)

    def _pct(mode: str) -> float | None:
        return (
            round(100.0 * totals[mode].get("_followup_correct", 0) / followup_total, 1)
            if followup_total
            else None
        )

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "probes": args.probes,
        "sequences": len(probes["sequences"]),
        "turns": len(results),
        "followup_turns": followup_total,
        "all_turns_totals": totals,
        "followup_raw_correct_pct": _pct("raw"),
        "followup_resolver_correct_pct": _pct("resolver"),
        "followup_resolved_ceiling_pct": _pct("resolved"),
    }
    report = {"summary": summary, "results": results}

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Console table
    print(f"sequences={summary['sequences']} turns={summary['turns']} followups={followup_total}")
    print(f"follow-up raw correct:       {summary['followup_raw_correct_pct']}%")
    print(f"follow-up resolver correct:  {summary['followup_resolver_correct_pct']}%")
    print(f"follow-up resolved ceiling:  {summary['followup_resolved_ceiling_pct']}%")
    print()
    for row in results:
        raw = row["raw"]
        rsv = row["resolver"]
        res = row["resolved"]
        mark = "T1" if row["turn"] == 1 else f"T{row['turn']}"
        rflag = "R" if row["was_resolved"] else "r"
        print(
            f"{row['sequence']}-{mark} raw={raw['verdict']:7s}({raw['path'][:4]}) "
            f"resolver={rsv['verdict']:7s}({rsv['path'][:4]}){rflag} "
            f"resolved={res['verdict']:7s}({res['path'][:4]}) | {row['query'][:44]}"
        )
    print(f"\nreport -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
