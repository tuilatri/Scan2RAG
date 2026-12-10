"""P16 regression tests: the document-number rule and the signature decision.

Owner decisions (2026-12-10, drafts/plans/121026_04_draft/implementation_plan.md):
  D1  a document reference always reads "số"; OCR drops the "ố" ("s", "sô", "só")
      -> the rule is applied to the whole damage class (92 nodes per corpus),
         not only to the 5 rows ticked in P9_CLEAN_CORPUS_SAMPLES.md
  D2  the e-signature line keeps its text but gets the timestamp spacing fixed;
      that edit separates the glued number "202315" -> "2023 15", which the
      ingestion number lock correctly rejects -> the corrector must NOT touch it
      and the one-node patch lives in scripts/patch_signature_timestamp.py
"""

from __future__ import annotations

import collections
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from app.ingestion.vietnamese_corrector import PROTECTED_PHRASES, correct

DIGIT_RUN = re.compile(r"\d+(?:\.\d+)?")
REPO_ROOT = Path(__file__).resolve().parents[2]
RUNTIME_CORPUS = REPO_ROOT / "data" / "processed"
PATCH_SCRIPT = REPO_ROOT / "scripts" / "patch_signature_timestamp.py"
SIGNATURE_NODE_ID = "thông_tư_105_text_1"
OWNER_SIGNATURE_TARGET = "CHINHPHU.VN Thời gian ký: 12.12.2023 15:02:49 +07:00"
DAMAGED_SIGNATURE = "CHINHPHU.VNThờigian ký: 12.12.202315:02:49+07:00"

FIXTURE = Path(__file__).with_name("fixtures") / "p16_doc_number_rule.json"
CASES = json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"]


def _digit_runs(text: str) -> collections.Counter[str]:
    return collections.Counter(DIGIT_RUN.findall(text))


@pytest.mark.parametrize(
    ("damaged", "expected"),
    [
        ("Thông tư s 105/2023/TT-BQP ngày 06 tháng 12 năm 2023",
         "Thông tư số 105/2023/TT-BQP ngày 06 tháng 12 năm 2023"),
        ("Thông tư sô 148/2018/TT-BQP ngày 04 tháng 10 năm 2018",
         "Thông tư số 148/2018/TT-BQP ngày 04 tháng 10 năm 2018"),
        ("điều của Thông tư só 148/2018/TT-BQP ngày 04 tháng 10 năm 2018",
         "điều của Thông tư số 148/2018/TT-BQP ngày 04 tháng 10 năm 2018"),
        ("Nghị định s 01/2022/NĐ-CP ngày 30 tháng 11 năm 2022",
         "Nghị định số 01/2022/NĐ-CP ngày 30 tháng 11 năm 2022"),
        ("Thông tư liên tịch s 16/2016/TTLT-BYT-BQP",
         "Thông tư liên tịch số 16/2016/TTLT-BYT-BQP"),
    ],
)
def test_doc_number_rule_repairs_every_damage_form(damaged: str, expected: str) -> None:
    assert correct(damaged) == expected


def test_doc_number_rule_keeps_existing_so_untouched() -> None:
    text = "Thông tư số 105/2023/TT-BQP ngày 06 tháng 12 năm 2023"
    assert correct(text) == text


def test_doc_number_rule_needs_a_reference_number() -> None:
    """A bare "s" without an N/YYYY reference is not a document number."""
    assert correct("mục s 1 và điều s 2") == "mục s 1 và điều s 2"
    assert correct("điều 5/2020") == "điều 5/2020"


def test_doc_number_rule_never_changes_digits() -> None:
    text = "Thông tư s 37/2021/TT-BQP ngày 15 tháng 4 năm 2021"
    assert _digit_runs(correct(text)) == _digit_runs(text)


def test_doc_number_rule_is_idempotent() -> None:
    text = "Nghị định s 57/2022/NĐ-CP ngày 25 tháng 8 năm 2022"
    once = correct(text)
    assert correct(once) == once


def test_protected_phrases_are_untouched() -> None:
    for phrase in PROTECTED_PHRASES:
        assert correct(phrase) == phrase


def test_signature_line_is_not_touched_by_the_corrector() -> None:
    """D2: the signature timestamp is patched by a dedicated one-node script.

    The ingestion number lock rejects the glued "202315" -> "2023 15" split, so
    the corrector must leave the line alone instead of silently changing it.
    """
    damaged = "CHINHPHU.VN Thời gian ký: 12.12.202315:02:49+07:00"
    assert correct(damaged) == damaged
    assert OWNER_SIGNATURE_TARGET == "CHINHPHU.VN Thời gian ký: 12.12.2023 15:02:49 +07:00"


def test_rule_covers_the_owner_approved_damage_class() -> None:
    """All 98 damaged occurrences on 92 nodes are repaired (frozen fixture).

    The fixture is generated from the pre-P16 backup
    (``data/_backup/p16_20261210T134000Z/processed``) so the expectation does
    not depend on the mutable live corpus. The golden coverage therefore stays
    enforced even on a machine without the runtime corpus - only the live
    invariant test below is corpus-dependent.
    """
    pattern = re.compile(r"(?<![sốSố])(?<!\w)(s|sô|só)(\s+)(?=\d{1,4}/\d{4})")
    for case in CASES:
        fixed = pattern.sub(lambda match: "số" + match.group(2), case["before"])
        assert fixed == case["after"], case["node_id"]
        assert _digit_runs(fixed) == _digit_runs(case["before"]), case["node_id"]
    assert len(CASES) == 98
    assert len({case["node_id"] for case in CASES}) == 92
    forms = {form: sum(1 for case in CASES if case["damage_form"] == form) for form in ("s", "sô", "só")}
    assert forms == {"s": 80, "sô": 3, "só": 15}


@pytest.mark.skipif(not RUNTIME_CORPUS.is_dir(), reason="runtime corpus not available")
def test_runtime_corpus_has_no_remaining_doc_number_damage() -> None:
    """Post-apply invariant: the live corpus carries no damaged reference left."""
    pattern = re.compile(r"(?<![sốSố])(?<!\w)(s|sô|só)\s+(?=\d{1,4}/\d{4})")
    remaining: list[str] = []
    for path in sorted(RUNTIME_CORPUS.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        for node in payload.get("nodes") or []:
            if pattern.search(node.get("content") or ""):
                remaining.append(str(node.get("id")))
    assert remaining == []


def _write_processed(directory: Path, node_id: str, content: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "thông_tư_105.json"
    path.write_text(
        json.dumps({"nodes": [{"id": node_id, "content": content}]}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def _run_patch_script(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(PATCH_SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(REPO_ROOT),
    )


def test_patch_script_dry_run_writes_report_and_leaves_the_corpus_untouched(tmp_path) -> None:
    """Dry-run must produce an evidence file (QA v2 finding B1) and write nothing."""
    processed = tmp_path / "processed"
    corpus_file = _write_processed(processed, SIGNATURE_NODE_ID, DAMAGED_SIGNATURE)
    before = corpus_file.read_bytes()
    report_path = tmp_path / "patch_report.json"

    completed = _run_patch_script(
        "--dry-run",
        "--processed-dir",
        str(processed),
        "--report",
        str(report_path),
    )

    assert completed.returncode == 0, completed.stderr
    assert report_path.exists(), "dry-run must write an evidence report"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["mode"] == "dry-run"
    assert report["backup_dir"] is None
    assert report["totals"] == {"files": 1, "changes": 1, "violations": 0}
    assert report["violations"] == []
    change = report["changes"][0]
    assert change["node_id"] == SIGNATURE_NODE_ID
    assert change["new"] == OWNER_SIGNATURE_TARGET
    assert change["digit_runs_before"] == ["12.12", "202315", "02", "49", "07", "00"]
    assert change["digit_runs_after"] == ["12.12", "2023", "15", "02", "49", "07", "00"]
    assert corpus_file.read_bytes() == before


def test_patch_script_refuses_a_node_outside_the_approved_allowlist(tmp_path) -> None:
    """Only the owner-approved node may change; anything else is a refusal."""
    processed = tmp_path / "processed"
    corpus_file = _write_processed(processed, "thông_tư_88_text_1", DAMAGED_SIGNATURE)
    before = corpus_file.read_bytes()
    report_path = tmp_path / "patch_report.json"

    completed = _run_patch_script(
        "--dry-run",
        "--processed-dir",
        str(processed),
        "--report",
        str(report_path),
    )

    assert completed.returncode == 1
    assert report_path.exists(), "a refusal must also leave an evidence report"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["totals"] == {"files": 1, "changes": 0, "violations": 1}
    assert "not owner-approved" in report["violations"][0]
    assert corpus_file.read_bytes() == before
