# -*- coding: utf-8 -*-
"""Coverage map: how much of the Tier-A score table can the deterministic path answer?

Step 5 of the deterministic-first program (plan 122626_05). The graded sets
(frozen 78 + hard v1/v2/v3) prove the system on 147 curated questions; this
tool measures the WHOLE corpus table: for every Tier-A score row, does the
deterministic cascade return the correct score when a user asks about that
row in natural wording?

Method (read-only w.r.t. the running system):
  * probes are generated from each row's condition in two vocabularies -
    the cleaned label (``display_condition``, what a user would type) and the
    raw corpus label (matcher tolerance to leftover OCR garble);
  * each probe goes through ``GroundedQAService._medical_row_answer`` with
    mocked collaborators - the exact function the production cascade calls
    before any LLM, so ``None`` genuinely means "falls through to the LLM";
  * classification per probe: correct (answer states the row's score),
    wrong (answer states a different score), none (no deterministic answer);
  * rows that are table fragments (continuation cells, empty garble) are
    reported separately - a question built from them is not natural user
    wording, so they are not counted as gaps.

Usage:
    python scripts/coverage_map.py
        --out-json data/exports/analysis/coverage_map_report.json
        --out-md data/exports/analysis/coverage_map_report.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.grounding.row_index import _rows, display_condition  # noqa: E402
from app.services.qa_service import GroundedQAService  # noqa: E402

DOC_NAMES = {
    "thong_tu_105": "Thông tư 105",
    "thông_tư_105": "Thông tư 105",
    "thong_tu_88": "Thông tư 88",
    "thông_tư_88": "Thông tư 88",
    "thong_tu_106": "Thông tư 106",
    "thông_tư_106": "Thông tư 106",
}

# Natural user wordings; every template contains the row condition + score intent.
TEMPLATES = (
    "{cond} được tính mấy điểm?",
    "{cond} được cho mấy điểm?",
    "{cond} tính mấy điểm?",
    "Theo bảng phân loại sức khỏe, {cond} được mấy điểm?",
)

# Step 6: eligibility shape - how users actually ask about consequences.
# Clean vocabulary only (a garbled literal eligibility question is not natural
# user wording); the valid deterministic answer is the row-score template
# (score + "depends on the overall classification"), which is what the corpus
# grounding supports for a single disease.
ELIGIBILITY_TEMPLATES = (
    "{cond} có được gọi nhập ngũ không?",
    "Người bị {cond} có được gọi nhập ngũ không?",
    "{cond} có bị loại khỏi nghĩa vụ quân sự không?",
)

_FRAGMENT_STARTERS = ("+", "•", "*", "•")
_CONTINUATION_HEADS = {
    "va", "hoac", "hoac khong", "duoi", "tren", "mot so", "cac",
    "da", "chua", "khong", "co", "neu", "truong hop",
}


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"\s+", str(text).strip()) if t]


def is_fragment(condition: str, normalized: str) -> bool:
    """Table continuation cells / empty garble - not natural standalone questions."""
    raw = str(condition or "").strip()
    if not raw or raw.count("E") >= 4 and len(_tokens(raw)) <= 2:
        return True
    if raw[0] in _FRAGMENT_STARTERS:
        return True
    cleaned = display_condition(raw)
    toks = _tokens(cleaned)
    if len(toks) < 3:
        return True
    first = toks[0].lower().lstrip("-+•* ")
    if first in _CONTINUATION_HEADS:
        return True
    # Mostly-empty garble cells like " E E E E E".
    letters = re.sub(r"[^A-Za-zÀ-ỹđĐ]", "", cleaned)
    if len(letters) < 4:
        return True
    return False


def _service() -> GroundedQAService:
    return GroundedQAService(
        hybrid_searcher=Mock(), reranker=Mock(), model_router=Mock()
    )


def _answer_score(answer: tuple[str, str, str, int] | None) -> int | None:
    """Extract the stated score from a deterministic answer, if any."""
    if answer is None:
        return None
    text = str(answer[0])
    matches = re.findall(r"(\d+)\s*điểm", text)
    if not matches:
        return None
    # The row template states exactly one score; take the first.
    return int(matches[0])


def build_probes(row: dict[str, Any]) -> dict[str, list[tuple[str, str]]]:
    """Return {vocabulary: [(template_id, probe)]} for one row."""
    raw = str(row.get("condition") or "")
    cleaned = display_condition(raw)
    out: dict[str, list[tuple[str, str]]] = {"clean": [], "literal": []}
    for vocab, cond in (("clean", cleaned), ("literal", raw.strip())):
        if not cond.strip():
            continue
        for idx, template in enumerate(TEMPLATES, start=1):
            out[vocab].append((f"t{idx}", template.format(cond=cond)))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-json",
        default=str(ROOT / "data/exports/analysis/coverage_map_report.json"),
    )
    parser.add_argument(
        "--out-md",
        default=str(ROOT / "data/exports/analysis/coverage_map_report.md"),
    )
    args = parser.parse_args(argv)

    rows = _rows()
    service = _service()
    per_row: list[dict[str, Any]] = []
    summary: Counter[str] = Counter()
    by_doc: dict[str, Counter[str]] = defaultdict(Counter)
    by_vocab: dict[str, Counter[str]] = defaultdict(Counter)
    elig_by_doc: dict[str, Counter[str]] = defaultdict(Counter)
    elig_summary: Counter[str] = Counter()
    report_errors: list[str] = []
    wrong_examples: list[dict[str, Any]] = []
    none_examples: list[dict[str, Any]] = []
    elig_wrong_examples: list[dict[str, Any]] = []
    elig_gap_examples: list[dict[str, Any]] = []
    fragments: list[dict[str, Any]] = []
    # Step 9: semantic grouping by disease family (first content token of the
    # cleaned label) so coverage gaps can be read by chapter, not just by doc.
    by_family: dict[str, Counter[str]] = defaultdict(Counter)

    for row in rows:
        value = int(float(row.get("value")))
        fragment = is_fragment(row.get("condition"), row.get("normalized"))
        probes = build_probes(row)
        cleaned_label = display_condition(row.get("condition"))
        result: dict[str, Any] = {
            "document_id": row.get("document_id"),
            "page": row.get("page"),
            "condition": str(row.get("condition") or ""),
            "cleaned": cleaned_label,
            "value": value,
            "fragment": fragment,
            "probes": {},
        }
        for vocab, probe_list in probes.items():
            classifications = []
            for template_id, probe in probe_list:
                answer = service._medical_row_answer(probe)
                stated = _answer_score(answer)
                if stated is None:
                    cls = "none"
                elif stated == value:
                    cls = "correct"
                else:
                    cls = "wrong"
                classifications.append(cls)
                summary[f"{vocab}:{cls}"] += 1
                by_vocab[vocab][cls] += 1
            result["probes"][vocab] = classifications
        # Eligibility shape (step 6): clean vocabulary only. A special-rule
        # answer from the decision path (myopia/BMI/... thresholds) is valid,
        # not a gap - classified separately so it cannot mask matcher gaps.
        elig_results: list[str] = []
        for template in ELIGIBILITY_TEMPLATES:
            probe = template.format(cond=cleaned_label)
            try:
                decision = service._deterministic_decision_answer(probe)
            except Exception as exc:  # loud, counted, never swallowed silently
                elig_results.append("error")
                report_errors.append(f"{row.get('id') or row.get('condition')}: {exc!r}")
                decision = None
            if decision is not None:
                elig_results.append("special_rule")
                continue
            answer = service._medical_row_answer(probe)
            stated = _answer_score(answer)
            if stated is None:
                elig_results.append("none")
            elif stated == value:
                elig_results.append("correct")
            else:
                elig_results.append("wrong")
        result["eligibility_probes"] = elig_results
        for cls in elig_results:
            elig_summary[cls] += 1

        # Row-level verdict: worst case across clean probes (user-facing).
        clean = result["probes"].get("clean", [])
        if fragment:
            verdict = "fragment"
        elif clean and all(c == "correct" for c in clean):
            verdict = "covered"
        elif clean and any(c == "wrong" for c in clean):
            verdict = "wrong"
        elif clean:
            verdict = "partial"  # some wording matches, some falls through
        else:
            verdict = "none"
        result["verdict"] = verdict

        elig_clean = elig_results
        if fragment:
            elig_verdict = "fragment"
        elif elig_clean and all(c in ("correct", "special_rule") for c in elig_clean):
            elig_verdict = "covered"
        elif elig_clean and any(c == "wrong" for c in elig_clean):
            elig_verdict = "wrong"
        elif elig_clean:
            elig_verdict = "partial"
        else:
            elig_verdict = "none"
        result["eligibility_verdict"] = elig_verdict
        elig_by_doc[str(row.get("document_id"))][elig_verdict] += 1
        summary[f"elig_verdict:{elig_verdict}"] += 1
        family = (
            cleaned_label.split()[0].lower() if cleaned_label.split() else "(empty)"
        )
        by_family[family][elig_verdict] += 1
        by_family[family][f"score:{verdict}"] += 1
        summary[f"verdict:{verdict}"] += 1
        by_doc[str(row.get("document_id"))][verdict] += 1
        per_row.append(result)
        if verdict == "wrong" and len(wrong_examples) < 12:
            wrong_examples.append(
                {
                    "document_id": row.get("document_id"),
                    "page": row.get("page"),
                    "condition": result["cleaned"],
                    "value": value,
                    "probes": clean,
                }
            )
        if verdict in ("none", "partial") and len(none_examples) < 12:
            none_examples.append(
                {
                    "document_id": row.get("document_id"),
                    "page": row.get("page"),
                    "condition": result["cleaned"],
                    "value": value,
                    "verdict": verdict,
                }
            )
        if elig_verdict == "wrong" and len(elig_wrong_examples) < 12:
            elig_wrong_examples.append(
                {
                    "document_id": row.get("document_id"),
                    "page": row.get("page"),
                    "condition": result["cleaned"],
                    "value": value,
                    "probes": elig_results,
                }
            )
        if elig_verdict in ("none", "partial") and len(elig_gap_examples) < 12:
            elig_gap_examples.append(
                {
                    "document_id": row.get("document_id"),
                    "page": row.get("page"),
                    "condition": result["cleaned"],
                    "value": value,
                    "verdict": elig_verdict,
                    "probes": elig_results,
                }
            )
        if fragment:
            fragments.append(
                {
                    "document_id": row.get("document_id"),
                    "page": row.get("page"),
                    "condition": str(row.get("condition") or "")[:80],
                }
            )

    total = len(rows)
    counted = total - summary["verdict:fragment"]
    covered = summary["verdict:covered"]
    elig_covered = summary["elig_verdict:covered"]
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": "own-corpus probes through GroundedQAService._medical_row_answer (pre-LLM cascade step)",
        "total_rows": total,
        "fragment_rows": summary["verdict:fragment"],
        "standalone_rows": counted,
        "covered_rows": covered,
        "coverage_pct_of_standalone": round(100.0 * covered / counted, 1) if counted else None,
        "verdict_counts": dict(summary),
        "by_document": {k: dict(v) for k, v in sorted(by_doc.items())},
        "by_vocabulary": {k: dict(v) for k, v in sorted(by_vocab.items())},
        "wrong_examples": wrong_examples,
        "gap_examples": none_examples,
        "fragments": fragments,
        "by_family": {k: dict(v) for k, v in sorted(by_family.items())},
        "eligibility_shape": {
            "method": "3 clean-vocabulary templates per row; decision path checked first (special_rule), then the row path",
            "standalone_rows": counted,
            "covered_rows": elig_covered,
            "coverage_pct_of_standalone": round(100.0 * elig_covered / counted, 1) if counted else None,
            "verdict_counts": {
                k: v for k, v in sorted(summary.items()) if k.startswith("elig_verdict:")
            },
            "probe_counts": dict(sorted(elig_summary.items())),
            "by_document": {k: dict(v) for k, v in sorted(elig_by_doc.items())},
            "wrong_examples": elig_wrong_examples,
            "gap_examples": elig_gap_examples,
            "errors": report_errors,
        },
    }

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Markdown summary
    lines = [
        "# Coverage map — bản đồ phủ bảng điểm Tier-A",
        "",
        f"- Sinh lúc: {report['generated_at']}",
        f"- Tổng hàng: **{total}** (mảnh/phụ thuộc ngữ cảnh: {report['fragment_rows']}; câu hỏi độc lập: {counted})",
        f"- **Phủ (mọi cách diễn đạt sạch đều đúng điểm): {covered}/{counted} = {report['coverage_pct_of_standalone']}%**",
        f"- Wrong (đáp án sai điểm): {summary['verdict:wrong']}",
        f"- Partial (một số cách diễn đạt rơi LLM): {summary['verdict:partial']}",
        f"- None (mọi cách diễn đạt rơi LLM): {summary['verdict:none']}",
        "",
        "## Theo văn bản",
        "",
        "| Văn bản | covered | partial | none | wrong | fragment |",
        "|---|---|---|---|---|---|",
    ]
    for doc, counts in sorted(by_doc.items()):
        lines.append(
            f"| {doc} | {counts['covered']} | {counts['partial']} | {counts['none']} | {counts['wrong']} | {counts['fragment']} |"
        )
    lines += [
        "",
        "## Theo từ vựng probe (clean = chữ sạch người dùng gõ; literal = nhãn gốc corpus)",
        "",
        "| vocabulary | correct | wrong | none |",
        "|---|---|---|---|",
    ]
    for vocab in ("clean", "literal"):
        c = by_vocab.get(vocab, Counter())
        lines.append(f"| {vocab} | {c['correct']} | {c['wrong']} | {c['none']} |")
    lines += ["", "## Ví dụ wrong_row (nguy hiểm nhất)", ""]
    for ex in wrong_examples:
        lines.append(
            f"- {ex['document_id']} p{ex['page']} | điểm đúng {ex['value']} | {ex['condition'][:70]} | {ex['probes']}"
        )
    lines += ["", "## Ví dụ rơi xuống LLM (none/partial)", ""]
    for ex in none_examples:
        lines.append(
            f"- [{ex['verdict']}] {ex['document_id']} p{ex['page']} | {ex['value']} điểm | {ex['condition'][:70]}"
        )
    elig = report["eligibility_shape"]
    lines += [
        "",
        "## Shape eligibility (bước 6) - '{cond} có được gọi nhập ngũ không?' và 2 mẫu khác",
        "",
        f"- **Phủ: {elig['covered_rows']}/{elig['standalone_rows']} = {elig['coverage_pct_of_standalone']}%**",
        f"- Probe counts: {elig['probe_counts']}",
        "",
        "| Văn bản | covered | partial | none | wrong | special_rule rows | fragment |",
        "|---|---|---|---|---|---|---|",
    ]
    for doc, counts in sorted(elig_by_doc.items()):
        lines.append(
            f"| {doc} | {counts['covered']} | {counts['partial']} | {counts['none']} | {counts['wrong']} | - | {counts['fragment']} |"
        )
    if elig["wrong_examples"]:
        lines += ["", "### Ví dụ wrong (eligibility)", ""]
        for ex in elig["wrong_examples"]:
            lines.append(
                f"- {ex['document_id']} p{ex['page']} | điểm đúng {ex['value']} | {ex['condition'][:70]} | {ex['probes']}"
            )
    if elig["gap_examples"]:
        lines += ["", "### Ví dụ rơi xuống LLM (eligibility)", ""]
        for ex in elig["gap_examples"]:
            lines.append(
                f"- [{ex['verdict']}] {ex['document_id']} p{ex['page']} | {ex['value']} điểm | {ex['condition'][:70]} | {ex['probes']}"
            )
    if elig["errors"]:
        lines += ["", "### Errors", ""] + [f"- {e}" for e in elig["errors"][:10]]
    lines += [
        "",
        "## Theo họ bệnh (token đầu của nhãn sạch)",
        "",
        "| Token đầu | score:covered | score:fragment | elig:covered | elig:fragment |",
        "|---|---|---|---|---|",
    ]
    for family, counts in sorted(by_family.items()):
        lines.append(
            f"| {family} | {counts['score:covered']} | {counts['score:fragment']} "
            f"| {counts['covered']} | {counts['fragment']} |"
        )
    lines += ["", f"_Tất cả {len(fragments)} hàng mảnh được liệt kê trong JSON (trường `fragments`)._", ""]
    Path(args.out_md).write_text("\n".join(lines), encoding="utf-8")
    Path(args.out_md).write_text("\n".join(lines), encoding="utf-8")

    print(
        json.dumps(
            {
                "total_rows": total,
                "fragments": report["fragment_rows"],
                "standalone": counted,
                "covered": covered,
                "coverage_pct": report["coverage_pct_of_standalone"],
                "wrong": summary["verdict:wrong"],
                "partial": summary["verdict:partial"],
                "none": summary["verdict:none"],
                "eligibility": {
                    "covered": elig["covered_rows"],
                    "coverage_pct": elig["coverage_pct_of_standalone"],
                    "verdict_counts": elig["verdict_counts"],
                    "probe_counts": elig["probe_counts"],
                    "errors": len(elig["errors"]),
                },
                "out_json": str(out_json),
                "out_md": args.out_md,
            },
            ensure_ascii=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
