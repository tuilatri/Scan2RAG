"""P71.1 - unit tests for the G1 lot builder.

The builder is read-only with respect to the corpus: every corpus layer, the
evidence folder and the manifests are redirected to ``tmp_path`` here.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import audit_garble_scope as audit_tool  # noqa: E402
import build_p71_garble_lots as builder  # noqa: E402
import patch_p69_text_nodes as tool  # noqa: E402

DOCUMENT = "thông_tư_test"
VL_PAGE = 5
VL_TEXT = (
    "**Số 1: Tiêu chuẩn khám tuyển, giám định sức khỏe phi công quân sự**\n\n"
    "- Người đọc phải che mắt 1 bên bằng 1 miếng bìa cứng (không che bằng tay).\n"
    "- giám định 5 điểm, khám tuyển\n"
)

NODE_CONFIRMED = "thông_tư_test_text_confirmed"
NODE_AMBIGUOUS = "thông_tư_test_text_ambiguous"
NODE_TIER_D = "thông_tư_test_table_tier_d"
NODE_TABLE = "thông_tư_test_text_table"
NODE_IN_P69 = "thông_tư_test_text_p69"
NODE_WRONG = "thông_tư_test_text_wrong"
NODE_NUMBER = "thông_tư_test_text_number"

TIER_A_TEXT = "tiêu chuẩn khám tuyn, giám định sức khỏe phi công quân sự"
TIER_A_FIXED = "tiêu chuẩn khám tuyển, giám định sức khỏe phi côân sự"


def _finding(token: str, suggestion: str, confidence: str = "confirmed") -> dict:
    return {
        "layer": "B2-missing-diacritics",
        "kind": "diacritic-missing",
        "token": token,
        "suggestion": suggestion,
        "confidence": confidence,
    }


def _record(node_id: str, content: str, findings: list[dict], tier: str = "B") -> dict:
    return {
        "node_id": node_id,
        "document_id": DOCUMENT,
        "page": VL_PAGE,
        "tier": tier,
        "old_content": content,
        "numbers": [],
        "findings": findings,
    }


@pytest.fixture()
def workspace(tmp_path, monkeypatch):
    """A three-layer corpus, one VL page and one audit export in tmp_path."""
    runtime_dir = tmp_path / "runtime"
    experiment_dir = tmp_path / "experiment"
    clean_file = tmp_path / "corpus_clean.jsonl"
    evidence_root = tmp_path / "vl18_evidence"
    for directory in (runtime_dir, experiment_dir, evidence_root):
        directory.mkdir(parents=True, exist_ok=True)

    nodes = [
        {
            "id": NODE_CONFIRMED,
            "content": TIER_A_TEXT,
            "page_number": VL_PAGE,
            "breadcrumb": "Văn bản > Điều 1",
            "title": "Tiêu chuẩn",
            "is_table": False,
            "metadata": {"source_tier": "B"},
        },
        {
            "id": NODE_AMBIGUOUS,
            "content": TIER_A_TEXT,
            "page_number": VL_PAGE,
            "breadcrumb": "Văn bản > Điều 1",
            "title": "Tiêu chuẩn",
            "is_table": False,
            "metadata": {"source_tier": "B"},
        },
        {
            "id": NODE_TIER_D,
            "content": "| a | b |\n| --- | --- |\n| 1 | 2 |",
            "page_number": VL_PAGE,
            "breadcrumb": "Phụ lục",
            "title": "Bảng",
            "is_table": False,
            "metadata": {"source_tier": "D"},
        },
        {
            "id": NODE_TABLE,
            "content": "| a | b |\n| --- | --- |\n| 1 | 2 |",
            "page_number": VL_PAGE,
            "breadcrumb": "Phụ lục",
            "title": "Bảng",
            "is_table": True,
            "metadata": {"source_tier": "B"},
        },
        {
            "id": NODE_IN_P69,
            "content": TIER_A_TEXT,
            "page_number": VL_PAGE,
            "breadcrumb": "Văn bản > Điều 1",
            "title": "Tiêu chuẩn",
            "is_table": False,
            "metadata": {"source_tier": "B"},
        },
        {
            "id": NODE_WRONG,
            "content": TIER_A_TEXT,
            "page_number": VL_PAGE,
            "breadcrumb": "Văn bản > Điều 1",
            "title": "Tiêu chuẩn",
            "is_table": False,
            "metadata": {"source_tier": "B"},
        },
        {
            "id": NODE_NUMBER,
            "content": "giám định 5 điểm, khám tuyn",
            "page_number": VL_PAGE,
            "breadcrumb": "Văn bản > Điều 1",
            "title": "Tiêu chuẩn",
            "is_table": False,
            "metadata": {"source_tier": "B"},
        },
    ]
    for directory in (runtime_dir, experiment_dir):
        (directory / f"{DOCUMENT}.json").write_text(
            json.dumps({"nodes": nodes}, ensure_ascii=False), encoding="utf-8"
        )
    clean_file.write_text(
        "\n".join(json.dumps(node, ensure_ascii=False) for node in nodes) + "\n", encoding="utf-8"
    )

    page = evidence_root / DOCUMENT / f"p{VL_PAGE:03d}.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(VL_TEXT, encoding="utf-8")

    records = [
        _record(NODE_CONFIRMED, TIER_A_TEXT, [_finding("tuyn", "tuyển")]),
        _record(
            NODE_AMBIGUOUS,
            TIER_A_TEXT,
            [_finding("tuyn", "tuyển"), _finding("sự", "xự", confidence="ambiguous")],
        ),
        _record(NODE_TIER_D, "", [_finding("a", "b")], tier="D"),
        _record(NODE_TABLE, "", [_finding("a", "b")]),
        _record(NODE_IN_P69, TIER_A_TEXT, [_finding("tuyn", "tuyển")]),
        _record(NODE_WRONG, TIER_A_TEXT, [_finding("tuyn", "tuyểnx")]),
        _record(NODE_NUMBER, "giám định 5 điểm, khám tuyn", [_finding("tuyn", "tuyển")]),
    ]
    audit_file = tmp_path / "audit.json"
    audit_file.write_text(
        json.dumps({"runtime_nodes": len(nodes), "records": records}, ensure_ascii=False),
        encoding="utf-8",
    )

    p69_manifest = tmp_path / "p69_manifest.json"
    p69_manifest.write_text(
        json.dumps(
            {"lots": [{"id": "P69-L01", "entries": [{"node_id": NODE_IN_P69}]}]}, ensure_ascii=False
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(tool, "RUNTIME_DIR", runtime_dir)
    monkeypatch.setattr(tool, "EXPERIMENT_DIR", experiment_dir)
    monkeypatch.setattr(tool, "CLEAN_FILE", clean_file)
    monkeypatch.setattr(tool, "EVIDENCE_ROOT", evidence_root)
    monkeypatch.setitem(tool.LAYER_PATHS, "runtime", runtime_dir)
    monkeypatch.setitem(tool.LAYER_PATHS, "experiment", experiment_dir)
    monkeypatch.setitem(tool.LAYER_PATHS, "clean", clean_file)
    monkeypatch.setattr(audit_tool, "EVIDENCE_ROOT", evidence_root)
    monkeypatch.setattr(builder, "EVIDENCE_ROOT", evidence_root)
    monkeypatch.setattr(builder, "RUNTIME_DIR", runtime_dir)
    monkeypatch.setattr(builder, "AUDIT_DETAIL", audit_file)
    monkeypatch.setattr(builder, "P69_MANIFEST", p69_manifest)
    return {
        "audit": audit_file,
        "p69_manifest": p69_manifest,
        "runtime": runtime_dir / f"{DOCUMENT}.json",
        "experiment": experiment_dir / f"{DOCUMENT}.json",
        "clean": clean_file,
        "evidence": page,
        "tmp": tmp_path,
    }


def _build(workspace, tiers: set[str] | None = None):
    audit = json.loads(workspace["audit"].read_text(encoding="utf-8"))
    records = [
        record
        for record in audit["records"]
        if any(finding.get("confidence") == "confirmed" for finding in record["findings"])
    ]
    p69_ids = {NODE_IN_P69}
    entries, skipped = builder.build_entries(records, p69_ids, tiers or {"A", "B", "C"})
    document_of = {str(record["node_id"]): str(record["document_id"]) for record in records}
    for entry in entries:
        entry["_document_id"] = document_of[str(entry["node_id"])]
    lots = builder.group_lots(entries)
    return entries, skipped, lots


def test_only_confirmed_findings_are_applied(workspace):
    """An ambiguous finding must never change a word."""
    entries, _skipped, _lots = _build(workspace)
    ambiguous = next(entry for entry in entries if entry["node_id"] == NODE_AMBIGUOUS)
    applied = {item["from"]: item["to"] for item in ambiguous["token_diff"]}
    assert applied == {"tuyn": "tuyển"}
    assert "xự" not in ambiguous["new_content"]


def test_tier_d_nodes_are_skipped(workspace):
    _entries, skipped, _lots = _build(workspace)
    reasons = {item["node_id"]: item["reason"] for item in skipped}
    assert "tier D" in reasons[NODE_TIER_D]


def test_table_nodes_are_skipped(workspace):
    _entries, skipped, _lots = _build(workspace)
    reasons = {item["node_id"]: item["reason"] for item in skipped}
    assert reasons[NODE_TABLE] == "table node"


def test_nodes_already_in_a_p69_lot_are_skipped(workspace):
    _entries, skipped, _lots = _build(workspace)
    reasons = {item["node_id"]: item["reason"] for item in skipped}
    assert "P69" in reasons[NODE_IN_P69]


def test_a_wrong_suggestion_never_reaches_the_manifest(workspace):
    """A bad audit suggestion is refused; the repair must still be a VL fragment."""
    entries, _skipped, _lots = _build(workspace)
    wrong = next((entry for entry in entries if entry["node_id"] == NODE_WRONG), None)
    if wrong is None:
        return
    assert "tuyểnx" not in wrong["new_content"]
    assert tool.squeeze(tool.fold(wrong["new_content"])) in tool.squeeze(
        tool.fold(VL_TEXT)
    )


def test_numbers_are_preserved(workspace):
    entries, _skipped, _lots = _build(workspace)
    numbered = next(entry for entry in entries if entry["node_id"] == NODE_NUMBER)
    assert numbered["numbers_before"] == numbered["numbers_after"] == ["5"]
    assert tool.number_multiset(numbered["new_content"]) == tool.number_multiset(
        numbered["old_content_preview"]
    )


def test_lots_never_exceed_the_size_limit(workspace):
    """Seven patchable nodes must not end up in a lot of six."""
    entries, _skipped, lots = _build(workspace)
    assert len(entries) >= 2
    for lot in lots:
        assert len(lot["entries"]) <= builder.MAX_LOT_SIZE


def test_a_node_appears_in_one_lot_only(workspace):
    _entries, _skipped, lots = _build(workspace)
    node_ids = [entry["node_id"] for lot in lots for entry in lot["entries"]]
    assert len(node_ids) == len(set(node_ids))


def test_every_generated_lot_passes_the_p69_validator(workspace):
    """The entries must be usable by the existing patcher without any change."""
    _entries, _skipped, lots = _build(workspace)
    for lot in lots:
        assert tool.validate_lot(lot, allow_table=False) == []


def test_manifest_is_pending_and_never_signed(workspace):
    _entries, _skipped, lots = _build(workspace)
    for lot in lots:
        assert lot["status"] == "pending"
        assert lot["owner_ruling_ref"] == ""
        assert lot["signed_by"] == ""
        assert lot["signed_at"] == ""


def test_a_signed_manifest_is_never_overwritten(workspace):
    """A manifest that already carries an owner signature must survive."""
    manifest_path = workspace["tmp"] / "signed_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "version": 1,
                "lots": [
                    {
                        "id": "P71-G1-TT105-001",
                        "status": "approved",
                        "owner_ruling_ref": "P71-R01",
                        "signed_by": "owner",
                        "signed_at": "2026-12-18T00:00:00+00:00",
                        "entries": [],
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    before = manifest_path.read_text(encoding="utf-8")
    exit_code = builder.main(
        [
            "--audit",
            str(workspace["audit"]),
            "--out-manifest",
            str(manifest_path),
            "--out-registry",
            str(workspace["tmp"] / "registry_refused.md"),
            "--out-report",
            str(workspace["tmp"] / "report_refused.json"),
        ]
    )
    assert exit_code == 3
    assert manifest_path.read_text(encoding="utf-8") == before
    assert not (workspace["tmp"] / "registry_refused.md").exists()


def test_run_is_deterministic_and_touches_no_corpus_file(workspace):
    """Two runs produce the same manifest and leave the corpus byte-identical."""
    corpus_files = [workspace["runtime"], workspace["experiment"], workspace["clean"]]
    before = [hashlib.sha256(path.read_bytes()).hexdigest() for path in corpus_files]

    outputs = []
    for run in ("first", "second"):
        manifest_path = workspace["tmp"] / f"manifest_{run}.json"
        registry_path = workspace["tmp"] / f"registry_{run}.md"
        report_path = workspace["tmp"] / f"report_{run}.json"
        exit_code = builder.main(
            [
                "--audit",
                str(workspace["audit"]),
                "--out-manifest",
                str(manifest_path),
                "--out-registry",
                str(registry_path),
                "--out-report",
                str(report_path),
            ]
        )
        assert exit_code == 0
        outputs.append(str(manifest_path))

    def stable(path: Path) -> str:
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload.pop("generated_at", None)
        return json.dumps(payload, ensure_ascii=False, sort_keys=True)

    assert stable(Path(outputs[0])) == stable(Path(outputs[1]))
    after = [hashlib.sha256(path.read_bytes()).hexdigest() for path in corpus_files]
    assert before == after
