"""Page-level grounding check for the hard-question draft (read-only).

The frozen 78-question harness only checks that an expected token appears
*somewhere* in the cited documents. For a set whose expectations the owner has
not vetted yet that is far too weak: a token that exists on page 90 would pass
while the question points at page 23. This script checks the stronger claim -
the expected tokens (and the evidence span) actually live on the declared page -
and reports every gap instead of guessing a fix.

Usage:
    python scripts/verify_hard_questions.py
        [--dataset scripts/evaluation_hard_questions.json]
        [--out data/exports/analysis/hard_questions_grounding.json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"


def load_corpus() -> dict[str, dict[int, str]]:
    """document_id -> {page_number: concatenated node content}."""
    corpus: dict[str, dict[int, str]] = {}
    for path in sorted(PROCESSED.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        pages: dict[int, list[str]] = {}
        for node in data.get("nodes", []):
            try:
                page = int(node.get("page_number") or 0)
            except (TypeError, ValueError):
                continue
            pages.setdefault(page, []).append(str(node.get("content") or ""))
        corpus[path.stem] = {page: "\n".join(parts) for page, parts in pages.items()}
    return corpus


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", str(text).lower()).strip()


STRUCTURAL = "structural"


def check(question: dict[str, Any], corpus: dict[str, dict[int, str]]) -> list[str]:
    problems: list[str] = []
    qid = str(question.get("id"))
    docs = question.get("expected_document_ids") or []
    pages = question.get("expected_pages") or []
    tokens = question.get("expected_answer_tokens") or []

    if question.get("expect_refusal"):
        return problems
    if str(question.get("expectation_type") or "") == STRUCTURAL:
        # Article/section numbers live in the node STRUCTURE (ARTICLE/SECTION
        # levels), not in the page text, so a token check would always fail.
        # The question is still valuable; it simply needs a human to confirm.
        for doc in docs:
            if doc not in corpus:
                problems.append(f"{qid}: unknown document '{doc}'")
        problems.append(f"{qid}: structural expectation (needs human review, not machine-checkable)")
        return problems

    for doc in docs:
        if doc not in corpus:
            problems.append(f"{qid}: unknown document '{doc}'")

    known = [doc for doc in docs if doc in corpus]
    for page in pages:
        for doc in known:
            if int(page) not in corpus[doc]:
                problems.append(f"{qid}: page {page} not present in {doc}")

    for token in tokens:
        needle = normalise(token)
        if not needle:
            continue
        found_on_declared_page = any(
            needle in normalise(corpus[doc].get(int(page), ""))
            for doc in known
            for page in pages
        )
        if found_on_declared_page:
            continue
        # Fall back to "anywhere in the cited documents" and say so explicitly:
        # it is weaker than the declared page and must be reviewed by a human.
        found_anywhere = any(
            needle in normalise(text) for doc in known for text in corpus[doc].values()
        )
        if not found_anywhere:
            problems.append(f"{qid}: token '{token}' not found in {known or 'corpus'}")
        elif pages:
            problems.append(
                f"{qid}: token '{token}' is NOT on the declared page(s) {pages} "
                "(found elsewhere in the cited documents - review the page expectation)"
            )

    evidence = question.get("evidence") or {}
    span = str(evidence.get("span") or "")
    if span and not str(evidence.get("node_id") or ""):
        # Free-text evidence cannot be machine-checked; flag it for the owner.
        problems.append(f"{qid}: evidence is a free-text span (needs human review)")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "scripts" / "evaluation_hard_questions.json")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    payload = json.loads(args.dataset.read_text(encoding="utf-8"))
    questions = payload.get("questions") or []
    corpus = load_corpus()

    results = {str(q.get("id")): check(q, corpus) for q in questions}
    failures = {qid: problems for qid, problems in results.items() if problems}
    report = {
        "dataset": str(args.dataset),
        "status": payload.get("status"),
        "questions": len(questions),
        "clean": len(questions) - len(failures),
        "with_findings": len(failures),
        "categories": {
            category: sum(1 for q in questions if q.get("category") == category)
            for category in sorted({str(q.get("category")) for q in questions})
        },
        "findings": failures,
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
