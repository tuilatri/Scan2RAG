"""Tests for the hardened `scripts/correct_processed_text.py` runtime corrector (P13)."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for candidate in (ROOT, ROOT / "backend"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from scripts import correct_processed_text  # noqa: E402

DAMAGED = "Căn cứ Lut Sửa đổi, bổ sung mt s Điều ca 11 Lut v quân s"
FIXED = "Căn cứ Luật sửa đổi, bổ sung một số điều của 11 Luật về quân sự"


def _write_processed(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "thông_tư_68.json"
    payload = {
        "document_id": "thông_tư_68",
        "document_name": "Thông tư 68",
        "total_pages": 2,
        "nodes": [
            {
                "id": "thông_tư_68_text_14",
                "document_id": "thông_tư_68",
                "level": "TEXT",
                "title": "Căn cứ",
                "content": DAMAGED,
                "page_number": 1,
                "parent_id": None,
                "order": 1,
                "metadata": {"raw_content_backup": DAMAGED, "verification_status": "pending"},
            }
        ],
        "summary_stats": {},
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _run(monkeypatch, *args: str) -> int:
    monkeypatch.setattr(sys, "argv", ["correct_processed_text.py", *args])
    return correct_processed_text.main()


def test_dry_run_does_not_write(tmp_path, monkeypatch):
    processed = tmp_path / "processed"
    path = _write_processed(processed)
    before = path.read_bytes()

    assert _run(monkeypatch, "--processed-dir", str(processed), "--report", str(tmp_path / "r.json")) == 0
    assert path.read_bytes() == before

    report = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert report["mode"] == "dry-run"
    assert report["totals"]["changed_fields"] == 1
    assert report["totals"]["violations"] == 0
    assert report["signatures"][0]["count"] == 1


def test_apply_writes_once_and_is_idempotent(tmp_path, monkeypatch):
    processed = tmp_path / "processed"
    path = _write_processed(processed)
    report_path = tmp_path / "r.json"
    backup_dir = tmp_path / "backup"

    assert _run(
        monkeypatch,
        "--apply",
        "--processed-dir",
        str(processed),
        "--backup-dir",
        str(backup_dir),
        "--report",
        str(report_path),
    ) == 0

    payload = json.loads(path.read_text(encoding="utf-8"))
    node = payload["nodes"][0]
    assert node["content"] == FIXED
    assert node["id"] == "thông_tư_68_text_14"
    assert node["page_number"] == 1
    assert node["metadata"]["raw_content_backup"] == DAMAGED
    assert (backup_dir / "processed" / "thông_tư_68.json").exists()

    first_hash = path.read_bytes()
    assert _run(
        monkeypatch,
        "--apply",
        "--processed-dir",
        str(processed),
        "--backup-dir",
        str(backup_dir),
        "--report",
        str(report_path),
    ) == 0
    assert path.read_bytes() == first_hash
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["totals"]["changed_fields"] == 0


def test_number_lock_violation_blocks_write(tmp_path, monkeypatch):
    processed = tmp_path / "processed"
    path = _write_processed(processed)
    before = path.read_bytes()

    def _breaking_correct(text: str) -> str:
        return original_correct(text).replace("11", "12")

    original_correct = correct_processed_text.correct
    monkeypatch.setattr(correct_processed_text, "correct", _breaking_correct)

    with pytest.raises(SystemExit):
        _run(monkeypatch, "--apply", "--processed-dir", str(processed), "--report", str(tmp_path / "r.json"))

    assert path.read_bytes() == before


def test_only_content_and_title_are_rewritten(tmp_path, monkeypatch):
    processed = tmp_path / "processed"
    path = _write_processed(processed)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["nodes"][0]["title"] = "Điều ca 11"
    payload["nodes"][0]["metadata"]["source_tier"] = "vietnamocr_pdf"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    assert _run(
        monkeypatch,
        "--apply",
        "--processed-dir",
        str(processed),
        "--backup-dir",
        str(tmp_path / "backup"),
        "--report",
        str(tmp_path / "r.json"),
    ) == 0

    node = json.loads(path.read_text(encoding="utf-8"))["nodes"][0]
    assert node["title"] == "điều của 11"
    assert node["metadata"]["source_tier"] == "vietnamocr_pdf"


def test_rule_anchor_title_is_never_rewritten(tmp_path, monkeypatch):
    processed = tmp_path / "processed"
    path = _write_processed(processed)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["nodes"][0]["title"] = "ELIGIBILITY_LOAI_1_2_3"
    payload["nodes"][0]["metadata"]["rule_anchor"] = "ELIGIBILITY_LOAI_1_2_3"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    assert _run(
        monkeypatch,
        "--apply",
        "--processed-dir",
        str(processed),
        "--backup-dir",
        str(tmp_path / "backup"),
        "--report",
        str(tmp_path / "r.json"),
    ) == 0

    node = json.loads(path.read_text(encoding="utf-8"))["nodes"][0]
    assert node["title"] == "ELIGIBILITY_LOAI_1_2_3"
    assert node["content"] == FIXED


def test_sign_flip_is_blocked_even_when_the_digits_match(tmp_path, monkeypatch):
    """`-3D` -> `3D` keeps every digit: only the signed-value lock can see it."""
    processed = tmp_path / "processed"
    path = _write_processed(processed)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["nodes"][0]["content"] = "cận thị từ -3D đến dưới -4D"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    before = path.read_bytes()

    def _sign_flipping_correct(text: str) -> str:
        return original_correct(text).replace("-3D", "3D")

    original_correct = correct_processed_text.correct
    monkeypatch.setattr(correct_processed_text, "correct", _sign_flipping_correct)

    with pytest.raises(SystemExit):
        _run(monkeypatch, "--apply", "--processed-dir", str(processed), "--report", str(tmp_path / "r.json"))

    assert path.read_bytes() == before
    report = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert any("sign/order lock broken" in item for item in report["violations"])


def test_number_reordering_is_blocked(tmp_path, monkeypatch):
    """Swapping two numbers keeps the digit multiset but changes the meaning."""
    processed = tmp_path / "processed"
    path = _write_processed(processed)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["nodes"][0]["content"] = "điểm 10 và 19"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    before = path.read_bytes()

    def _swapping_correct(text: str) -> str:
        return original_correct(text).replace("10 và 19", "19 và 10")

    original_correct = correct_processed_text.correct
    monkeypatch.setattr(correct_processed_text, "correct", _swapping_correct)

    with pytest.raises(SystemExit):
        _run(monkeypatch, "--apply", "--processed-dir", str(processed), "--report", str(tmp_path / "r.json"))

    assert path.read_bytes() == before


def test_dry_run_never_overwrites_the_apply_evidence(tmp_path, monkeypatch):
    """The dry-run report has its own file (P13 QA finding)."""
    processed = tmp_path / "processed"
    _write_processed(processed)
    apply_report = tmp_path / "apply.json"

    assert _run(
        monkeypatch,
        "--apply",
        "--processed-dir",
        str(processed),
        "--backup-dir",
        str(tmp_path / "backup"),
        "--report",
        str(apply_report),
    ) == 0
    applied = json.loads(apply_report.read_text(encoding="utf-8"))
    assert applied["mode"] == "apply"
    assert applied["totals"]["changed_fields"] == 1

    dry_report = correct_processed_text.DRY_RUN_REPORT
    assert dry_report.name.endswith(".dryrun.json")
    assert dry_report != correct_processed_text.DEFAULT_REPORT
