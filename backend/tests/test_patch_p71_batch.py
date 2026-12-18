"""P71.2 - unit tests for the batch mode of the text-node patcher.

The batch applies every **signed** lot of one document, one transaction and
one backup per lot, and stops at the first refused lot. Every test runs on a
three-layer corpus in ``tmp_path``; the real corpus is never touched.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import patch_p69_text_nodes as tool  # noqa: E402

DOCUMENT = "thông_tư_test"
OTHER_DOCUMENT = "thông_tư_khác"
OLD_TEXT = "Chn đoán xác định ≥ 5 điểm"
NEW_TEXT = "Chẩn đoán xác định ≥ 5 điểm"
OLD_TEXT_2 = "Yêu cầu che mt khi đọc"
NEW_TEXT_2 = "Yêu cầu che mắt khi đọc"


def _node(node_id: str, content: str, page: int = 5) -> dict:
    return {
        "id": node_id,
        "content": content,
        "page_number": page,
        "breadcrumb": "Văn bản > Điều 1",
        "title": "Tiêu đề",
        "is_table": False,
        "metadata": {"source_tier": "A", "verification_status": "owner_manual_verified"},
    }


def _entry(node_id: str, old: str, new: str, page: int = 5) -> dict:
    return {
        "node_id": node_id,
        "page": page,
        "tier": "A",
        "vl_source": f"data/vl18_evidence/{DOCUMENT}/p{page:03d}.md",
        "old_content_sha256": tool.sha256_text(old),
        "new_content": new,
        "new_content_sha256": tool.sha256_text(new),
        "expect_in_layers": {"runtime": True, "experiment": True, "clean": True},
    }


def _lot(lot_id: str, entries: list[dict], signed: bool = True, document_id: str = DOCUMENT) -> dict:
    return {
        "id": lot_id,
        "lot": f"{document_id}-p5-{lot_id}",
        "document_id": document_id,
        "risk_class": "G1",
        "status": "approved" if signed else "pending",
        "owner_ruling_ref": "owner-ruling-test" if signed else "",
        "signed_by": "owner" if signed else "",
        "signed_at": "2026-12-18T00:00:00+00:00" if signed else "",
        "entries": entries,
    }


@pytest.fixture()
def workspace(tmp_path, monkeypatch):
    runtime_dir = tmp_path / "runtime"
    experiment_dir = tmp_path / "experiment"
    clean_file = tmp_path / "corpus_clean.jsonl"
    evidence_root = tmp_path / "vl18_evidence"
    backup_root = tmp_path / "backup"
    report_dir = tmp_path / "reports"
    for directory in (runtime_dir, experiment_dir, evidence_root, backup_root, report_dir):
        directory.mkdir(parents=True, exist_ok=True)

    nodes = [
        _node(f"{DOCUMENT}_text_1", OLD_TEXT),
        _node(f"{DOCUMENT}_text_2", OLD_TEXT_2),
        _node(f"{OTHER_DOCUMENT}_text_1", OLD_TEXT),
    ]
    for directory in (runtime_dir, experiment_dir):
        (directory / f"{DOCUMENT}.json").write_text(
            json.dumps({"nodes": nodes}, ensure_ascii=False), encoding="utf-8"
        )
    clean_file.write_text(
        "\n".join(json.dumps(node, ensure_ascii=False) for node in nodes) + "\n", encoding="utf-8"
    )

    page = evidence_root / DOCUMENT / "p005.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        "**Số 1: Chẩn đoán xác định ≥ 5 điểm**\n- Yêu cầu che mắt khi đọc\n",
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
        "tmp": tmp_path,
    }


def _write_manifest(workspace, lots: list[dict], name: str = "manifest.json") -> Path:
    path = workspace["tmp"] / name
    path.write_text(json.dumps({"version": 1, "lots": lots}, ensure_ascii=False), encoding="utf-8")
    return path


def _manifest_with_two_lots(workspace, second_signed: bool = True) -> Path:
    return _write_manifest(
        workspace,
        [
            _lot(
                "P71-G1-TTTEST-001",
                [_entry(f"{DOCUMENT}_text_1", OLD_TEXT, NEW_TEXT)],
            ),
            _lot(
                "P71-G1-TTTEST-002",
                [_entry(f"{DOCUMENT}_text_2", OLD_TEXT_2, NEW_TEXT_2)],
                signed=second_signed,
            ),
        ],
    )


def test_batch_dry_run_writes_nothing(workspace):
    manifest_path = _manifest_with_two_lots(workspace)
    before = hashlib.sha256(workspace["runtime"].read_bytes()).hexdigest()
    exit_code = tool.main(
        ["--manifest", str(manifest_path), "--batch", DOCUMENT]
    )
    assert exit_code == 0
    assert hashlib.sha256(workspace["runtime"].read_bytes()).hexdigest() == before
    assert not list(workspace["backup_root"].glob("p69_*"))
    assert not list(workspace["report_dir"].glob("*.json"))


def test_batch_applies_only_the_signed_lots(workspace):
    manifest_path = _manifest_with_two_lots(workspace, second_signed=False)
    exit_code = tool.main(
        ["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply"]
    )
    assert exit_code == 0
    data = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    contents = {node["id"]: node["content"] for node in data["nodes"]}
    assert contents[f"{DOCUMENT}_text_1"] == NEW_TEXT
    assert contents[f"{DOCUMENT}_text_2"] == OLD_TEXT_2


def test_batch_stops_at_the_first_refused_lot(workspace):
    manifest_path = _manifest_with_two_lots(workspace)
    # the first lot points at a node that does not exist in the corpus
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["lots"][0]["entries"][0]["node_id"] = f"{DOCUMENT}_text_missing"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    exit_code = tool.main(
        ["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply"]
    )
    assert exit_code == 2
    data = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    contents = {node["id"]: node["content"] for node in data["nodes"]}
    # the second lot must not be applied after the first one was refused
    assert contents[f"{DOCUMENT}_text_2"] == OLD_TEXT_2


def test_batch_writes_one_backup_and_one_report_per_lot(workspace):
    manifest_path = _manifest_with_two_lots(workspace)
    tool.main(["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply"])
    backups = list(workspace["backup_root"].glob("p69_*"))
    assert len(backups) == 2
    lot_reports = list(workspace["report_dir"].glob("p71_patch_P71-G1-TTTEST-*.json"))
    assert len(lot_reports) == 2
    slug = tool.document_slug(DOCUMENT)
    batch_reports = list(workspace["report_dir"].glob(f"p71_patch_{slug}_batch*.json"))
    assert len(batch_reports) == 1
    batch = json.loads(batch_reports[0].read_text(encoding="utf-8"))
    assert batch["applied"] == ["P71-G1-TTTEST-001", "P71-G1-TTTEST-002"]


def test_resume_skips_an_already_applied_lot(workspace):
    manifest_path = _manifest_with_two_lots(workspace)
    tool.main(["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply"])
    backups_before = len(list(workspace["backup_root"].glob("p69_*")))

    exit_code = tool.main(
        ["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply", "--resume"]
    )
    assert exit_code == 0
    assert len(list(workspace["backup_root"].glob("p69_*"))) == backups_before
    reports = sorted(workspace["report_dir"].glob(f"p71_patch_{tool.document_slug(DOCUMENT)}_batch*.json"))
    last = json.loads(reports[-1].read_text(encoding="utf-8"))
    assert last["already_applied"] == ["P71-G1-TTTEST-001", "P71-G1-TTTEST-002"]
    assert last["applied"] == []


def test_manifest_switch_never_touches_the_default_manifest(workspace):
    default_manifest = REPO_ROOT / "docs" / "quality" / "p69_text_patch_manifest.json"
    before = hashlib.sha256(default_manifest.read_bytes()).hexdigest()
    manifest_path = _manifest_with_two_lots(workspace)
    tool.main(["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply"])
    assert hashlib.sha256(default_manifest.read_bytes()).hexdigest() == before


def test_number_lock_survives_the_batch(workspace):
    manifest_path = _manifest_with_two_lots(workspace)
    tool.main(["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply"])
    data = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    for node in data["nodes"]:
        if node["id"] == f"{DOCUMENT}_text_1":
            assert tool.number_multiset(node["content"]) == tool.number_multiset(OLD_TEXT)


def test_a_stale_sha_is_refused(workspace):
    manifest_path = _manifest_with_two_lots(workspace)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["lots"][0]["entries"][0]["old_content_sha256"] = tool.sha256_text("nội dung khác")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    exit_code = tool.main(
        ["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply"]
    )
    assert exit_code == 2
    data = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    contents = {node["id"]: node["content"] for node in data["nodes"]}
    assert contents[f"{DOCUMENT}_text_1"] == OLD_TEXT


def test_a_pending_lot_can_never_be_applied(workspace):
    """A lot the owner has not signed stays untouched (P71.1.8)."""
    manifest_path = _manifest_with_two_lots(workspace, second_signed=False)
    exit_code = tool.main(
        ["--manifest", str(manifest_path), "--lot", "P71-G1-TTTEST-002", "--apply"]
    )
    assert exit_code == 0
    data = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    contents = {node["id"]: node["content"] for node in data["nodes"]}
    assert contents[f"{DOCUMENT}_text_2"] == OLD_TEXT_2
    assert not list(workspace["backup_root"].glob("p69_*"))


def test_an_approved_lot_without_a_ruling_is_refused(workspace):
    """``status=approved`` with an empty owner_ruling_ref must be refused."""
    manifest_path = _manifest_with_two_lots(workspace)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["lots"][0]["owner_ruling_ref"] = ""
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    exit_code = tool.main(
        ["--manifest", str(manifest_path), "--lot", "P71-G1-TTTEST-001", "--apply"]
    )
    assert exit_code == 2
    data = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    contents = {node["id"]: node["content"] for node in data["nodes"]}
    assert contents[f"{DOCUMENT}_text_1"] == OLD_TEXT


def test_the_batch_also_refuses_an_approved_lot_without_a_ruling(workspace):
    manifest_path = _manifest_with_two_lots(workspace)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["lots"][0]["owner_ruling_ref"] = ""
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    exit_code = tool.main(
        ["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply"]
    )
    assert exit_code == 2
    data = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    contents = {node["id"]: node["content"] for node in data["nodes"]}
    assert contents[f"{DOCUMENT}_text_1"] == OLD_TEXT
    assert contents[f"{DOCUMENT}_text_2"] == OLD_TEXT_2


def test_only_the_chosen_document_is_touched(workspace):
    manifest_path = _write_manifest(
        workspace,
        [
            _lot("P71-G1-TTTEST-001", [_entry(f"{DOCUMENT}_text_1", OLD_TEXT, NEW_TEXT)]),
            _lot(
                "P71-G1-OTHER-001",
                [_entry(f"{OTHER_DOCUMENT}_text_1", OLD_TEXT, NEW_TEXT)],
                document_id=OTHER_DOCUMENT,
            ),
        ],
    )
    tool.main(["--manifest", str(manifest_path), "--batch", DOCUMENT, "--apply"])
    data = json.loads(workspace["runtime"].read_text(encoding="utf-8"))
    contents = {node["id"]: node["content"] for node in data["nodes"]}
    assert contents[f"{DOCUMENT}_text_1"] == NEW_TEXT
    assert contents[f"{OTHER_DOCUMENT}_text_1"] == OLD_TEXT
