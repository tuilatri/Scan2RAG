"""P69 — unit tests for the owner-ruling-driven text-node patcher.

The tests never touch the real corpus: every layer, the evidence folder, the
backup root and the report folder are redirected to ``tmp_path``.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import patch_p69_text_nodes as tool  # noqa: E402

DOCUMENT = "thông_tư_test"
NODE_ID = "thông_tư_test_text_1"
OLD_TEXT = "Chn đoán xác định ≥ 5 điểm"
NEW_TEXT = "Chẩn đoán xác định ≥ 5 điểm"


@pytest.fixture()
def workspace(tmp_path, monkeypatch):
    """Build a three-layer corpus in tmp_path and redirect every tool path."""
    runtime_dir = tmp_path / "runtime"
    experiment_dir = tmp_path / "experiment"
    clean_file = tmp_path / "corpus_clean.jsonl"
    evidence_root = tmp_path / "vl18_evidence"
    backup_root = tmp_path / "backup"
    report_dir = tmp_path / "reports"
    for directory in (runtime_dir, experiment_dir, evidence_root, backup_root, report_dir):
        directory.mkdir(parents=True, exist_ok=True)

    node = {
        "id": NODE_ID,
        "content": OLD_TEXT,
        "page_number": 5,
        "breadcrumb": "Văn bản > Điều 1",
        "title": "Tiêu đề",
        "is_table": False,
        "metadata": {"source_tier": "A", "verification_status": "owner_manual_verified"},
    }
    for directory in (runtime_dir, experiment_dir):
        (directory / f"{DOCUMENT}.json").write_text(
            json.dumps({"nodes": [dict(node)]}, ensure_ascii=False), encoding="utf-8"
        )
    clean_record = dict(node)
    clean_record["source_sha256"] = tool.sha256_text(OLD_TEXT)
    clean_file.write_text(json.dumps(clean_record, ensure_ascii=False) + "\n", encoding="utf-8")

    page = evidence_root / DOCUMENT / "p005.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        "**Số 1: Chẩn đoán xác định ≥ 5 điểm**\n- Chẩn đoán xác định ≥ 5 điểm\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(tool, "RUNTIME_DIR", runtime_dir)
    monkeypatch.setattr(tool, "EXPERIMENT_DIR", experiment_dir)
    monkeypatch.setattr(tool, "CLEAN_FILE", clean_file)
    monkeypatch.setattr(tool, "EVIDENCE_ROOT", evidence_root)
    monkeypatch.setattr(tool, "BACKUP_ROOT", backup_root)
    monkeypatch.setattr(tool, "REPORT_DIR", report_dir)
    monkeypatch.setitem(tool.LAYER_PATHS, "runtime", runtime_dir)
    monkeypatch.setitem(tool.LAYER_PATHS, "experiment", experiment_dir)
    monkeypatch.setitem(tool.LAYER_PATHS, "clean", clean_file)
    return {
        "runtime": runtime_dir / f"{DOCUMENT}.json",
        "experiment": experiment_dir / f"{DOCUMENT}.json",
        "clean": clean_file,
        "evidence": page,
        "backup_root": backup_root,
        "report_dir": report_dir,
    }


def make_lot(**overrides) -> dict:
    entry = {
        "node_id": NODE_ID,
        "page": 5,
        "tier": "A",
        "vl_source": f"data/vl18_evidence/{DOCUMENT}/p005.md",
        "old_content_sha256": tool.sha256_text(OLD_TEXT),
        "new_content": NEW_TEXT,
        "new_content_sha256": tool.sha256_text(NEW_TEXT),
        "expect_in_layers": {"runtime": True, "experiment": True, "clean": True},
    }
    lot = {
        "id": "P69-T01",
        "lot": "test-lot",
        "document_id": DOCUMENT,
        "risk_class": "G2",
        "status": "approved",
        "owner_ruling_ref": "owner-ruling-test",
        "signed_by": "tester",
        "signed_at": "2026-12-17T00:00:00+00:00",
        "entries": [entry],
    }
    lot.update(overrides)
    return lot


def write_manifest(tmp_path, lot) -> Path:
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"version": 1, "lots": [lot]}, ensure_ascii=False), encoding="utf-8")
    return path


def test_unsigned_lot_is_skipped(workspace, tmp_path):
    lot = make_lot(status="pending", owner_ruling_ref="")
    manifest_path = write_manifest(tmp_path, lot)
    assert tool.main(["--manifest", str(manifest_path), "--lot", "P69-T01"]) == 0
    assert json.loads(workspace["runtime"].read_text(encoding="utf-8"))["nodes"][0]["content"] == OLD_TEXT


def test_approved_without_ruling_ref_is_refused(workspace, tmp_path):
    lot = make_lot(owner_ruling_ref="")
    manifest_path = write_manifest(tmp_path, lot)
    assert tool.main(["--manifest", str(manifest_path), "--lot", "P69-T01"]) == 2


def test_sha_mismatch_refuses_the_lot(workspace):
    lot = make_lot()
    lot["entries"][0]["old_content_sha256"] = tool.sha256_text("something else")
    problems = tool.validate_lot(lot)
    assert any("content changed" in problem for problem in problems)


def test_number_lock_refuses_a_changed_number(workspace):
    lot = make_lot()
    lot["entries"][0]["new_content"] = "Chẩn đoán xác định ≥ 7 điểm"
    problems = tool.validate_lot(lot)
    assert any("number-lock" in problem for problem in problems)


def test_marker_lock_refuses_garbled_content(workspace):
    lot = make_lot()
    lot["entries"][0]["new_content"] = "Chn đoán xác định ≥ 5 điểm"
    problems = tool.validate_lot(lot)
    assert any("mojibake" in problem for problem in problems)


def test_provenance_refuses_text_outside_the_vl_page(workspace):
    lot = make_lot()
    lot["entries"][0]["new_content"] = "Chẩn đoán xác định ≥ 5 điểm và thêm chữ lạ"
    problems = tool.validate_lot(lot)
    assert any("not literal" in problem for problem in problems)


def test_missing_node_in_a_declared_layer_refuses(workspace):
    lot = make_lot()
    lot["entries"][0]["expect_in_layers"]["clean"] = True
    workspace["clean"].write_text("", encoding="utf-8")
    problems = tool.validate_lot(lot)
    assert any("missing in layer 'clean'" in problem for problem in problems)


def test_declared_absent_but_present_refuses(workspace):
    lot = make_lot()
    lot["entries"][0]["expect_in_layers"]["experiment"] = False
    problems = tool.validate_lot(lot)
    assert any("declared absent" in problem for problem in problems)


def test_table_node_requires_the_allow_table_flag(workspace):
    runtime = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    runtime["nodes"][0]["is_table"] = True
    workspace["runtime"].write_text(json.dumps(runtime, ensure_ascii=False), encoding="utf-8")
    lot = make_lot()
    problems = tool.validate_lot(lot)
    assert any("--allow-table" in problem for problem in problems)


def test_table_shape_is_validated(workspace):
    runtime = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    runtime["nodes"][0]["is_table"] = True
    workspace["runtime"].write_text(json.dumps(runtime, ensure_ascii=False), encoding="utf-8")
    lot = make_lot()
    lot["entries"][0]["new_content"] = "| TT | Bệnh tật |\n| --- | --- |\n| 1 | Mắt | thêm cột |"
    problems = tool.validate_lot(lot, allow_table=True)
    assert any("table shape" in problem for problem in problems)


def test_apply_updates_the_three_layers_and_keeps_metadata(workspace, tmp_path):
    lot = make_lot()
    manifest_path = write_manifest(tmp_path, lot)
    assert tool.main(["--manifest", str(manifest_path), "--lot", "P69-T01", "--apply"]) == 0

    runtime = json.loads(workspace["runtime"].read_text(encoding="utf-8"))["nodes"][0]
    experiment = json.loads(workspace["experiment"].read_text(encoding="utf-8"))["nodes"][0]
    clean = json.loads(workspace["clean"].read_text(encoding="utf-8").splitlines()[0])

    for node in (runtime, experiment, clean):
        assert node["content"] == NEW_TEXT
        assert node["page_number"] == 5
        assert node["breadcrumb"] == "Văn bản > Điều 1"
        assert node["title"] == "Tiêu đề"
        assert node["metadata"]["source_tier"] == "A"
        assert node["metadata"]["verification_status"] == "owner_manual_verified"
    assert clean["source_sha256"] == tool.sha256_text(NEW_TEXT)
    assert list(workspace["backup_root"].iterdir())


def test_apply_is_idempotent(workspace, tmp_path):
    lot = make_lot()
    manifest_path = write_manifest(tmp_path, lot)
    assert tool.main(["--manifest", str(manifest_path), "--lot", "P69-T01", "--apply"]) == 0
    before = workspace["runtime"].read_bytes()
    assert tool.main(["--manifest", str(manifest_path), "--lot", "P69-T01", "--apply"]) == 0
    assert workspace["runtime"].read_bytes() == before


def test_dry_run_never_writes(workspace, tmp_path):
    lot = make_lot()
    manifest_path = write_manifest(tmp_path, lot)
    before = workspace["runtime"].read_bytes()
    assert tool.main(["--manifest", str(manifest_path), "--lot", "P69-T01"]) == 0
    assert workspace["runtime"].read_bytes() == before


def test_ruling_sheet_is_generated(workspace, tmp_path):
    lot = make_lot()
    manifest_path = write_manifest(tmp_path, lot)
    out = tmp_path / "sheet.md"
    assert tool.main(["--manifest", str(manifest_path), "--lot", "P69-T01", "--ruling-sheet", "--out", str(out)]) == 0
    sheet = out.read_text(encoding="utf-8")
    assert NODE_ID in sheet
    assert "owner_ruling_ref" in sheet
