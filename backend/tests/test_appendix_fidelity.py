"""Unit tests for the appendix fidelity helpers and the node-level patch tool.

Pure functions only: no corpus, no PDF, no network.  The tests use synthetic
fixtures so they can run in CI (where the gitignored corpus is absent).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from appendix_fidelity_core import (  # noqa: E402
    block_coverage,
    blocks_missing_separator,
    blocks_without_score_header,
    compare_scored_rows,
    extract_score_cells,
    is_score_header,
    is_score_value,
    is_single_table_block,
    number_delta,
    numbers_equal,
    score_column_index,
    score_drift,
    split_table_blocks,
    table_runs,
)
from patch_p48_node_level_appendix import (  # noqa: E402
    apply_entry,
    clean_layer_record,
    insertion_index,
    new_table_node,
    validate_entry,
)

TWO_BLOCKS = """13. Bệnh Phụ khoa
| TT | Bệnh tật | Điểm |
| --- | --- | --- |
| 176 | Bệnh phong tất | 6 |
| 177 | Bệnh lây theo đường tình dục | 4 |

| TT | Bệnh tật | Điểm |
| --- | --- | --- |
| 187 | Kinh nguyệt: |  |
|  | - Vô kinh | 5 |
"""

ONE_BLOCK = """| TT | Bệnh tật | Điểm |
| --- | --- | --- |
| 191 | Loạn sản vú lành tính | 4 |
| 195 | Viêm vòi tử cung trừ cố tử cung | 2-3 |
"""


def test_split_table_blocks_returns_one_block_per_separator_group():
    blocks = split_table_blocks(TWO_BLOCKS)
    assert len(blocks) == 2
    assert blocks[0].splitlines()[0] == "| TT | Bệnh tật | Điểm |"
    assert "176" in blocks[0] and "177" in blocks[0]
    assert "187" in blocks[1] and "Vô kinh" in blocks[1]


def test_split_table_blocks_drops_the_leading_heading_line():
    blocks = split_table_blocks(TWO_BLOCKS)
    assert not blocks[0].startswith("13. Bệnh Phụ khoa")


def test_single_table_block_accepts_one_separator_and_uniform_cells():
    assert is_single_table_block(split_table_blocks(ONE_BLOCK)[0])
    assert not is_single_table_block(TWO_BLOCKS)


def test_extract_score_cells_reads_the_score_column_only():
    scores = extract_score_cells(ONE_BLOCK)
    assert scores == ["4", "2-3"]


def test_score_drift_counts_missing_score_cells():
    corpus = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 191 | Loạn sản vú | 4 |\n"
    drift = score_drift(ONE_BLOCK, corpus)
    assert drift["vl_point_values"] == 2
    assert drift["corpus_point_values"] == 1
    assert drift["matched_point_values"] == 1
    assert drift["missing_point_values"] == 1
    assert drift["missing_point_value_multiset"] == {"2-3": 1}


def test_score_drift_ignores_empty_cells_and_the_empty_cell_marker():
    vl = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 1 | A |  |\n| 2 | B | E |\n| 3 | C | 5 |\n"
    drift = score_drift(vl, vl)
    assert drift["vl_point_values"] == 1
    assert drift["missing_point_values"] == 0
    assert drift["extra_point_values"] == 0


def test_score_drift_separates_point_values_from_explanatory_cells():
    """An explanatory sentence is a non-empty cell, not a point value."""
    vl = (
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
        "| 1 | A | Tính điểm theo mục 137 |\n| 2 | B | 5 |\n"
    )
    drift = score_drift(vl, vl)
    assert drift["vl_score_cells"] == 2
    assert drift["vl_point_values"] == 1
    assert drift["vl_raw_non_score_cells"] == 1
    assert drift["missing_point_values"] == 0


def test_block_coverage_reports_exact_and_contained_blocks():
    blocks = split_table_blocks(TWO_BLOCKS)
    exact = block_coverage([blocks[0]], blocks)
    assert exact["covered_exact"] == 1
    assert exact["uncovered"] == 1
    contained = block_coverage([f"noise\n{blocks[1]}"], blocks)
    assert contained["covered_contained"] == 1


def test_numbers_equal_keeps_the_t_suffix_distinct():
    assert numbers_equal("| a | 4T |", "| b | 4T |")
    assert not numbers_equal("| a | 4T |", "| b | 4 |")


def test_number_delta_reports_added_and_removed_numbers():
    delta = number_delta("| a | 4 |", "| b | 4T |")
    assert delta["added"] == {"4T": 1}
    assert delta["removed"] == {"4": 1}


def _entry(**overrides):
    entry = {
        "id": "T-1",
        "document_id": "thông_tư_105",
        "document_name": "Thông tư 105",
        "page": 49,
        "logical_table": "rows_191_205",
        "action": "create_node",
        "target_node_id": "thông_tư_105_table_p49_rows191_205",
        "vl_source": "data/_backup/p29_vl_texts/p49.txt",
        "vl_block_index": 0,
        "content_sha256": "x",
        "status": "approved",
        "owner_ruling_ref": "P48-owner-1",
        "title": "Bảng điểm (Trang 49)",
        "parent_id": "thông_tư_105_sec_861",
        "order": 1048,
        "metadata": {"source_tier": "D", "verification_status": "unverified_missing_canonical"},
        "drop_node_ids": ["thông_tư_105_text_1050"],
    }
    entry.update(overrides)
    return entry


def _nodes():
    return [
        {
            "id": "thông_tư_105_text_1050",
            "document_id": "thông_tư_105",
            "level": "DOCUMENT",
            "content": "Lon sàn vú lành tinh",
            "page_number": 49,
        },
        {
            "id": "thông_tư_105_table_p49",
            "document_id": "thông_tư_105",
            "level": "TABLE",
            "content": "| TT | TÊN BỆNH | MÃ BỆNH |\n| --- | --- | --- |\n| 1 | Tâm thần | F20 |",
            "page_number": 49,
            "metadata": {"source_tier": "A", "verification_status": "owner_manual_verified"},
        },
    ]


def test_validate_entry_rejects_an_entry_without_owner_ruling():
    entry = _entry(owner_ruling_ref=None)
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert any("owner_ruling_ref" in error for error in errors)


def test_validate_entry_rejects_a_wrong_content_hash():
    entry = _entry(content_sha256="deadbeef")
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert any("content_sha256" in error for error in errors)


def test_validate_entry_rejects_an_existing_target_for_create_node():
    entry = _entry(target_node_id="thông_tư_105_table_p49")
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert any("already exists" in error for error in errors)


def test_validate_entry_rejects_a_missing_drop_id():
    entry = _entry(drop_node_ids=["thông_tư_105_text_9999"])
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert any("drop id not found" in error for error in errors)


def test_validate_entry_accepts_a_consistent_entry():
    from appendix_fidelity_core import sha256_text

    entry = _entry(content_sha256=sha256_text(ONE_BLOCK.strip()))
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert errors == []


def test_apply_entry_creates_the_node_and_drops_the_fragment():
    from appendix_fidelity_core import sha256_text

    entry = _entry(content_sha256=sha256_text(ONE_BLOCK.strip()))
    nodes, report = apply_entry(_nodes(), entry, ONE_BLOCK.strip())
    ids = [node["id"] for node in nodes]
    assert "thông_tư_105_table_p49_rows191_205" in ids
    assert "thông_tư_105_text_1050" not in ids
    assert "thông_tư_105_table_p49" in ids
    assert report["dropped_ids"] == ["thông_tư_105_text_1050"]


def test_apply_entry_keeps_the_new_node_before_the_next_heading():
    from appendix_fidelity_core import sha256_text

    nodes = [
        {"id": "text_1048", "page_number": 49, "order": 1048, "level": "DOCUMENT", "content": "191"},
        {"id": "text_1067", "page_number": 49, "order": 1067, "level": "DOCUMENT", "content": "205"},
        {"id": "text_1068", "page_number": 49, "order": 1068, "level": "DOCUMENT", "content": "Mục III"},
    ]
    entry = _entry(
        content_sha256=sha256_text(ONE_BLOCK.strip()),
        drop_node_ids=["text_1048", "text_1067"],
    )
    updated, _ = apply_entry(nodes, entry, ONE_BLOCK.strip())
    assert [node["id"] for node in updated] == [
        "thông_tư_105_table_p49_rows191_205",
        "text_1068",
    ]


def test_insertion_index_falls_back_to_the_manifest_order():
    nodes = [
        {"id": "a", "page_number": 49, "order": 1048},
        {"id": "b", "page_number": 49, "order": 1068},
    ]
    assert insertion_index(nodes, _entry(drop_node_ids=[], order=1048)) == 1


def test_apply_entry_updates_the_title_of_a_replaced_node():
    from appendix_fidelity_core import sha256_text

    nodes = _nodes()
    nodes.append(
        {
            "id": "thông_tư_105_table_p48",
            "document_id": "thông_tư_105",
            "level": "TABLE",
            "content": "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 187 | Kinh nguyệt: | — |\n",
            "page_number": 48,
            "metadata": {"source_tier": "D", "verification_status": "unverified_missing_canonical"},
        }
    )
    entry = _entry(
        action="replace_node",
        target_node_id="thông_tư_105_table_p48",
        content_sha256=sha256_text(ONE_BLOCK.strip()),
        title="Bảng phụ lục tiêu chuẩn sức khỏe (Trang 48, dòng 187-190)",
    )
    updated, _ = apply_entry(nodes, entry, ONE_BLOCK.strip())
    target = next(node for node in updated if node["id"] == "thông_tư_105_table_p48")
    assert target["title"] == "Bảng phụ lục tiêu chuẩn sức khỏe (Trang 48, dòng 187-190)"
    assert target["content"] == ONE_BLOCK.strip()


def test_clean_layer_record_keeps_the_hierarchy_path_as_a_list():
    entry = _entry(hierarchy_path=["Chương V", "Mục II", "Bảng phụ lục"])
    record = clean_layer_record(entry, "content")
    assert record["hierarchy_path"] == ["Chương V", "Mục II", "Bảng phụ lục"]
    assert record["page_numbers"] == [49]


def test_new_table_node_uses_the_manifest_fields_only():
    entry = _entry()
    node = new_table_node(entry, "content")
    assert node["id"] == entry["target_node_id"]
    assert node["page_number"] == 49
    assert node["level"] == "TABLE"
    assert node["metadata"] == entry["metadata"]


def _rectified_nodes():
    nodes = _nodes()
    nodes[0]["metadata"] = {
        "vlm_rectified": True,
        "raw_content_backup": "| 1050 | 9 |",
        "source_tier": "D",
    }
    nodes[0]["id"] = "thông_tư_105_table_p48"
    return nodes


def test_validate_entry_rejects_a_broken_number_lock():
    from appendix_fidelity_core import sha256_text

    nodes = _rectified_nodes()
    entry = _entry(
        action="replace_node",
        target_node_id="thông_tư_105_table_p48",
        content_sha256=sha256_text(ONE_BLOCK.strip()),
        drop_node_ids=[],
    )
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in nodes})
    assert any("number-lock" in error for error in errors)


def test_validate_entry_accepts_a_declared_rectification_flag_reset():
    from appendix_fidelity_core import sha256_text

    nodes = _rectified_nodes()
    entry = _entry(
        action="replace_node",
        target_node_id="thông_tư_105_table_p48",
        content_sha256=sha256_text(ONE_BLOCK.strip()),
        drop_node_ids=[],
        metadata_updates={"vlm_rectified": False},
    )
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in nodes})
    assert errors == []


@pytest.mark.parametrize("field", ["id", "document_id", "page", "action", "target_node_id", "vl_source"])
def test_validate_entry_reports_missing_manifest_fields(field):
    entry = _entry()
    entry[field] = None
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert errors and any(field in error for error in errors)


def test_validate_entry_rejects_an_unsupported_action():
    entry = _entry(action="delete")
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert any("unsupported action" in error for error in errors)


def test_validate_entry_rejects_a_protected_target():
    entry = _entry(action="replace_node", target_node_id="thông_tư_105_table_p49")
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert any("protected evidence" in error for error in errors)


def test_validate_entry_rejects_a_protected_drop():
    nodes = _nodes()
    nodes.append({"id": "thông_tư_105_text_1068", "page_number": 49, "level": "DOCUMENT", "content": "III."})
    entry = _entry(drop_node_ids=["thông_tư_105_text_1068"])
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in nodes})
    assert any("protected evidence" in error for error in errors)


def test_apply_entry_refuses_an_unsupported_action():
    with pytest.raises(ValueError):
        apply_entry(_nodes(), _entry(action="delete"), ONE_BLOCK.strip())


def _synthetic_layers(tmp_path, monkeypatch, nodes, experiment_nodes=None):
    """Create a synthetic three-layer corpus and point the tool at it."""
    import patch_p48_node_level_appendix as tool

    runtime = tmp_path / "runtime.json"
    runtime.write_text(json.dumps({"nodes": nodes}, ensure_ascii=False), encoding="utf-8")
    experiment = tmp_path / "experiment.json"
    experiment.write_text(
        json.dumps({"nodes": experiment_nodes if experiment_nodes is not None else nodes}, ensure_ascii=False),
        encoding="utf-8",
    )
    clean = tmp_path / "clean.jsonl"
    clean.write_text(
        "\n".join(
            json.dumps(
                {
                    "id": node["id"],
                    "document_id": node["document_id"],
                    "page_numbers": [node["page_number"]],
                    "hierarchy_path": [],
                    "content": node["content"],
                },
                ensure_ascii=False,
            )
            for node in nodes
        ),
        encoding="utf-8",
    )
    texts = tmp_path / "vl"
    texts.mkdir()
    (texts / "p49.txt").write_text(ONE_BLOCK, encoding="utf-8")
    monkeypatch.setattr(tool, "RUNTIME", runtime)
    monkeypatch.setattr(tool, "EXPERIMENT", experiment)
    monkeypatch.setattr(tool, "CLEAN", clean)
    monkeypatch.setattr(tool, "TEXTS_DIR", texts)
    monkeypatch.setattr(tool, "BACKUP_ROOT", tmp_path / "backup")
    monkeypatch.setattr(tool, "REPORT_PATH", tmp_path / "report.json")
    return runtime, experiment, clean


def _approved_manifest(tmp_path, entry):
    from appendix_fidelity_core import sha256_text

    entry = dict(entry)
    entry["content_sha256"] = sha256_text(split_table_blocks(ONE_BLOCK)[0].strip())
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"entries": [entry]}, ensure_ascii=False), encoding="utf-8")
    return manifest


def test_main_aborts_the_transaction_when_one_layer_refuses(tmp_path, monkeypatch, capsys):
    import patch_p48_node_level_appendix as tool

    nodes = _nodes()
    runtime, experiment, clean = _synthetic_layers(tmp_path, monkeypatch, nodes, experiment_nodes=[])
    manifest = _approved_manifest(tmp_path, _entry())
    before = (runtime.read_bytes(), experiment.read_bytes(), clean.read_bytes())

    monkeypatch.setattr(sys, "argv", ["patch", "--manifest", str(manifest), "--apply"])
    exit_code = tool.main()

    assert exit_code == 1
    assert "ABORT" in capsys.readouterr().out
    assert (runtime.read_bytes(), experiment.read_bytes(), clean.read_bytes()) == before
    assert not (tmp_path / "report.json").exists()


def test_main_writes_every_layer_when_the_entry_is_accepted(tmp_path, monkeypatch, capsys):
    import patch_p48_node_level_appendix as tool

    nodes = _nodes()
    runtime, experiment, clean = _synthetic_layers(tmp_path, monkeypatch, nodes)
    manifest = _approved_manifest(tmp_path, _entry())
    monkeypatch.setattr(sys, "argv", ["patch", "--manifest", str(manifest), "--apply"])

    exit_code = tool.main()

    assert exit_code == 0
    assert "APPLIED" in capsys.readouterr().out
    for path in (runtime, experiment):
        payload = json.loads(path.read_text(encoding="utf-8"))
        ids = [node["id"] for node in payload["nodes"]]
        assert "thông_tư_105_table_p49_rows191_205" in ids
        assert "thông_tư_105_text_1050" not in ids
    clean_ids = [json.loads(line)["id"] for line in clean.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert "thông_tư_105_table_p49_rows191_205" in clean_ids
    assert (tmp_path / "report.json").exists()


def test_main_refuses_an_entry_that_is_not_approved(tmp_path, monkeypatch, capsys):
    import patch_p48_node_level_appendix as tool

    nodes = _nodes()
    runtime, _experiment, _clean = _synthetic_layers(tmp_path, monkeypatch, nodes)
    manifest = _approved_manifest(tmp_path, _entry(status="pending_owner_ruling"))
    before = runtime.read_bytes()
    monkeypatch.setattr(sys, "argv", ["patch", "--manifest", str(manifest), "--apply"])

    exit_code = tool.main()

    # An apply run that changes nothing because the owner has not signed is
    # not a success: the exit code must say so.
    assert exit_code == 2
    assert "nothing to apply" in capsys.readouterr().out
    assert runtime.read_bytes() == before


def test_main_dry_run_of_an_unapproved_entry_exits_zero(tmp_path, monkeypatch, capsys):
    import patch_p48_node_level_appendix as tool

    nodes = _nodes()
    runtime, _experiment, _clean = _synthetic_layers(tmp_path, monkeypatch, nodes)
    manifest = _approved_manifest(tmp_path, _entry(status="pending_owner_ruling"))
    before = runtime.read_bytes()
    monkeypatch.setattr(sys, "argv", ["patch", "--manifest", str(manifest)])

    exit_code = tool.main()

    assert exit_code == 0
    assert "nothing to apply" in capsys.readouterr().out
    assert runtime.read_bytes() == before


@pytest.mark.parametrize("failing_call", [2, 3])
def test_main_rolls_back_every_layer_when_a_write_fails(tmp_path, monkeypatch, capsys, failing_call):
    """A disk error on the second or third layer must not leave the first adopted."""
    import patch_p48_node_level_appendix as tool

    nodes = _nodes()
    runtime, experiment, clean = _synthetic_layers(tmp_path, monkeypatch, nodes)
    manifest = _approved_manifest(tmp_path, _entry())
    before = (runtime.read_bytes(), experiment.read_bytes(), clean.read_bytes())

    real_replace = os.replace
    calls = {"count": 0}

    def flaky_replace(src, dst):
        calls["count"] += 1
        if calls["count"] == failing_call:
            raise OSError("synthetic write failure")
        return real_replace(src, dst)

    monkeypatch.setattr(tool.os, "replace", flaky_replace)
    monkeypatch.setattr(sys, "argv", ["patch", "--manifest", str(manifest), "--apply"])

    exit_code = tool.main()

    assert exit_code == 1
    assert "restored from the backup" in capsys.readouterr().out
    assert (runtime.read_bytes(), experiment.read_bytes(), clean.read_bytes()) == before
    assert not (tmp_path / "report.json").exists()


def test_main_refuses_to_write_an_inconsistent_clean_schema(tmp_path, monkeypatch, capsys):
    """A clean layer whose hierarchy_path is not a list must not be written."""
    import patch_p48_node_level_appendix as tool

    nodes = _nodes()
    runtime, experiment, clean = _synthetic_layers(tmp_path, monkeypatch, nodes)
    clean.write_text(
        "\n".join(
            json.dumps(
                {
                    "id": node["id"],
                    "document_id": node["document_id"],
                    "page_numbers": [node["page_number"]],
                    "hierarchy_path": "['Chương V']",
                    "content": node["content"],
                },
                ensure_ascii=False,
            )
            for node in nodes
        ),
        encoding="utf-8",
    )
    manifest = _approved_manifest(tmp_path, _entry())
    before = (runtime.read_bytes(), experiment.read_bytes(), clean.read_bytes())
    monkeypatch.setattr(sys, "argv", ["patch", "--manifest", str(manifest), "--apply"])

    exit_code = tool.main()

    assert exit_code == 1
    assert "SCHEMA ERROR" in capsys.readouterr().out
    assert (runtime.read_bytes(), experiment.read_bytes(), clean.read_bytes()) == before


def test_compare_scored_rows_detects_a_swapped_score():
    vl = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 191 | Sán vú | 4 |\n| 192 | Sán tử cung | 5 |\n"
    corpus = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 191 | Sán vú | 5 |\n| 192 | Sán tử cung | 4 |\n"
    result = compare_scored_rows(vl, corpus)
    assert result["mismatched_tt_groups"] == 2
    assert result["missing_tt_groups"] == 0
    assert {row["tt"] for row in result["mismatched_rows"]} == {"191", "192"}


def test_compare_scored_rows_reports_a_row_the_corpus_does_not_have():
    vl = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 191 | Sán vú | 4 |\n| 192 | Sán tử cung | 5 |\n"
    corpus = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 191 | Sán vú | 4 |\n"
    result = compare_scored_rows(vl, corpus)
    assert result["missing_tt_groups"] == 1
    assert result["missing_scored_rows"][0]["tt"] == "192"
    assert result["missing_scored_rows"][0]["reason"] == "row_missing"


def test_compare_scored_rows_counts_the_score_of_a_sub_item():
    vl = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 187 | Kinh nguyệt: | — |\n|  | - Vô kinh | 5 |\n"
    corpus = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 187 | Kinh nguyệt: | — |\n|  | - Vô kinh | 5 |\n"
    result = compare_scored_rows(vl, corpus)
    assert result["matched_tt_groups"] == 1
    assert result["missing_tt_groups"] == 0
    assert result["mismatched_tt_groups"] == 0


@pytest.mark.parametrize("cell", ["4", "4T", "-5T", "4-5-6", "6.", "5T"])
def test_is_score_value_accepts_a_point_value(cell):
    assert is_score_value(cell)


@pytest.mark.parametrize("cell", ["", "—", "E", "Điểm", "Các hi chúng tiết niu:", "Tính điểm theo mục 137", "5, 6"])
def test_is_score_value_rejects_text_and_markers(cell):
    assert not is_score_value(cell)


@pytest.mark.parametrize(
    "header",
    ["Điểm", "điểm", "Điêm", "Diêm", "Dié", "Diểm", "DIEM", "chỉ số điểm"],
)
def test_is_score_header_accepts_the_ocr_variants(header):
    """The OCR variants of the score header must not be skipped."""
    assert is_score_header(header)


@pytest.mark.parametrize(
    "header",
    ["TT", "Bệnh tật", "Bênh tt", "TÊN BỆNH", "MÃ BỆNH ICD10", "", "Phân loại"],
)
def test_is_score_header_rejects_a_non_score_header(header):
    assert not is_score_header(header)


def test_header_detection_matches_the_ingestion_pipeline():
    """The audit and the ingestion pipeline must agree on the score column.

    The audit used to match "điểm" exactly and therefore skipped the OCR
    variants the pipeline can read ("Điêm", "Diêm", "Dié", "Diểm") — 13 real
    table blocks were invisible to every metric.  The parity is checked on the
    **detector result**, not only on the constants: a header the pipeline
    ignores ("Phân loại") must not become a score column for the audit
    either, or the audit would report a drift the pipeline never sees.
    """
    from app.ingestion.table_structure import HEADER_HINTS as INGESTION_HINTS
    from app.ingestion.table_structure import normalize as ingestion_normalize

    from appendix_fidelity_core import HEADER_HINTS, normalize_header

    assert HEADER_HINTS == INGESTION_HINTS
    headers = [
        "Điểm",
        "điểm",
        "Điêm",
        "Diêm",
        "Dié",
        "Diểm",
        "Bệnh tật",
        "TT",
        "Phân loại",
        "chỉ số điểm",
        "MÃ BỆNH ICD10",
        "",
    ]
    for header in headers:
        assert normalize_header(header) == ingestion_normalize(header)
        pipeline_detects = bool(ingestion_normalize(header)) and any(
            hint in ingestion_normalize(header) for hint in INGESTION_HINTS
        )
        assert is_score_header(header) is pipeline_detects


def test_score_column_selection_matches_the_ingestion_pipeline():
    """The audit picks the same score column as the pipeline for a real table."""
    from app.ingestion.table_structure import extract_score_rows

    from appendix_fidelity_core import score_column_index_in_block

    text = (
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
        "| 1 | Bệnh phong tất | 4 |\n"
    )
    rows = extract_score_rows(text)
    assert rows  # the pipeline reads the table
    assert score_column_index(["TT", "Bệnh tật", "Điểm"]) == 2
    assert score_column_index_in_block(text) == 2


def _pipeline_score_column(block: str):
    """The column ``app.ingestion.table_structure.extract_score_rows`` selects.

    Verbatim selection loop of the pipeline: scan every table line of the
    block and stop at the first cell containing a header hint.  This is the
    parity contract of QA round 4 (QA4-04): the audit used to look only at
    the header row, so a block whose header line the OCR lost was invisible
    to the audit while the pipeline still read its scores.
    """
    from app.ingestion.table_structure import HEADER_HINTS, normalize

    for line in block.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        for index, cell in enumerate(cells):
            if any(hint in normalize(cell) for hint in HEADER_HINTS):
                return index
    return None


@pytest.mark.parametrize(
    "block",
    [
        # the standard shape
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 1 | Bệnh phong tất | 4 |\n",
        # the OCR variant the pipeline can read
        "| TT | Bệnh tật | Điêm |\n| --- | --- | --- |\n| 1 | Bệnh phong tất | 4 |\n",
        # no separator (TT105 p25 shape)
        "| TT | Bệnh tật | Điểm |\n| 17 | Răng sâu độ 1 | 2 |\n",
        # the header line was lost: the hint sits on a later line
        "| 1 | Bệnh ABC dài | 6 |\n| TT | Bệnh tật | Điểm |\n",
        # no score column at all
        "| TT | TÊN BỆNH | MÃ BỆNH |\n| --- | --- | --- |\n| 1 | Tâm thần | F20 |\n",
        # a column the pipeline ignores
        "| TT | Bệnh tật | Phân loại |\n| --- | --- | --- |\n| 1 | Bệnh phong tất | A |\n",
    ],
)
def test_score_column_selection_matches_the_pipeline_on_every_block(block):
    """Block-level parity with the pipeline's column selection (QA4-04)."""
    from app.ingestion.table_structure import extract_score_rows

    from appendix_fidelity_core import score_column_index_in_block

    assert score_column_index_in_block(block) == _pipeline_score_column(block)
    if _pipeline_score_column(block) is not None:
        # and the pipeline really does read scores from that column
        assert extract_score_rows(block) or extract_score_cells(block)


def test_a_table_without_a_separator_is_still_measured():
    """TT105 p25 has a real table whose header is directly followed by the rows.

    A parser that only starts a block at a separator sees no table at all and
    drops 34 data rows (26 point values) from every metric.
    """
    text = (
        "| TT | Bệnh tật | Điểm |\n"
        "| 17 | Răng sâu: |  |\n"
        "|  | - Chỉ có răng sâu độ 1 | 2 |\n"
        "|  | - Có 4 - 5 răng sâu độ 3 | 3T |\n"
    )
    runs = table_runs(text)
    assert len(runs) == 1
    assert runs[0]["has_separator"] is False
    assert runs[0]["kind"] == "table"
    assert extract_score_cells(text) == ["", "2", "3T"]
    assert blocks_missing_separator(text)[0]["start_line"] == 1


def test_a_continuation_run_is_not_counted_as_a_table():
    """A separator-less run whose first cell is a number continues a table."""
    text = (
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 99 | Huyết áp |  |\n"
        "|  | - Tăng | 6 |\n"
    )
    runs = table_runs(text)
    assert len(runs) == 1
    assert runs[0]["kind"] == "table"


def test_score_drift_canonicalises_the_point_values():
    """`6.` is `6` and `4 - 5 - 6` is `4-5-6`: no phantom missing/extra pair."""
    vl = (
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
        "| 1 | A | 6. |\n| 2 | B | 4 - 5 - 6 |\n"
    )
    corpus = (
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
        "| 1 | A | 6 |\n| 2 | B | 4-5-6 |\n"
    )
    drift = score_drift(vl, corpus)
    assert drift["missing_point_values"] == 0
    assert drift["extra_point_values"] == 0
    assert drift["matched_point_values"] == 2


def test_compare_scored_rows_reports_an_extra_occurrence():
    """A corpus row the VL reference does not have is reported, not ignored."""
    vl = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 1 | A | 4 |\n"
    corpus = (
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
        "| 1 | A | 4 |\n| 2 | B | 5 |\n"
    )
    result = compare_scored_rows(vl, corpus)
    assert result["extra_tt_groups"] == 1
    assert result["extra_occurrences_count"] == 1
    assert result["extra_occurrences"][0]["tt"] == "2"


def test_validate_entry_rejects_an_entry_that_drops_its_own_target():
    """Adopting and dropping the same node would delete the adopted table."""
    entry = _entry(action="replace_node", target_node_id="thông_tư_105_table_p49")
    entry["drop_node_ids"] = ["thông_tư_105_table_p49"]
    errors = validate_entry(entry, [ONE_BLOCK], {"thông_tư_105_table_p49": {"id": "thông_tư_105_table_p49"}})
    assert any("drop_node_ids" in error for error in errors)


def _report_page(page=37, status="ADOPTED", **overrides):
    """A minimal audit report page (only the fields baseline_failures reads)."""
    entry = {
        "page": page,
        "status": status,
        "vl": {"scored_blocks": 1, "adopted_blocks": 1},
        "adopted_nodes": [{"id": "node-a", "content_sha256": "a" * 64}],
    }
    entry.update(overrides)
    return entry


def _baseline_page(page=37, status="ADOPTED", **overrides):
    entry = {
        "page": page,
        "status": status,
        "adopted_nodes": [{"id": "node-a", "content_sha256": "a" * 64}],
        "vl_scored_blocks": 1,
        "adopted_blocks": 1,
    }
    entry.update(overrides)
    return entry


def test_baseline_failures_detects_a_weakened_baseline(tmp_path):
    """A baseline that lost a page, a status or a node must not silence the gate."""
    from audit_appendix_fidelity import baseline_failures

    report_pages = [_report_page(), _report_page(page=23, status="PARTIAL", adopted_nodes=[])]
    report_pages[1]["vl"] = {"scored_blocks": 2, "adopted_blocks": 0}
    baseline = {
        "version": 3,
        "pages": [
            _baseline_page(),
            {"page": 23, "status": "PARTIAL", "adopted_nodes": []},
        ],
    }
    path = tmp_path / "baseline.json"

    path.write_text(json.dumps(baseline, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path) == []

    # 1. the ADOPTED page is removed from the baseline
    weakened = json.loads(json.dumps(baseline))
    weakened["pages"] = [page for page in weakened["pages"] if page["page"] != 37]
    path.write_text(json.dumps(weakened, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path)

    # 2. the status is downgraded
    weakened = json.loads(json.dumps(baseline))
    weakened["pages"][0]["status"] = "PARTIAL"
    path.write_text(json.dumps(weakened, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path)

    # 3. the adopted nodes are removed
    weakened = json.loads(json.dumps(baseline))
    weakened["pages"][0]["adopted_nodes"] = []
    path.write_text(json.dumps(weakened, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path)

    # 4. the content digest is changed
    weakened = json.loads(json.dumps(baseline))
    weakened["pages"][0]["adopted_nodes"][0]["content_sha256"] = "b" * 64
    path.write_text(json.dumps(weakened, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path)

    # 5. the pinned digest does not match the file
    path.write_text(json.dumps(baseline, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path, expected_sha256="0" * 64)

    # 6. a PARTIAL page is removed (found by the full page-set check, even
    #    after re-pinning the digest)
    weakened = json.loads(json.dumps(baseline))
    weakened["pages"] = [page for page in weakened["pages"] if page["page"] != 23]
    path.write_text(json.dumps(weakened, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path)

    # 7. a page the audit does not measure is added to the baseline
    weakened = json.loads(json.dumps(baseline))
    weakened["pages"].append({"page": 999, "status": "PARTIAL", "adopted_nodes": []})
    path.write_text(json.dumps(weakened, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path)

    # 8. the adoption invariant is broken inside the baseline itself
    weakened = json.loads(json.dumps(baseline))
    weakened["pages"][0]["adopted_blocks"] = 0
    path.write_text(json.dumps(weakened, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path)

    # 9. the adoption invariant no longer matches the measured page
    weakened = json.loads(json.dumps(baseline))
    weakened["pages"][0]["vl_scored_blocks"] = 2
    weakened["pages"][0]["adopted_blocks"] = 2
    path.write_text(json.dumps(weakened, ensure_ascii=False), encoding="utf-8")
    assert baseline_failures(report_pages, path)


def test_blocks_without_score_header_reports_the_skipped_blocks():
    text = "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n| 1 | A | 4 |\n"
    skipped = blocks_without_score_header(text)
    assert skipped == []

    unreadable = "| TT | TÊN BỆNH | MÃ BỆNH |\n| --- | --- | --- |\n| 1 | A | F20 |\n"
    skipped = blocks_without_score_header(unreadable)
    assert len(skipped) == 1
    assert skipped[0]["headers"] == ["TT", "TÊN BỆNH", "MÃ BỆNH"]


def test_compare_scored_rows_flags_a_swap_inside_one_tt():
    """The same TT can carry two rows: a swap must not look green."""
    vl = (
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
        "| 29 | Sán vú | 4 |\n| 29 | Sán tử cung | 5 |\n"
    )
    corpus = (
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
        "| 29 | Sán vú | 5 |\n| 29 | Sán tử cung | 4 |\n"
    )
    result = compare_scored_rows(vl, corpus)
    assert result["matched_tt_groups"] == 0
    assert result["mismatched_tt_groups"] == 0
    assert result["ambiguous_tt_groups"] == 1
    assert result["ambiguous_rows"][0]["reason"] == "duplicate_tt_ambiguous"


def test_compare_scored_rows_ignores_a_one_column_table():
    """A one-column table has no TT: its digits are values, not row numbers."""
    text = "| Điểm |\n| --- |\n| 5 |\n"
    result = compare_scored_rows(text, text)
    assert result["vl_scored_rows"] == 0
    assert result["matched_tt_groups"] == 0


# ---------------------------------------------------------------------------
# QA round 4: page status semantics, node boundary, manifest provenance
# ---------------------------------------------------------------------------

BLOCK_A = (
    "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
    "| 176 | Bệnh phụ khoa dài | 6 |\n"
)
BLOCK_B = (
    "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
    "| 191 | Bệnh lây truyền dài | 5 |\n"
)
TWO_BLOCK_PAGE = (
    "13. Bệnh Phụ khoa\n" + BLOCK_A + "\n14. Bệnh lây truyền\n" + BLOCK_B
)
SCORELESS_TABLE = (
    "| TT | TÊN BỆNH | MÃ BỆNH |\n| --- | --- | --- |\n"
    "| 191 | Tâm thần phân liệt | F20 |\n"
)


def _table_node(node_id: str, content: str, page: int = 48) -> dict:
    return {
        "id": node_id,
        "document_id": "thông_tư_105",
        "level": "TABLE",
        "page_number": page,
        "content": content,
        "metadata": {},
    }


def _audited_page(monkeypatch, vl_text: str, nodes: list[dict], page: int = 48) -> dict:
    import audit_appendix_fidelity as audit

    monkeypatch.setattr(audit, "vl_text_for", lambda _page: (vl_text, "synthetic"))
    return audit.audit_page(nodes, page, {})


def test_a_partially_adopted_two_block_page_is_not_adopted(monkeypatch):
    """Adopting one block of a two-block page must never read as ADOPTED (QA4-01).

    The page status used to be ADOPTED as soon as one adopted node existed, so
    a page with an unadopted second block (missing point values and rows) was
    certified as adopted and then recorded in the signed baseline.
    """
    nodes = [_table_node("thông_tư_105_table_p48_a", BLOCK_A)]
    result = _audited_page(monkeypatch, TWO_BLOCK_PAGE, nodes)
    assert result["vl"]["scored_blocks"] == 2
    assert result["vl"]["adopted_blocks"] == 1
    assert result["drift"]["missing_point_values"] == 1
    assert result["rows"]["missing_rows_count"] == 1
    assert result["status"] == "PARTIAL"


def test_a_fully_adopted_two_block_page_is_adopted(monkeypatch):
    """Both score-bearing blocks carried + empty drift => ADOPTED."""
    nodes = [
        _table_node("thông_tư_105_table_p48_a", BLOCK_A),
        _table_node("thông_tư_105_table_p48_b", BLOCK_B),
    ]
    result = _audited_page(monkeypatch, TWO_BLOCK_PAGE, nodes)
    assert result["vl"]["adopted_blocks"] == 2
    assert result["drift"]["missing_point_values"] == 0
    assert result["status"] == "ADOPTED"


def test_an_extra_corpus_row_blocks_adopted(monkeypatch):
    """A corpus row the VL reference does not have blocks ADOPTED (empty drift)."""
    extra = (
        "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
        "| 192 | Bệnh dư thêm ở corpus | 4 |\n"
    )
    nodes = [
        _table_node("thông_tư_105_table_p48_a", BLOCK_A),
        _table_node("thông_tư_105_table_p48_b", BLOCK_B),
        _table_node("thông_tư_105_table_p48_extra", extra),
    ]
    result = _audited_page(monkeypatch, TWO_BLOCK_PAGE, nodes)
    assert result["vl"]["adopted_blocks"] == 2
    assert result["rows"]["extra_tt_groups"] == 1
    assert result["status"] != "ADOPTED"
    assert result["status"] == "SCORES_PRESENT"


def test_two_corpus_table_nodes_keep_their_boundary(monkeypatch):
    """Joining table nodes without a blank line merges them (QA4-03).

    The second node has no score column: with a merged run it disappears into
    the first table and the diagnostic ``corpus_blocks_without_score_header``
    reports nothing.  The node contents are stripped on purpose: real corpus
    contents carry no trailing newline, and the trailing newline of the
    fixtures would mask a reverted join (QA5 NIT-8).
    """
    nodes = [
        _table_node("thông_tư_105_table_p48_a", BLOCK_A.strip()),
        _table_node("thông_tư_105_table_p49_muc3", SCORELESS_TABLE.strip(), page=48),
    ]
    result = _audited_page(monkeypatch, TWO_BLOCK_PAGE, nodes)
    skipped = result["header_diagnostics"]["corpus_blocks_without_score_header"]
    assert len(skipped) == 1
    assert skipped[0]["headers"] == ["TT", "TÊN BỆNH", "MÃ BỆNH"]


def test_validate_entry_rejects_a_wrong_vl_source():
    """The declared VL reference must be the reference of the entry's page (QA4-05)."""
    entry = _entry(vl_source="data/_backup/p29_vl_texts/p47.txt")
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert any("vl_source" in error for error in errors)


def test_validate_entry_rejects_a_target_on_another_page():
    """A target node of another page must not receive this page's VL text (QA4-05)."""
    from appendix_fidelity_core import sha256_text

    nodes = [
        {
            "id": "thông_tư_105_table_p47",
            "document_id": "thông_tư_105",
            "level": "TABLE",
            "page_number": 47,
            "content": BLOCK_A,
            "metadata": {},
        }
    ]
    entry = _entry(
        action="replace_node",
        page=48,
        vl_source="data/_backup/p29_vl_texts/p48.txt",
        target_node_id="thông_tư_105_table_p47",
        content_sha256=sha256_text(ONE_BLOCK.strip()),
        drop_node_ids=[],
    )
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in nodes})
    assert any("not page 48" in error for error in errors)


# ---------------------------------------------------------------------------
# QA round 5: instance counting, drop provenance, unverifiable pages,
# unreadable baseline, fixture hygiene
# ---------------------------------------------------------------------------

EMPTY_SCORED_BLOCK = (
    "| TT | Bệnh tật | Điểm |\n| --- | --- | --- |\n"
    "| 1 | Bệnh trống điểm dài | E |\n"
)


def test_block_coverage_counts_instances_not_distinct_texts():
    """Two identical blocks need two corpus occurrences (QA5 MINOR-1)."""
    coverage = block_coverage([EMPTY_SCORED_BLOCK], [EMPTY_SCORED_BLOCK, EMPTY_SCORED_BLOCK])
    assert coverage["covered"] == 1
    assert coverage["uncovered"] == 1

    coverage = block_coverage(
        [EMPTY_SCORED_BLOCK, EMPTY_SCORED_BLOCK],
        [EMPTY_SCORED_BLOCK, EMPTY_SCORED_BLOCK],
    )
    assert coverage["covered"] == 2
    assert coverage["covered_exact"] == 2


def test_a_duplicated_empty_block_adopted_once_is_not_adopted(monkeypatch):
    """One node cannot cover two identical score-bearing blocks (QA5 MINOR-1).

    With distinct-text counting the page read ADOPTED with a single adopted
    node although the second identical block was never adopted.
    """
    vl_text = "Phần một\n" + EMPTY_SCORED_BLOCK + "\nPhần hai\n" + EMPTY_SCORED_BLOCK
    nodes = [_table_node("thông_tư_105_table_p48_dup", EMPTY_SCORED_BLOCK.strip())]
    result = _audited_page(monkeypatch, vl_text, nodes)
    assert result["vl"]["scored_blocks"] == 2
    assert result["vl"]["adopted_blocks"] == 1
    assert result["status"] != "ADOPTED"

    nodes = [
        _table_node("thông_tư_105_table_p48_dup_a", EMPTY_SCORED_BLOCK.strip()),
        _table_node("thông_tư_105_table_p48_dup_b", EMPTY_SCORED_BLOCK.strip()),
    ]
    result = _audited_page(monkeypatch, vl_text, nodes)
    assert result["vl"]["adopted_blocks"] == 2
    assert result["status"] == "ADOPTED"


def test_validate_entry_rejects_a_drop_on_another_page():
    """A signed entry must not drop a node of another page (QA5 MINOR-2)."""
    from appendix_fidelity_core import sha256_text

    nodes = _nodes() + [
        {
            "id": "thông_tư_105_text_0300",
            "document_id": "thông_tư_105",
            "level": "DOCUMENT",
            "content": "Trang khác",
            "page_number": 30,
        }
    ]
    entry = _entry(
        page=48,
        vl_source="data/_backup/p29_vl_texts/p48.txt",
        content_sha256=sha256_text(ONE_BLOCK.strip()),
        drop_node_ids=["thông_tư_105_text_0300"],
    )
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in nodes})
    assert any("drop id" in error and "not page 48" in error for error in errors)


def test_validate_entry_rejects_a_target_whose_page_cannot_be_verified():
    """A target without page info must be refused, not silently skipped (QA5 MINOR-3)."""
    from appendix_fidelity_core import sha256_text

    nodes = [
        {
            "id": "thông_tư_105_table_p48",
            "document_id": "thông_tư_105",
            "level": "TABLE",
            "content": BLOCK_A,
            "metadata": {},
        }
    ]
    entry = _entry(
        action="replace_node",
        page=48,
        vl_source="data/_backup/p29_vl_texts/p48.txt",
        target_node_id="thông_tư_105_table_p48",
        content_sha256=sha256_text(ONE_BLOCK.strip()),
        drop_node_ids=[],
    )
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in nodes})
    assert any("cannot be verified" in error for error in errors)


def test_validate_entry_reads_the_clean_layer_page_numbers():
    """Clean records carry ``page_numbers`` (a list), not ``page_number`` (QA5 MINOR-3)."""
    from appendix_fidelity_core import sha256_text

    nodes = [
        {
            "id": "thông_tư_105_table_p48",
            "document_id": "thông_tư_105",
            "content": BLOCK_A,
            "page_numbers": [47],
        }
    ]
    entry = _entry(
        action="replace_node",
        page=48,
        vl_source="data/_backup/p29_vl_texts/p48.txt",
        target_node_id="thông_tư_105_table_p48",
        content_sha256=sha256_text(ONE_BLOCK.strip()),
        drop_node_ids=[],
    )
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in nodes})
    assert any("not page 48" in error for error in errors)

    nodes[0]["page_numbers"] = [48]
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in nodes})
    assert not any("page" in error for error in errors)


def test_validate_entry_rejects_a_foreign_document_id():
    """The tool only writes the TT105 corpus files (QA5 MINOR-3)."""
    entry = _entry(document_id="thông_tư_88")
    errors = validate_entry(entry, [ONE_BLOCK], {node["id"]: node for node in _nodes()})
    assert any("document_id" in error for error in errors)


def test_baseline_failures_reports_an_unreadable_baseline(tmp_path):
    """A corrupt baseline is a gate failure with a message, not a traceback (QA5 NIT-7)."""
    from audit_appendix_fidelity import baseline_failures

    report_pages = [_report_page()]
    for name, content in [("empty.json", ""), ("garbage.json", "{not json")]:
        path = tmp_path / name
        path.write_text(content, encoding="utf-8")
        failures = baseline_failures(report_pages, path)
        assert failures
        assert "cannot be read as JSON" in failures[0]

    path = tmp_path / "shapeless.json"
    path.write_text(json.dumps({"pages": [{"status": "ADOPTED"}]}), encoding="utf-8")
    failures = baseline_failures(report_pages, path)
    assert any("numeric 'page'" in failure for failure in failures)
