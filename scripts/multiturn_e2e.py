# -*- coding: utf-8 -*-
"""Multi-turn end-to-end measurement WITH the resolver + history.

Same classifier and probe set as ``multiturn_baseline.py`` (raw 11.1%,
resolved ceiling 88.9%), but each turn now goes through
``resolve_conversational_query`` with the accumulated history before the
deterministic classifier - i.e. exactly what the shipped API does with a
history-carrying request.

Read-only w.r.t. the running system: in-process GroundedQAService with
mocked collaborators; a turn that reaches no deterministic path is reported
as llm_path (production degrades to the LLM there).

Usage:
    python scripts/multiturn_e2e.py
        --probes scripts/multiturn_probes.json
        --out data/exports/analysis/multiturn_e2e_report.json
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
        default=str(ROOT / "data/exports/analysis/multiturn_e2e_report.json"),
    )
    args = parser.parse_args(argv)

    probes = json.loads(Path(args.probes).read_text(encoding="utf-8"))
    qa = _service()
    results: list[dict[str, Any]] = []
    followup_total = 0
    followup_correct = 0
    resolved_count = 0

    for sequence in probes["sequences"]:
        history: list[dict[str, str]] = []
        for turn in sequence["turns"]:
            query = turn["query"]
            resolved, was_resolved = resolve_conversational_query(query, history)
            path, answer = deterministic_answer(qa, resolved)
            verdict = classify(answer, turn["expected_tokens"])
            row = {
                "sequence": sequence["id"],
                "turn": turn["turn"],
                "query": query,
                "resolved_query": resolved if was_resolved else None,
                "was_resolved": was_resolved,
                "path": path,
                "verdict": verdict,
                "answer": (answer or "")[:200],
            }
            results.append(row)
            if turn["turn"] > 1:
                followup_total += 1
                if was_resolved:
                    resolved_count += 1
                if verdict == "correct":
                    followup_correct += 1
            history.append({"role": "user", "content": query})
            history.append({"role": "assistant", "content": answer or ""})

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "probes": args.probes,
        "turns": len(results),
        "followup_turns": followup_total,
        "followup_correct": followup_correct,
        "followup_correct_pct": round(100.0 * followup_correct / followup_total, 1)
        if followup_total
        else None,
        "followups_resolved": resolved_count,
        # Reference points measured by scripts/multiturn_baseline.py on the
        # SAME probe set (11 sequences / 16 follow-ups as of step 15): raw
        # (no resolver) and the hand-resolved ceiling. Keep in sync when the
        # probe set changes.
        "baseline_raw_pct": 6.2,
        "baseline_ceiling_pct": 87.5,
    }
    report = {"summary": summary, "results": results}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print()
    for row in results:
        mark = "T1" if row["turn"] == 1 else f"T{row['turn']}"
        res = "RESOLVED" if row["was_resolved"] else "raw      "
        print(
            f"{row['sequence']}-{mark} {res} {row['verdict']:7s}({row['path'][:4]}) "
            f"| {row['query'][:48]}"
        )
        if row["was_resolved"]:
            print(f"         -> {str(row['resolved_query'])[:80]}")
    print(f"\nreport -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
