"""Export only the owner-approved rows of a Markdown review sheet to QA pairs (P19).

The sign-off block is enforced exactly like the P9 canonical review flow:
no reviewer / agent / bad date / evidence != yes means nothing is exported.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_MD = ROOT / "data_experiments/qwen3.5-2b/data/exports/analysis/P18_QA_PAIR_REVIEW.md"
DEFAULT_OUT = ROOT / "data_experiments/qwen3.5-2b/data/finetune/owner_qa_pairs_pilot.json"
DEFAULT_CORPUS = ROOT / "data_experiments/qwen3.5-2b/data/finetune/corpus_clean.jsonl"
DEFAULT_ACCEPTANCE = ROOT / "scripts/acceptance_questions.json"
DEFAULT_REPORT = ROOT / "data_experiments/qwen3.5-2b/data/finetune/owner_qa_pairs_pilot.report.json"

SIGN_RE = re.compile(r"^- (Reviewer|Date|Evidence checked):[^\S\r\n]*(.*)$", re.MULTILINE)
BLOCK_RE = re.compile(r"^## (P\d+-[A-Z]+-\d+) — \[([ x])\] approve\s*$", re.MULTILINE)
LABEL_RE = re.compile(r"^- (Câu hỏi|Đáp án|Trích dẫn|Doc):\s*(.*)$", re.MULTILINE)
DOC_RE = re.compile(
    r"^(.*?) \| Trang: (\d+) \| Họ: ([^|]+?) \| SHA: ([^|]+?) \| Split: (train|val|held_out)\s*$"
)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class ReviewParse:
    pairs: list[dict[str, Any]] = field(default_factory=list)
    skipped: int = 0
    signoff: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


def parse_review_md(text: str) -> ReviewParse:
    signoff = {key: value.strip() for key, value in SIGN_RE.findall(text)}
    errors: list[str] = []
    reviewer = signoff.get("Reviewer", "")
    if not reviewer or reviewer.casefold() in {"agent", "...", "[...]"}:
        errors.append("signoff: bad_reviewer")
    if not DATE_RE.fullmatch(signoff.get("Date", "")):
        errors.append("signoff: bad_review_date")
    if signoff.get("Evidence checked", "").casefold() != "yes":
        errors.append("signoff: evidence_not_checked")
    if errors:
        return ReviewParse(signoff=signoff, errors=errors)

    pairs: list[dict[str, Any]] = []
    skipped = 0
    blocks = list(BLOCK_RE.finditer(text))
    for index, match in enumerate(blocks):
        pair_id, mark = match.group(1), match.group(2)
        end = blocks[index + 1].start() if index + 1 < len(blocks) else len(text)
        if mark != "x":
            skipped += 1
            continue
        fields = dict(LABEL_RE.findall(text[match.end():end]))
        if not {"Câu hỏi", "Đáp án", "Trích dẫn", "Doc"} <= set(fields):
            errors.append(f"{pair_id}: missing_field in review block")
            continue
        meta = DOC_RE.match(fields["Doc"])
        if meta is None:
            errors.append(f"{pair_id}: bad_doc_line")
            continue
        doc, page, family, sha, split = meta.groups()
        pairs.append({
            "id": pair_id,
            "question": fields["Câu hỏi"].strip(),
            "answer": fields["Đáp án"].strip(),
            "evidence_span": fields["Trích dẫn"].strip(),
            "document_id": doc.strip(),
            "page": int(page),
            "fact_family": family.strip(),
            "source_sha256": sha.strip(),
            "reviewer": reviewer,
            "review_date": signoff["Date"],
            "evidence_checked": True,
            "split": split,
        })
    return ReviewParse(pairs=pairs, skipped=skipped, signoff=signoff, errors=errors)


def _validator():
    path = ROOT / "scripts/finetune/validate_qa_pairs.py"
    spec = importlib.util.spec_from_file_location("validate_qa_pairs", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", delete=False, dir=path.parent, suffix=".tmp"
    )
    try:
        with handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(handle.name, path)
    except Exception:
        Path(handle.name).unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--md", default=str(DEFAULT_MD))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--corpus", default=str(DEFAULT_CORPUS))
    parser.add_argument("--acceptance", default=str(DEFAULT_ACCEPTANCE))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    text = Path(args.md).read_text(encoding="utf-8")
    parsed = parse_review_md(text)
    print(f"parsed: exported={len(parsed.pairs)} skipped={parsed.skipped} errors={len(parsed.errors)}")
    for error in parsed.errors:
        print(f"  {error}")
    if parsed.errors:
        return 1

    validator = _validator()
    corpus_texts = validator.load_corpus(Path(args.corpus))
    acceptance_payload = json.loads(Path(args.acceptance).read_text(encoding="utf-8"))
    acceptance = acceptance_payload.get("questions", acceptance_payload)
    result = validator.validate_pairs(parsed.pairs, corpus_texts, acceptance)
    print(f"validation: ok={result.ok} errors={len(result.errors)} warnings={len(result.warnings)}")
    for error in result.errors:
        print(f"  {error}")

    if args.apply:
        out = Path(args.out)
        if out.exists():
            backup = out.with_suffix(f".{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.bak")
            backup.write_bytes(out.read_bytes())
            print(f"backup: {backup}")
        write_atomic(out, {"pairs": parsed.pairs})
        write_atomic(Path(args.report), {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "md_file": str(args.md),
            "ok": result.ok,
            "errors": result.errors,
            "warnings": result.warnings,
            "stats": result.stats,
        })
        print(f"WROTE: {out}")
    else:
        print("DRY-RUN: nothing written")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
