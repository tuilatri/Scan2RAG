"""Build a Markdown review sheet of candidate QA pairs for the owner (P19).

Candidates come from authoritative canonical facts plus verbatim evidence lines
in corpus_clean.jsonl. The agent proposes; only the owner's ticks approve.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_FACTS = ROOT / "data/canonical/medical_scores.json"
DEFAULT_CORPUS = ROOT / "data_experiments/qwen3.5-2b/data/finetune/corpus_clean.jsonl"
DEFAULT_ACCEPTANCE = ROOT / "scripts/acceptance_questions.json"
DEFAULT_OUT = ROOT / "data_experiments/qwen3.5-2b/data/exports/analysis/P18_QA_PAIR_REVIEW.md"
DEFAULT_SHEETS_DIR = ROOT / "data_experiments/qwen3.5-2b/data/exports/analysis"
DEFAULT_APPROVED = ROOT / "drafts/p18/exports/owner_qa_pairs_approved.json"

HEADER = """# P18 QA review — {family}

> Agent SINH candidate từ {source_note}. Owner tick `[ ]` → `[x]`, sửa text ngay trong block nếu cần, rồi điền 3 dòng bên dưới. **Chỉ dòng `[x]` được export.**

## Owner sign-off
- Reviewer:
- Date:
- Evidence checked:

Sinh lúc {generated_at} · {count} candidate · family `{family}`. Không đụng corpus/index/canonical/acceptance; không train/upload.

"""

HEADER_ROWS = """# P20 QA review — table_rows

> Agent SINH candidate từ hàng bảng trong corpus thật. Owner tick `[ ]` → `[x]`, sửa text ngay trong block nếu cần, rồi điền 3 dòng bên dưới. **Chỉ dòng `[x]` được export.**

## Owner sign-off
- Reviewer:
- Date:
- Evidence checked:

Sinh lúc {generated_at} · {count} candidate · họ `table_rows`. Không đụng corpus/index/canonical/acceptance; không train/upload.

"""

ROWS_FAMILY = "table_rows"
_SCORE_RE = re.compile(r"^\d{1,2}$")
_PADDED_RE = re.compile(r"^0\d$")
_INDEX_CELL_RE = re.compile(r"^\d+(\.\d+)?$")


def _validator():
    path = ROOT / "scripts/finetune/validate_qa_pairs.py"
    spec = importlib.util.spec_from_file_location("validate_qa_pairs", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def fact_family(fact: dict[str, Any]) -> str:
    fact_id = str(fact.get("id") or "")
    if "p23_score" in fact_id:
        return "vision"
    if "p80_score" in fact_id:
        return "physical"
    if "table" in fact_id:
        return "disease_table"
    return "administrative"


def source_sha(fact: dict[str, Any]) -> str:
    key = f"{fact.get('document_id')}|{fact.get('page')}|{fact.get('evidence_image') or ''}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def split_for(family: str, sha: str) -> str:
    return "train" if int(hashlib.sha256(f"{family}|{sha}".encode("utf-8")).hexdigest()[:2], 16) < 204 else "val"


def answer_for(fact: dict[str, Any]) -> str:
    value = fact.get("value")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def question_for(fact: dict[str, Any]) -> str:
    return f"Theo {fact.get('document_id')} trang {fact.get('page')}, {fact.get('condition')} được mấy điểm?"


def evidence_line(raw_row: str, corpus_texts: list[str], answer: str, validator: Any) -> str | None:
    """Return a corpus line that carries the row fragments AND the answer tokens.

    The validator rejects a pair whose answer is absent from the evidence span
    (`answer_not_in_evidence`), so a line without the score is not usable.
    """
    parts = [part.strip() for part in raw_row.split(",") if part.strip()]
    if not parts:
        return None
    answer_tokens = validator.tokens(answer)
    for text in corpus_texts:
        for line in text.splitlines():
            if not all(part in line for part in parts):
                continue
            stripped = line.strip()
            if answer_tokens <= validator.tokens(stripped):
                return stripped
    return None


def _leaks(question: str, answer: str, doc: str, page: int, acceptance: list[dict],
           validator: Any) -> bool:
    q_tokens = validator.tokens(question)
    a_tokens = validator.tokens(answer)
    for item in acceptance:
        expected = set()
        for token in item.get("expected_answer_tokens") or []:
            expected |= validator.tokens(str(token))
        if not expected or not expected <= a_tokens:
            continue
        docs = {str(value) for value in (item.get("expected_document_ids") or [])}
        pages = {value for value in (item.get("expected_pages") or [])}
        if docs and doc not in docs:
            continue
        if pages and page not in pages:
            continue
        if validator.jaccard(q_tokens, validator.tokens(str(item.get("query") or ""))) >= 0.8:
            return True
    return False


def _row_condition(cells: list[str]) -> str:
    cond_cells = cells[:-1]
    if len(cells) >= 3 and _INDEX_CELL_RE.fullmatch(cond_cells[0] or ""):
        cond_cells = cond_cells[1:]
    return unicodedata.normalize("NFC", " ".join(cell for cell in cond_cells if cell).strip())


def mine_candidates(records: list[dict[str, Any]], tier: int, exclude_qa: set[str],
                    acceptance: list[dict[str, Any]], validator: Any,
                    exclude_spans: set[str] | None = None) -> list[dict[str, Any]]:
    """Mine QA candidates directly from corpus table rows (P20).

    A row qualifies when its last cell is the score; the row line itself is the
    verbatim evidence span. Tier 1 is strict (2-3 cells); Tier 2 also allows
    4 cells. Zero-padded scores are always excluded: in this corpus they are
    quantity/index cells, not scores, and their normalised answer would not
    appear in the span tokens.
    """
    max_cells = 3 if tier == 1 else 4
    mined: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in records:
        doc = str(record.get("document_id") or "")
        pages = record.get("page_numbers") or []
        if not doc or not pages:
            continue
        page = int(pages[0])
        sha = str(record.get("source_sha256") or "")
        for raw_line in str(record.get("content") or "").splitlines():
            line = raw_line.strip()
            if not line.startswith("|") or not line.endswith("|"):
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if not 2 <= len(cells) <= max_cells or not _SCORE_RE.fullmatch(cells[-1]):
                continue
            if _PADDED_RE.fullmatch(cells[-1]):
                continue
            score = int(cells[-1])
            if not 0 <= score <= 6:
                continue
            condition = _row_condition(cells)
            if len(condition) < 8 or sum(1 for ch in condition if ch.isalpha()) < 4:
                continue
            answer = str(score)
            if not validator.tokens(answer) <= validator.tokens(line):
                continue
            question = f"Theo {doc} trang {page}, {condition} được mấy điểm?"
            pair_key = f"{question}|{answer}"
            if exclude_spans and line in exclude_spans:
                continue
            if pair_key in exclude_qa or pair_key in seen:
                continue
            if _leaks(question, answer, doc, page, acceptance, validator):
                continue
            seen.add(pair_key)
            mined.append({
                "question": question, "answer": answer, "span": line,
                "doc": doc, "page": page, "family": ROWS_FAMILY, "sha": sha,
            })
    mined.sort(key=lambda cand: (cand["doc"], cand["page"], cand["sha"]))
    return mined


def select_held_out(candidates: list[dict[str, Any]], approved_pages: set[tuple[str, int]],
                    target: int = 100) -> set[str]:
    """Pick whole records for held_out until ~target rows, skipping approved pages."""
    if target <= 0:
        return set()
    counts: collections.Counter[str] = collections.Counter()
    pages_by_sha: dict[str, set[tuple[str, int]]] = {}
    for cand in candidates:
        counts[cand["sha"]] += 1
        pages_by_sha.setdefault(cand["sha"], set()).add((cand["doc"], cand["page"]))
    eligible = [sha for sha in counts if not pages_by_sha[sha] & approved_pages]
    eligible.sort(key=lambda sha: hashlib.sha256(f"{ROWS_FAMILY}|{sha}".encode("utf-8")).hexdigest())
    chosen: set[str] = set()
    total = 0
    for sha in eligible:
        chosen.add(sha)
        total += counts[sha]
        if total >= target:
            break
    return chosen


def split_for_rows(family: str, sha: str, held_out_shas: set[str]) -> str:
    if sha in held_out_shas:
        return "held_out"
    return split_for(family, sha)


def build_rows_review_md(candidates: list[dict[str, Any]], held_out_shas: set[str],
                         limit: int, offset: int = 0, id_prefix: str = "P20-ROWS",
                         id_base: int = 0) -> str:
    blocks = [
        _block(
            f"{id_prefix}-{id_base + index + 1:03d}", cand["question"], cand["answer"], cand["span"],
            cand["doc"], cand["page"], cand["family"], cand["sha"],
            split_for_rows(cand["family"], cand["sha"], held_out_shas),
        )
        for index, cand in enumerate(candidates[offset: offset + limit])
    ]
    generated_at = datetime.now(timezone.utc).isoformat()
    return HEADER_ROWS.format(generated_at=generated_at, count=len(blocks)) + "\n".join(blocks)


def _block(pid: str, question: str, answer: str, span: str, doc: str, page: int,
           family: str, sha: str, split: str) -> str:
    return (
        f"## {pid} — [ ] approve\n"
        f"- Câu hỏi: {question}\n"
        f"- Đáp án: {answer}\n"
        f"- Trích dẫn: {span}\n"
        f"- Doc: {doc} | Trang: {page} | Họ: {family} | SHA: {sha} | Split: {split}\n"
    )


def build_review_md(facts: list[dict[str, Any]], corpus_texts: list[str],
                    acceptance: list[dict[str, Any]], family: str, limit: int,
                    offset: int = 0, *, include_needs_human: bool = False,
                    exclude_qa: set[str] | None = None, exclude_spans: set[str] | None = None,
                    approved_split_by_sha: dict[str, str] | None = None,
                    prefix: str = "P18", id_base: int = 0,
                    source_note: str = "fact authoritative + corpus thật") -> str:
    validator = _validator()
    blocks: list[str] = []
    emitted = 0
    seen: set[str] = set()
    for fact in facts:
        if len(blocks) >= limit:
            break
        if fact.get("authoritative") is not True and not (
            include_needs_human and fact.get("needs_human") is True
        ):
            continue
        if family != "all" and fact_family(fact) != family:
            continue
        answer = answer_for(fact)
        span = evidence_line(str(fact.get("raw_row") or ""), corpus_texts, answer, validator)
        if span is None:
            continue
        if exclude_spans and span in exclude_spans:
            continue
        question = question_for(fact)
        doc = str(fact.get("document_id") or "")
        page = int(fact.get("page") or 0)
        if _leaks(question, answer, doc, page, acceptance, validator):
            continue
        pair_key = f"{question}|{answer}"
        if exclude_qa and pair_key in exclude_qa:
            continue
        if pair_key in seen:
            continue
        seen.add(pair_key)
        sha = source_sha(fact)
        if emitted < offset:
            emitted += 1
            continue
        actual_family = fact_family(fact)
        split = split_for(actual_family, sha)
        if approved_split_by_sha and sha in approved_split_by_sha:
            split = approved_split_by_sha[sha]
        blocks.append(_block(
            f"{prefix}-{family.upper()}-{id_base + emitted + 1:03d}", question, answer, span,
            doc, page, actual_family, sha, split,
        ))
        emitted += 1
    generated_at = datetime.now(timezone.utc).isoformat()
    return HEADER.format(
        family=family, generated_at=generated_at, count=len(blocks), source_note=source_note
    ) + "\n".join(blocks)


def _load_acceptance(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload.get("questions", payload)


def _load_excluded(sheets_dir: Path, approved_path: Path) -> tuple[set[str], set[tuple[str, int]], set[str]]:
    excluded: set[str] = set()
    excluded_spans: set[str] = set()
    for sheet in sorted(sheets_dir.glob("*QA_PAIR_REVIEW*.md")):
        blocks = re.split(r"^## P\d+-", sheet.read_text(encoding="utf-8"), flags=re.MULTILINE)
        for block in blocks[1:]:
            question = re.search(r"^- Câu hỏi: (.*)$", block, re.MULTILINE)
            answer = re.search(r"^- Đáp án: (.*)$", block, re.MULTILINE)
            span = re.search(r"^- Trích dẫn: (.*)$", block, re.MULTILINE)
            if question and answer:
                excluded.add(question.group(1).strip() + "|" + answer.group(1).strip())
            if span:
                excluded_spans.add(span.group(1).strip())
    approved_pages: set[tuple[str, int]] = set()
    if approved_path.exists():
        for pair in json.loads(approved_path.read_text(encoding="utf-8")).get("pairs", []):
            excluded.add(pair["question"] + "|" + pair["answer"])
            excluded_spans.add(str(pair["evidence_span"]).strip())
            approved_pages.add((str(pair["document_id"]), int(pair["page"])))
    return excluded, approved_pages, excluded_spans


def _approved_split_map(approved_path: Path) -> dict[str, str]:
    if not approved_path.exists():
        return {}
    votes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for pair in json.loads(approved_path.read_text(encoding="utf-8")).get("pairs", []):
        votes[str(pair["source_sha256"])][str(pair["split"])] += 1
    return {sha: counter.most_common(1)[0][0] for sha, counter in votes.items()}


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", delete=False, dir=path.parent, suffix=".tmp"
    )
    try:
        with handle:
            handle.write(text)
        os.replace(handle.name, path)
    except Exception:
        Path(handle.name).unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--facts", default=str(DEFAULT_FACTS))
    parser.add_argument("--corpus", default=str(DEFAULT_CORPUS))
    parser.add_argument("--acceptance", default=str(DEFAULT_ACCEPTANCE))
    parser.add_argument("--family", default="vision")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--offset", type=int, default=0, help="skip this many eligible candidates (batch numbering)")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--force", action="store_true", help="overwrite a sheet that already has ticks")
    parser.add_argument("--source", choices=["facts", "rows"], default="facts")
    parser.add_argument("--tier", type=int, choices=[1, 2], default=1)
    parser.add_argument("--records", default=str(DEFAULT_CORPUS))
    parser.add_argument("--sheets-dir", default=str(DEFAULT_SHEETS_DIR))
    parser.add_argument("--approved", default=str(DEFAULT_APPROVED))
    parser.add_argument("--include-needs-human", action="store_true",
                        help="facts mode: also accept needs_human facts (P21)")
    parser.add_argument("--exclude-approved", action="store_true",
                        help="facts mode: exclude pairs/spans already delivered or approved")
    parser.add_argument("--prefix", default="P18", help="block ID prefix for facts mode (e.g. P21)")
    parser.add_argument("--id-prefix", default="P20-ROWS", help="block ID prefix for rows mode")
    parser.add_argument("--id-base", type=int, default=0,
                        help="ID numbering base when exclusion paginates sequential waves")
    parser.add_argument("--held-out-target", type=int, default=100,
                        help="rows mode: held_out rows to reserve (0 disables pre-assignment)")
    args = parser.parse_args()

    if args.source == "rows":
        acceptance = _load_acceptance(Path(args.acceptance))
        records = []
        with Path(args.records).open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    records.append(json.loads(line))
        excluded_qa, approved_pages, excluded_spans = _load_excluded(Path(args.sheets_dir), Path(args.approved))
        candidates = mine_candidates(records, args.tier, excluded_qa, acceptance, _validator(), excluded_spans)
        held_out = select_held_out(candidates, approved_pages, args.held_out_target)
        text = build_rows_review_md(candidates, held_out, args.limit, args.offset, args.id_prefix, args.id_base)
        print(f"rows pool: {len(candidates)} | held_out records: {len(held_out)}")
    else:
        facts_payload = json.loads(Path(args.facts).read_text(encoding="utf-8"))
        facts = facts_payload if isinstance(facts_payload, list) else facts_payload.get("facts", [])
        corpus_texts = []
        with Path(args.corpus).open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    corpus_texts.append(str(json.loads(line).get("content") or ""))
        acceptance = _load_acceptance(Path(args.acceptance))
        excluded_qa = excluded_spans = None
        split_map = None
        if args.exclude_approved:
            excluded_qa, _, excluded_spans = _load_excluded(Path(args.sheets_dir), Path(args.approved))
            split_map = _approved_split_map(Path(args.approved))
        source_note = (
            "fact needs_human (canonical thí nghiệm) — CHƯA duyệt, đối chiếu đáp án với trích dẫn"
            if args.include_needs_human else "fact authoritative + corpus thật"
        )
        text = build_review_md(
            facts, corpus_texts, acceptance, args.family, args.limit, args.offset,
            include_needs_human=args.include_needs_human, exclude_qa=excluded_qa,
            exclude_spans=excluded_spans, approved_split_by_sha=split_map,
            prefix=args.prefix, id_base=args.id_base, source_note=source_note,
        )
    out = Path(args.out)
    if out.exists() and "[x] approve" in out.read_text(encoding="utf-8") and not args.force:
        print(f"REFUSED: {out} already has owner ticks; use --force with a backup")
        return 1
    if args.apply:
        if out.exists():
            backup = out.with_suffix(f".{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.bak")
            backup.write_bytes(out.read_bytes())
            print(f"backup: {backup}")
        write_atomic(out, text)
        print(f"WROTE: {out} | candidates={text.count('[ ] approve')}")
    else:
        print(f"DRY-RUN: would write {out} | candidates={text.count('[ ] approve')}")
        print("\n".join(text.splitlines()[:12]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
