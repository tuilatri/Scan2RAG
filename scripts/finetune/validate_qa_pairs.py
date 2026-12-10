"""Read-only validator for owner-approved QA pairs (P18 fine-tune pilot).

The pilot file is owned by the human reviewer. This script never edits pairs,
the corpus, the acceptance dataset or any index; it only reads them and writes
a separate evidence report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_CORPUS = ROOT / "data_experiments/qwen3.5-2b/data/finetune/corpus_clean.jsonl"
DEFAULT_ACCEPTANCE = ROOT / "scripts/acceptance_questions.json"

REQUIRED_FIELDS = (
    "id", "question", "answer", "evidence_span", "document_id", "page",
    "fact_family", "source_sha256", "reviewer", "review_date",
    "evidence_checked", "split",
)
STRING_FIELDS = {
    "id", "question", "answer", "evidence_span", "document_id",
    "fact_family", "source_sha256", "reviewer", "review_date", "split",
}
SPLITS = {"train", "val", "held_out"}
TOKEN_RE = re.compile(r"\w+", re.UNICODE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DAMAGED_RE = re.compile(
    r"(?<![sốSố])(?<!\w)(?:s|sô|só)\s+(?=\d{1,4}/\d{4})|\b202315\b"
)


@dataclass(frozen=True)
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)
    ok: bool = False


def norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def tokens(text: str) -> set[str]:
    return set(TOKEN_RE.findall(norm(text)))


def label(pair: dict[str, Any]) -> str:
    return str(pair.get("id") or "<no-id>")


def check_fields(pair: dict[str, Any], errors: list[str]) -> None:
    for name in REQUIRED_FIELDS:
        value = pair.get(name)
        if value is None or value == "" or value == [] or value == {}:
            errors.append(f"{label(pair)}: missing_field:{name}")
            continue
        if name in STRING_FIELDS and not isinstance(value, str):
            errors.append(f"{label(pair)}: missing_field:{name}")
        if name == "page" and not isinstance(value, int):
            errors.append(f"{label(pair)}: missing_field:page")
        if name == "evidence_checked" and not isinstance(value, bool):
            errors.append(f"{label(pair)}: missing_field:evidence_checked")
    if pair.get("split") not in SPLITS:
        errors.append(f"{label(pair)}: missing_field:split")


def check_review(pair: dict[str, Any], errors: list[str]) -> None:
    reviewer = str(pair.get("reviewer") or "").strip()
    if not reviewer or reviewer.casefold() in {"agent", "...", "[...]"}:
        errors.append(f"{label(pair)}: bad_reviewer")
    if not DATE_RE.fullmatch(str(pair.get("review_date") or "")):
        errors.append(f"{label(pair)}: bad_review_date")
    if pair.get("evidence_checked") is not True:
        errors.append(f"{label(pair)}: evidence_not_checked")


def check_evidence(pair: dict[str, Any], corpus_texts: list[str], errors: list[str]) -> None:
    span = pair.get("evidence_span")
    if not isinstance(span, str) or not span.strip():
        return
    norm_span = norm(span)
    if not any(norm_span in norm(text) for text in corpus_texts):
        errors.append(f"{label(pair)}: evidence_span_not_in_corpus")
        return
    if DAMAGED_RE.search(unicodedata.normalize("NFC", span)):
        errors.append(f"{label(pair)}: damaged_evidence")
    if not tokens(str(pair.get("answer") or "")) <= tokens(span):
        errors.append(f"{label(pair)}: answer_not_in_evidence")


def _same_answer(pair: dict[str, Any], question: dict[str, Any]) -> bool:
    expected = set()
    for token in question.get("expected_answer_tokens") or []:
        expected |= tokens(str(token))
    return bool(expected) and expected <= tokens(str(pair.get("answer") or ""))


def _same_source(pair: dict[str, Any], question: dict[str, Any]) -> bool:
    documents = {norm(str(doc)) for doc in (question.get("expected_document_ids") or [])}
    pages = {str(page) for page in (question.get("expected_pages") or [])}
    return (
        (not documents or norm(str(pair.get("document_id") or "")) in documents)
        and (not pages or str(pair.get("page")) in pages)
    )


def jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def check_acceptance(
    pair: dict[str, Any], acceptance: list[dict[str, Any]], errors: list[str]
) -> None:
    question = str(pair.get("question") or "")
    for item in acceptance:
        if not _same_answer(pair, item) or not _same_source(pair, item):
            continue
        reference = str(item.get("query") or "")
        if norm(question) == norm(reference):
            errors.append(f"{label(pair)}: acceptance_leak_exact")
        elif jaccard(tokens(question), tokens(reference)) >= 0.8:
            errors.append(f"{label(pair)}: acceptance_leak_paraphrase")


def check_duplicates(pairs: list[dict[str, Any]], errors: list[str]) -> None:
    seen: dict[str, str] = {}
    for pair in pairs:
        key = hashlib.sha256(
            f"{norm(str(pair.get('question') or ''))}|{norm(str(pair.get('answer') or ''))}".encode("utf-8")
        ).hexdigest()
        if key in seen:
            errors.append(f"{label(pair)}: duplicate_pair (first={seen[key]})")
        else:
            seen[key] = label(pair)


def check_splits(pairs: list[dict[str, Any]], errors: list[str]) -> None:
    groups: dict[tuple[str, str], str] = {}
    for pair in pairs:
        split = pair.get("split")
        if split not in {"train", "val"}:
            continue
        group = (str(pair.get("fact_family") or ""), str(pair.get("source_sha256") or ""))
        if group in groups and groups[group] != split:
            errors.append(f"{label(pair)}: train_val_group_leak (first={groups[group]})")
        else:
            groups[group] = split


def build_stats(pairs: list[dict[str, Any]]) -> dict[str, int]:
    stats = {
        "pairs": len(pairs),
        "refusal_examples": 0,
        "citation_format_examples": 0,
        "table_to_text_examples": 0,
        "train": 0,
        "val": 0,
        "held_out": 0,
    }
    for pair in pairs:
        question = str(pair.get("question") or "")
        answer = norm(str(pair.get("answer") or ""))
        if answer.startswith("không") or "từ chối" in answer:
            stats["refusal_examples"] += 1
        if any(token in norm(question) for token in ("trích dẫn", "nguồn", "văn bản nào")):
            stats["citation_format_examples"] += 1
        if "bảng" in norm(question) or "mấy điểm" in norm(question):
            stats["table_to_text_examples"] += 1
        split = pair.get("split")
        if split in stats:
            stats[split] += 1
        family = f"family_{pair.get('fact_family')}"
        stats[family] = stats.get(family, 0) + 1
    return stats


def validate_pairs(
    pairs: list[dict[str, Any]],
    corpus_texts: list[str],
    acceptance: list[dict[str, Any]],
) -> ValidationReport:
    errors: list[str] = []
    warnings: list[str] = []
    for pair in pairs:
        check_fields(pair, errors)
        check_review(pair, errors)
        check_evidence(pair, corpus_texts, errors)
        check_acceptance(pair, acceptance, errors)
    check_duplicates(pairs, errors)
    check_splits(pairs, errors)
    stats = build_stats(pairs)
    if stats["pairs"] < 500:
        warnings.append(f"pilot size {stats['pairs']} < 500 (full gate not reached)")
    for key in ("refusal_examples", "citation_format_examples", "table_to_text_examples"):
        if stats[key] == 0:
            warnings.append(f"no {key} in this batch")
    return ValidationReport(errors=errors, warnings=warnings, stats=stats, ok=not errors)


def load_corpus(path: Path) -> list[str]:
    texts: list[str] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            content = record.get("content")
            if isinstance(content, str) and content:
                texts.append(content)
    return texts


def write_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", delete=False, dir=path.parent, suffix=".tmp"
    )
    try:
        with handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(handle.name, path)
    except Exception:
        Path(handle.name).unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", required=True, help="owner-filled QA pair JSON")
    parser.add_argument("--corpus", default=str(DEFAULT_CORPUS), help="corpus_clean.jsonl")
    parser.add_argument("--acceptance", default=str(DEFAULT_ACCEPTANCE), help="55 frozen questions")
    parser.add_argument("--report", required=True, help="evidence JSON (never edits the inputs)")
    args = parser.parse_args()

    pairs = json.loads(Path(args.pairs).read_text(encoding="utf-8"))
    if isinstance(pairs, dict):
        pairs = pairs.get("pairs") or pairs.get("questions") or []
    acceptance_payload = json.loads(Path(args.acceptance).read_text(encoding="utf-8"))
    acceptance = acceptance_payload.get("questions", acceptance_payload)
    result = validate_pairs(pairs, load_corpus(Path(args.corpus)), acceptance)

    write_report(Path(args.report), {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "pairs_file": str(args.pairs),
        "corpus_file": str(args.corpus),
        "acceptance_file": str(args.acceptance),
        "ok": result.ok,
        "errors": result.errors,
        "warnings": result.warnings,
        "stats": result.stats,
    })
    print(f"pairs={result.stats.get('pairs', 0)} errors={len(result.errors)} warnings={len(result.warnings)} ok={result.ok}")
    print(f"report: {args.report}")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
