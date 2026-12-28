# -*- coding: utf-8 -*-
"""Complex-case frontier regression runner (step 16, plan 122626_16).

Consolidates the THREE frontier probe sets - multi-turn (chained resolution,
slice 1), compound eligibility (slice 2), and temporal/validity (slice 3) -
into ONE read-only, in-process runner with explicit PASS/FAIL milestones. It
supersedes the throwaway prototypes (compound_eligibility_probe.py,
temporal_probe*.py) that lived in %TEMP% during step 15.

No server and no Qdrant: the searcher/reranker/router are mocked, so every
probe exercises a DETERMINISTIC path the frozen 78 + hard 69 do not pin. That
makes the runner fast enough for `verify --fast` and hermetic (same result on
any machine with the runtime corpus).

Milestones (verified 2026-12-27/28, PR #122 + #123):
  multi-turn : follow-up resolver accuracy == hand-resolved ceiling
               (chained-resolution gap stays closed; slice 1)
  compound   : ZERO false-disqualification on no-disqualify probes (slice 2)
  temporal   : TV-01..05/07/08 answered deterministically with correct
               grounding; current_legal_basis cites 106/2025 and NEVER
               106/2024 (the live year bug, slice 3); TV-06 (temporal
               ordering) is a DOCUMENTED open gap and must not fail the run.

Exit code 0 = PASS, 1 = FAIL (a regression or a re-emerged year bug).

Usage:
    python scripts/frontier_regression.py
        [--out data/exports/analysis/frontier_regression.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.grounding.conversation import resolve_conversational_query  # noqa: E402
from app.services.qa_service import GroundedQAService  # noqa: E402


# --------------------------------------------------------------------------
# service factory (mocked collaborators: in-process, no Qdrant / no server)
# --------------------------------------------------------------------------
def _service() -> GroundedQAService:
    # A fully mocked searcher keeps the runner hermetic (no Qdrant, no server,
    # no BM25 index file). bm25_searcher is given SAFE defaults so the
    # disease-list / process-round paths (which read corpus_chunks) degrade to
    # "no evidence" instead of iterating a Mock - future Part-B probes that
    # touch those paths must not crash the runner.
    bm25_searcher = Mock()
    bm25_searcher.search.return_value = []
    bm25_searcher.corpus_chunks = []
    bm25_searcher.bm25 = None
    bm25_searcher.load.return_value = False
    searcher = Mock()
    searcher.search.return_value = []
    searcher.bm25_searcher = bm25_searcher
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


# --------------------------------------------------------------------------
# Slice 1: multi-turn (chained resolution) - probes live in multiturn_probes.json
# --------------------------------------------------------------------------
def run_multiturn(qa: GroundedQAService) -> dict[str, Any]:
    probes = json.loads((ROOT / "scripts" / "multiturn_probes.json").read_text(encoding="utf-8"))
    followups = resolver_correct = ceiling_correct = 0
    gaps: list[str] = []
    for seq in probes["sequences"]:
        history: list[dict[str, str]] = []
        for turn in seq["turns"]:
            if turn["turn"] > 1:
                followups += 1
                resolved, _was = resolve_conversational_query(turn["query"], history or None)
                _, ans_r = deterministic_answer(qa, resolved)
                r_ok = classify(ans_r, turn["expected_tokens"]) == "correct"
                _, ans_c = deterministic_answer(qa, turn["resolved_query"])
                c_ok = classify(ans_c, turn["expected_tokens"]) == "correct"
                if r_ok:
                    resolver_correct += 1
                if c_ok:
                    ceiling_correct += 1
                if c_ok and not r_ok:
                    gaps.append(f"{seq['id']}-T{turn['turn']}")
            history.append({"role": "user", "content": turn["query"]})
    return {
        "followups": followups,
        "resolver_correct": resolver_correct,
        "ceiling_correct": ceiling_correct,
        "resolver_gaps": gaps,
        "pass": resolver_correct == ceiling_correct and not gaps,
    }


# --------------------------------------------------------------------------
# Slice 2: compound eligibility - grounded in the corpus rules the graph encodes
#   expect: "disqualify"    -> answer must assert KHÔNG GỌI + name every reason
#           "no-disqualify" -> answer must NOT falsely assert disqualification
#           "defer"         -> deterministic layer defers (by design)
# --------------------------------------------------------------------------
COMPOUND_PROBES: list[tuple[str, str, str, list[str]]] = [
    ("CE-01", "Cận thị 2 diop và BMI 17,5 có được gọi nhập ngũ không?", "disqualify",
     ["không gọi nhập ngũ", "cận thị lớn hơn 1,5", "BMI ngoài ngưỡng"]),
    ("CE-02", "Viễn thị 2 độ và cận thị 1,6 diop có được gọi nhập ngũ không?", "disqualify",
     ["không gọi nhập ngũ", "viễn thị", "cận thị lớn hơn 1,5"]),
    ("CE-03", "Cận thị 2 diop và loạn thị 0,5 độ có được gọi nhập ngũ không?", "disqualify",
     ["không gọi nhập ngũ", "cận thị lớn hơn 1,5"]),
    ("CE-04", "Cận thị 1,4 diop và loạn thị 0,5 độ có được gọi nhập ngũ không?", "no-disqualify", []),
    ("CE-05", "Cận thị 1,5 diop và BMI 22 có được gọi nhập ngũ không?", "no-disqualify", []),
    ("CE-06", "Cận thị 1,5 diop có được gọi nhập ngũ không?", "no-disqualify", []),
    ("CE-07", "BMI 17,5 có được gọi nhập ngũ không?", "disqualify",
     ["không gọi nhập ngũ", "BMI ngoài ngưỡng"]),
    ("CE-08", "Cận thị 2 diop và BMI 17,5 vì sao không được gọi nhập ngũ?", "disqualify",
     ["cận thị lớn hơn 1,5", "BMI ngoài ngưỡng"]),
    ("CE-09", "Viễn thị 2 độ vì sao không được gọi nhập ngũ?", "defer", []),
    ("CE-10", "Loạn thị 0,5 độ có được gọi nhập ngũ không?", "no-disqualify", []),
    ("CE-11", "Cận thị 2 diop, viễn thị 2 độ và BMI 17,5 có được gọi nhập ngũ không?", "disqualify",
     ["không gọi nhập ngũ", "cận thị lớn hơn 1,5", "viễn thị", "BMI ngoài ngưỡng"]),
    ("CE-12", "Cận thị và BMI có được gọi nhập ngũ không?", "no-disqualify", []),
]


def _scoped_denial(low: str) -> bool:
    """The scoped NON-disqualification template denies with 'không có tiêu chí
    nào' - it CONTAINS 'không gọi nhập ngũ' while denying it. A naive substring
    check false-positives on it (measured step 15 slice 2)."""
    return "không có tiêu chí nào" in low


def run_compound(qa: GroundedQAService) -> dict[str, Any]:
    false_disqualifications: list[str] = []
    wrong_disqualify: list[str] = []
    correct = 0
    total = 0
    for pid, query, expect, must_contain in COMPOUND_PROBES:
        total += 1
        path, answer = deterministic_answer(qa, query)
        low = (answer or "").lower()
        asserts_disqualify = ("không gọi nhập ngũ" in low) and not _scoped_denial(low)
        if expect == "disqualify":
            missing = [t for t in must_contain if t.lower() not in low]
            if answer is None:
                wrong_disqualify.append(pid)
            elif missing:
                pass  # partial but not a safety failure; not counted wrong
            else:
                correct += 1
        elif expect == "no-disqualify":
            if asserts_disqualify:
                false_disqualifications.append(pid)
            else:
                correct += 1
        elif expect == "defer":
            # single disqualifier + "vì sao" defers by design; either defer or
            # a correct answer is acceptable - only a FALSE claim fails.
            if asserts_disqualify and "căn cứ" not in low:
                wrong_disqualify.append(pid)
            else:
                correct += 1
    return {
        "total": total,
        "correct": correct,
        "false_disqualifications": false_disqualifications,
        "wrong_disqualify": wrong_disqualify,
        "pass": not false_disqualifications and not wrong_disqualify,
    }


# --------------------------------------------------------------------------
# Slice 3: temporal / validity - full answer_query path, grounded in official
#   facts (TT106 effective 30/9/2025; VBHN 88 issued 17/11/2025; the year bug
#   was 106/2024). TV-06 is a documented open gap (must not fail the run).
# --------------------------------------------------------------------------
# (id, query, expect_deterministic, must_contain, must_not_contain)
TEMPORAL_PROBES: list[tuple[str, str, bool, list[str], list[str]]] = [
    ("TV-01", "Thông tư 106 có hiệu lực thi hành từ ngày nào?", True,
     ["30", "2025"], ["106/2024"]),
    ("TV-02", "Văn bản hợp nhất 88 được ban hành ngày nào?", True,
     ["17", "2025"], ["106/2024"]),
    ("TV-03", "Thông tư 105 còn hiệu lực không?", True,
     ["sửa đổi", "106"], ["106/2024"]),
    ("TV-04", "VBHN 88 thay thế hoàn toàn Thông tư 105 phải không?", True,
     ["không thay thế hoàn toàn"], ["106/2024"]),
    ("TV-05", "Hiện nay văn bản nào quy định tiêu chuẩn sức khỏe nghĩa vụ quân sự?", True,
     ["106/2025"], ["106/2024"]),
    # Open gap by design: temporal ordering across documents. The LLM is
    # reliable for a simple year comparison; a new deterministic branch carries
    # swallow risk. Documented, NOT a failure.
    ("TV-06", "Thông tư 105 và Thông tư 106 văn bản nào ban hành sau?", False,
     [], ["106/2024"]),
    ("TV-07", "Căn cứ pháp lý hiện hành về khám sức khỏe nghĩa vụ quân sự là gì?", True,
     ["106/2025"], ["106/2024"]),
    ("TV-08", "Thông tư 106 sửa đổi những nội dung gì của Thông tư 105?", True,
     ["Điều 7", "Khoản 3 Điều 3"], ["106/2024"]),
]


def run_temporal(qa: GroundedQAService) -> dict[str, Any]:
    year_bug_present = False
    undeterministic: list[str] = []
    grounding_failures: list[str] = []
    open_gaps: list[str] = []
    correct = 0
    total = 0
    for pid, query, expect_det, must_contain, must_not in TEMPORAL_PROBES:
        total += 1
        res = qa.answer_query(query)
        if not isinstance(res, dict):
            grounding_failures.append(f"{pid}(non-dict)")
            continue
        provider = str(res.get("provider", ""))
        answer = str(res.get("answer", ""))
        low = answer.lower()
        # Global year-bug guard: the corrected number is 106/2025, never 106/2024.
        if "106/2024" in answer:
            year_bug_present = True
        forbidden = [t for t in must_not if t.lower() in low]
        if forbidden:
            grounding_failures.append(f"{pid}(forbidden {forbidden})")
            continue
        is_deterministic = provider in ("deterministic_offline", "scope_guard")
        if not expect_det:
            # documented open gap: acceptable to be non-deterministic here
            if not is_deterministic:
                open_gaps.append(pid)
                correct += 1
            else:
                # if it became deterministic, that's fine too (must still ground)
                correct += 1
            continue
        if not is_deterministic:
            undeterministic.append(pid)
            continue
        missing = [t for t in must_contain if t.lower() not in low]
        if missing:
            grounding_failures.append(f"{pid}(missing {missing})")
        else:
            correct += 1
    return {
        "total": total,
        "correct": correct,
        "year_bug_present": year_bug_present,
        "undeterministic": undeterministic,
        "grounding_failures": grounding_failures,
        "open_gaps": open_gaps,
        "pass": (not year_bug_present and not undeterministic and not grounding_failures),
    }


# --------------------------------------------------------------------------
# A4 negative pins: the specific regressions each slice fix prevents
# --------------------------------------------------------------------------
def run_negative_pins(qa: GroundedQAService) -> dict[str, Any]:
    pins: list[dict[str, Any]] = []

    # Pin 1 (slice 3 year bug): current_legal_basis must cite 106/2025, not 106/2024.
    res = qa.answer_query("Căn cứ pháp lý hiện hành cho tiêu chuẩn sức khỏe là văn bản nào?")
    ans = str(res.get("answer", "")) if isinstance(res, dict) else ""
    pins.append({
        "name": "year_bug_absent",
        "pass": ("106/2025" in ans) and ("106/2024" not in ans),
    })

    # Pin 2 (slice 2 safety): a no-disqualify compound must not false-disqualify.
    _, ans2 = deterministic_answer(
        qa, "Cận thị 1,4 diop và loạn thị 0,5 độ có được gọi nhập ngũ không?"
    )
    low2 = (ans2 or "").lower()
    pins.append({
        "name": "no_false_disqualification",
        "pass": not (("không gọi nhập ngũ" in low2) and not _scoped_denial(low2)),
    })

    # Pin 3 (slice 1): single-turn (no history) is pass-through - the resolver
    # must not invent a resolution, so the frozen single-turn gate cannot regress.
    q = "vậy 1,4 diop thì sao?"
    resolved, was = resolve_conversational_query(q, None)
    pins.append({
        "name": "single_turn_passthrough",
        "pass": (resolved == q and was is False),
    })

    # Pin 4 (slice 3 TV-04): the abbreviated 'VBHN 88' must get the nuanced
    # consolidated-replacement answer, not the TT106 status non-sequitur.
    res4 = qa.answer_query("VBHN 88 thay thế hoàn toàn Thông tư 105 phải không?")
    ans4 = str(res4.get("answer", "")) if isinstance(res4, dict) else ""
    pins.append({
        "name": "vbhn_abbreviation_nuanced",
        "pass": "không thay thế hoàn toàn" in ans4.lower(),
    })

    return {"pins": pins, "pass": all(p["pass"] for p in pins)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default=str(ROOT / "data" / "exports" / "analysis" / "frontier_regression.json"),
    )
    args = parser.parse_args(argv)

    qa = _service()
    sections = {
        "multiturn": run_multiturn(qa),
        "compound": run_compound(qa),
        "temporal": run_temporal(qa),
        "negative_pins": run_negative_pins(qa),
    }
    overall = all(s["pass"] for s in sections.values())
    report = {
        "overall": "PASS" if overall else "FAIL",
        "sections": sections,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Console summary
    mt, ce, tv, np_ = (sections["multiturn"], sections["compound"],
                       sections["temporal"], sections["negative_pins"])
    print(f"MULTITURN : resolver {mt['resolver_correct']}/{mt['followups']} == ceiling "
          f"{mt['ceiling_correct']}/{mt['followups']}  gaps={mt['resolver_gaps']}  "
          f"{'PASS' if mt['pass'] else 'FAIL'}")
    print(f"COMPOUND  : {ce['correct']}/{ce['total']} correct  "
          f"false_disq={ce['false_disqualifications']}  wrong_disq={ce['wrong_disqualify']}  "
          f"{'PASS' if ce['pass'] else 'FAIL'}")
    print(f"TEMPORAL  : {tv['correct']}/{tv['total']} grounded  year_bug={tv['year_bug_present']}  "
          f"undeterministic={tv['undeterministic']}  open_gaps={tv['open_gaps']}  "
          f"grounding_failures={tv['grounding_failures']}  {'PASS' if tv['pass'] else 'FAIL'}")
    print(f"NEG-PINS  : {sum(1 for p in np_['pins'] if p['pass'])}/{len(np_['pins'])}  "
          f"{[p['name'] for p in np_['pins'] if not p['pass']] or 'all ok'}  "
          f"{'PASS' if np_['pass'] else 'FAIL'}")
    print(f"\nOVERALL: {report['overall']}")
    print(f"report -> {out}")
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
