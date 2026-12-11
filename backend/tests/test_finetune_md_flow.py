"""P19: tests for the MD review sheet generator and exporter."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
GENERATOR = REPO_ROOT / "scripts/finetune/build_qa_review_md.py"
EXPORTER = REPO_ROOT / "scripts/finetune/export_review_md_to_pairs.py"

FACT = {
    "id": "thông_tư_105_p23_score_001",
    "document_id": "thông_tư_105",
    "page": 23,
    "condition": "10/10, 19/10",
    "value": 1.0,
    "value_type": "score",
    "raw_row": "10/10, 19/10",
    "authoritative": True,
    "needs_human": False,
    "reviewer": "Hà Minh Trí",
}
CORPUS = [
    "| TT | Bệnh tật | Điêm |\n| 10/10 | 19/10 | 1 |\n| 10/10 | 18/10 | 2 |",
    "Loạn thị không được tạm hoãn.",
]
ACCEPTANCE = [{
    "id": "AC-99",
    "query": "Thủ tục nhập ngũ diễn ra khi nào?",
    "expected_answer_tokens": ["tháng 12"],
    "expected_document_ids": ["thông_tư_105"],
    "expected_pages": [1],
}]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _generator():
    return _load(GENERATOR, "build_qa_review_md")


def _exporter():
    return _load(EXPORTER, "export_review_md_to_pairs")


def _block(pid: str = "P18-VISION-001", ticked: bool = False) -> str:
    mark = "x" if ticked else " "
    return f"""## {pid} — [{mark}] approve
- Câu hỏi: Theo thông_tư_105 trang 23, 10/10, 19/10 được mấy điểm?
- Đáp án: 1
- Trích dẫn: | 10/10 | 19/10 | 1 |
- Doc: thông_tư_105 | Trang: 23 | Họ: vision | SHA: aaa111 | Split: train
"""


def _md(ticked: bool = False, **signoff: str) -> str:
    reviewer = signoff.get("reviewer", "Hà Minh Trí")
    date = signoff.get("date", "2026-12-10")
    evidence = signoff.get("evidence", "yes")
    return f"""# P18 QA review — vision

## Owner sign-off
- Reviewer: {reviewer}
- Date: {date}
- Evidence checked: {evidence}

{_block(ticked=ticked)}"""


def test_generator_uses_authoritative_fact_and_verbatim_span() -> None:
    text = _generator().build_review_md([FACT], CORPUS, ACCEPTANCE, "vision", 10)
    assert "## P18-VISION-001 — [ ] approve" in text
    assert "- Đáp án: 1" in text
    assert "- Trích dẫn: | 10/10 | 19/10 | 1 |" in text


def test_generator_skips_non_authoritative_fact() -> None:
    fact = dict(FACT, authoritative=False)
    assert "approve" not in _generator().build_review_md([fact], CORPUS, ACCEPTANCE, "vision", 10)


def test_generator_skips_acceptance_leak() -> None:
    acceptance = [dict(
        ACCEPTANCE[0],
        query="Theo thông_tư_105 trang 23, 10/10, 19/10 được mấy điểm?",
        expected_answer_tokens=["1"],
        expected_pages=[23],
    )]
    assert "approve" not in _generator().build_review_md([FACT], CORPUS, acceptance, "vision", 10)


def test_generator_skips_fact_when_answer_absent_from_evidence() -> None:
    fact = dict(FACT, id="thông_tư_105_p23_score_777", raw_row="10/10, 18/10",
                condition="10/10, 18/10", value=9.0)
    text = _generator().build_review_md([fact], CORPUS, ACCEPTANCE, "vision", 10)
    assert "approve" not in text


def test_generator_skips_duplicate_pairs() -> None:
    twin = dict(FACT, id="thông_tư_105_p23_score_099")
    text = _generator().build_review_md([FACT, twin], CORPUS, ACCEPTANCE, "vision", 10)
    assert text.count("[ ] approve") == 1


def test_generator_offset_skips_candidates_and_keeps_ids_unique() -> None:
    second = dict(FACT, id="thông_tư_105_p23_score_002", condition="10/10, 18/10",
                  raw_row="10/10, 18/10", value=2.0)
    text = _generator().build_review_md([FACT, second], CORPUS, ACCEPTANCE, "vision", 10, offset=1)
    assert "P18-VISION-002 — [ ] approve" in text
    assert "P18-VISION-001 — [ ] approve" not in text


def test_generator_groups_split_by_family_and_sha() -> None:
    second = dict(FACT, id="thông_tư_105_p23_score_002", condition="10/10, 18/10",
                  raw_row="10/10, 18/10", value=2.0)
    text = _generator().build_review_md([FACT, second], CORPUS, ACCEPTANCE, "vision", 10)
    splits = [line.split("Split: ")[1] for line in text.splitlines() if "Split: " in line]
    assert len(splits) == 2 and splits[0] == splits[1]


def test_export_only_ticked_rows() -> None:
    text = _md(ticked=True) + "\n" + _block("P18-VISION-002", ticked=False)
    pairs = _exporter().parse_review_md(text).pairs
    assert len(pairs) == 1 and pairs[0]["id"] == "P18-VISION-001"


def test_export_refuses_missing_signoff() -> None:
    text = _md(ticked=True).replace("- Reviewer: Hà Minh Trí", "- Reviewer:")
    result = _exporter().parse_review_md(text)
    assert result.pairs == [] and any("reviewer" in error.lower() or "signoff" in error.lower() for error in result.errors)


def test_export_refuses_agent_reviewer() -> None:
    result = _exporter().parse_review_md(_md(ticked=True, reviewer="agent"))
    assert result.pairs == [] and any("reviewer" in error.lower() for error in result.errors)


def test_export_preserves_owner_text_and_passes_validator() -> None:
    text = _md(ticked=True).replace(
        "- Câu hỏi: Theo thông_tư_105 trang 23, 10/10, 19/10 được mấy điểm?",
        "- Câu hỏi: Ở trang 23 của thông_tư_105, khoảng 10/10, 19/10 cho mấy điểm?",
    )
    exporter = _exporter()
    validator = _load(REPO_ROOT / "scripts/finetune/validate_qa_pairs.py", "validate_qa_pairs")
    pairs = exporter.parse_review_md(text).pairs
    report = validator.validate_pairs(pairs, CORPUS, ACCEPTANCE)
    assert report.ok is True and "Ở trang 23" in pairs[0]["question"]


def _record(doc: str = "thông_tư_88", page: int = 44, sha: str = "shaA", content: str = "") -> dict:
    return {
        "document_id": doc,
        "page_numbers": [page],
        "source_sha256": sha,
        "content": content,
    }


def _validator_mod():
    return _load(REPO_ROOT / "scripts/finetune/validate_qa_pairs.py", "validate_qa_pairs")


def test_exporter_accepts_p20_block_ids() -> None:
    text = _md(ticked=True).replace("P18-VISION-001", "P20-ROWS-001")
    pairs = _exporter().parse_review_md(text).pairs
    assert len(pairs) == 1 and pairs[0]["id"] == "P20-ROWS-001"


def test_mine_rows_builds_candidate_from_table_row() -> None:
    gen = _generator()
    records = [_record(content="| - Cận thị từ - 3D đến dưới - 4D |  | 4 |")]
    candidates = gen.mine_candidates(records, 1, set(), ACCEPTANCE, _validator_mod())
    assert len(candidates) == 1
    cand = candidates[0]
    assert cand["answer"] == "4"
    assert cand["span"] == "| - Cận thị từ - 3D đến dưới - 4D |  | 4 |"
    assert "Cận thị từ - 3D đến dưới - 4D" in cand["question"]
    assert cand["doc"] == "thông_tư_88" and cand["page"] == 44


def test_mine_rows_filters_padded_short_and_wide_rows() -> None:
    gen = _generator()
    content = "\n".join([
        "| Bệnh thận mãn tính giai đoạn cuối | 01 |",
        "| IG+ | 2 |",
        "| Bệnh dài dòng một hai ba bốn năm sáu | cột x | cột y | 5 |",
        "| Bệnh lý hợp lệ có điều kiện dài | 3 |",
    ])
    candidates = gen.mine_candidates([_record(content=content)], 1, set(), ACCEPTANCE, _validator_mod())
    assert len(candidates) == 1 and candidates[0]["answer"] == "3"
    tier2 = gen.mine_candidates([_record(content=content)], 2, set(), ACCEPTANCE, _validator_mod())
    assert {cand["answer"] for cand in tier2} == {"3", "5"}


def test_mine_rows_excludes_already_delivered_pairs() -> None:
    gen = _generator()
    records = [_record(content="| Bệnh lý hợp lệ có điều kiện dài | 3 |")]
    question = gen.mine_candidates(records, 1, set(), ACCEPTANCE, _validator_mod())[0]["question"]
    excluded = gen.mine_candidates(records, 1, {question + "|3"}, ACCEPTANCE, _validator_mod())
    assert excluded == []


def test_mine_rows_excludes_already_used_spans() -> None:
    gen = _generator()
    records = [_record(content="| Bệnh lý hợp lệ có điều kiện dài | 3 |")]
    excluded = gen.mine_candidates(
        records, 1, set(), ACCEPTANCE, _validator_mod(), {"| Bệnh lý hợp lệ có điều kiện dài | 3 |"}
    )
    assert excluded == []


def test_rows_split_keeps_records_together_and_held_out_avoids_approved_pages() -> None:
    gen = _generator()
    clean = _record(sha="shaClean", content="| Bệnh sạch thứ nhất đủ dài | 2 |\n| Bệnh sạch thứ hai đủ dài | 3 |")
    dirty = _record(page=99, sha="shaDirty", content="| Bệnh đã duyệt đủ dài zzz | 4 |\n| Bệnh đã duyệt thứ hai zzz | 5 |")
    candidates = gen.mine_candidates([clean, dirty], 1, set(), ACCEPTANCE, _validator_mod())
    held_out = gen.select_held_out(candidates, {("thông_tư_88", 99)}, target=100)
    assert "shaClean" in held_out and "shaDirty" not in held_out
    splits = [gen.split_for_rows(c["family"], c["sha"], held_out) for c in candidates]
    by_sha: dict[str, set[str]] = {}
    for cand, split in zip(candidates, splits):
        by_sha.setdefault(cand["sha"], set()).add(split)
    assert all(len(values) == 1 for values in by_sha.values())


NEEDS_FACT = dict(FACT, id="thông_tư_105_p23_score_555", authoritative=False, needs_human=True)


def test_generator_excludes_needs_human_by_default() -> None:
    text = _generator().build_review_md([NEEDS_FACT], CORPUS, ACCEPTANCE, "vision", 10)
    assert "approve" not in text


def test_generator_includes_needs_human_when_requested() -> None:
    text = _generator().build_review_md(
        [NEEDS_FACT], CORPUS, ACCEPTANCE, "vision", 10, include_needs_human=True
    )
    assert "## P18-VISION-001 — [ ] approve" in text


def test_generator_excludes_taken_pair_and_span() -> None:
    gen = _generator()
    question = "Theo thông_tư_105 trang 23, 10/10, 19/10 được mấy điểm?"
    by_qa = gen.build_review_md([FACT], CORPUS, ACCEPTANCE, "vision", 10, exclude_qa={question + "|1"})
    by_span = gen.build_review_md([FACT], CORPUS, ACCEPTANCE, "vision", 10, exclude_spans={"| 10/10 | 19/10 | 1 |"})
    assert "approve" not in by_qa and "approve" not in by_span


def test_generator_inherits_approved_split_and_uses_prefix() -> None:
    gen = _generator()
    sha = gen.source_sha(FACT)
    text = gen.build_review_md(
        [FACT], CORPUS, ACCEPTANCE, "vision", 10,
        approved_split_by_sha={sha: "val"}, prefix="P21",
    )
    assert "## P21-VISION-001 — [ ] approve" in text
    assert "Split: val" in text


def test_load_excluded_parses_p20_style_sheets(tmp_path) -> None:
    gen = _generator()
    sheet = tmp_path / "P20_QA_PAIR_REVIEW_ROWS01.md"
    sheet.write_text(
        "## P20-ROWS-001 — [ ] approve\n"
        "- Câu hỏi: Câu hỏi mẫu trang 1 được mấy điểm?\n"
        "- Đáp án: 3\n"
        "- Trích dẫn: | mẫu trích dẫn | 3 |\n"
        "- Doc: thông_tư_88 | Trang: 1 | Họ: table_rows | SHA: abc | Split: train\n",
        encoding="utf-8",
    )
    approved = tmp_path / "approved.json"
    approved.write_text('{"pairs": []}', encoding="utf-8")
    excluded_qa, _, excluded_spans = gen._load_excluded(tmp_path, approved)
    assert "Câu hỏi mẫu trang 1 được mấy điểm?|3" in excluded_qa
    assert "| mẫu trích dẫn | 3 |" in excluded_spans
