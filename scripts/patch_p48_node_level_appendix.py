"""Adopt PaddleOCR-VL appendix text at TABLE-BLOCK level (P48).

``scripts/patch_p29_vl_appendix.py`` maps one VL page to exactly one corpus
node (``..._table_pNN``) and deletes the remaining fragments with a
``hierarchy_path`` heuristic.  A PDF page can carry several logical tables —
TT105 p49 holds the Mục II point table (rows 191-205) *and* the Mục III ICD
table — so that mapping overwrites evidence (the P29 -> P37/P39 failure).

This tool therefore works from an explicit manifest
(``docs/quality/appendix_table_adoption.json``).  Every entry names the VL
source, the exact table block inside it, the target node, the node ids to
drop and the owner ruling.  Entries whose status is not ``approved`` are
never applied, and the tool refuses to touch an owner-verified node without
an ``owner_ruling_ref``.

Usage:
    backend/.venv/Scripts/python.exe scripts/patch_p48_node_level_appendix.py --detect
    backend/.venv/Scripts/python.exe scripts/patch_p48_node_level_appendix.py            # dry-run
    backend/.venv/Scripts/python.exe scripts/patch_p48_node_level_appendix.py --apply
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(ROOT / "scripts"))

from appendix_fidelity_core import (  # noqa: E402
    is_single_table_block,
    number_delta,
    numbers_equal,
    sha256_text,
    split_table_blocks,
)

TEXTS_DIR = ROOT / "data/_backup/p29_vl_texts"
RUNTIME = ROOT / "data/processed/thông_tư_105.json"
EXPERIMENT = ROOT / "data_experiments/qwen3.5-2b/data/processed/thông_tư_105.json"
CLEAN = ROOT / "data_experiments/qwen3.5-2b/data/finetune/corpus_clean.jsonl"
BACKUP_ROOT = ROOT / "data/_backup"
MANIFEST = ROOT / "docs/quality/appendix_table_adoption.json"
REPORT_PATH = ROOT / "data/exports/analysis/p48_node_level_patch_report.json"
PAGES = range(23, 50)
DOC_ID = "thông_tư_105"
REQUIRED_ENTRY_FIELDS = (
    "id",
    "document_id",
    "page",
    "logical_table",
    "action",
    "target_node_id",
    "vl_source",
    "vl_block_index",
    "content_sha256",
    "status",
)
SUPPORTED_ACTIONS = {"create_node", "replace_node"}
# Evidence of Mục III (owner-verified): the table, its heading and its lead-in.
# These nodes carry the owner signature of P39 — no manifest entry may ever
# replace or drop them, whatever the ruling says.
PROTECTED_NODE_IDS = {
    "thông_tư_105_table_p49",
    "thông_tư_105_text_1068",
    "thông_tư_105_text_1069",
}


def load_manifest(path: Path) -> list[dict[str, Any]]:
    """Read the adoption manifest entries."""
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return list(payload.get("entries", []))


def load_blocks(page: int) -> list[str]:
    """Table blocks of the VL reference text of one appendix page."""
    path = TEXTS_DIR / f"p{page}.txt"
    if not path.is_file():
        return []
    return split_table_blocks(path.read_text(encoding="utf-8").strip())


def corpus_table_ids(nodes: list[dict], page: int) -> list[str]:
    return [
        str(node.get("id"))
        for node in nodes
        if int(node.get("page_number") or 0) == page and str(node.get("level")) == "TABLE"
    ]


def corpus_fragment_ids(nodes: list[dict], page: int) -> list[str]:
    return [
        str(node.get("id"))
        for node in nodes
        if int(node.get("page_number") or 0) == page and str(node.get("level")) != "TABLE"
    ]


def detect(pages: list[int]) -> list[dict[str, Any]]:
    """List the pages whose PDF content holds more than one logical table."""
    runtime_nodes = json.loads(RUNTIME.read_text(encoding="utf-8"))["nodes"]
    rows: list[dict[str, Any]] = []
    for page in pages:
        blocks = load_blocks(page)
        tables = corpus_table_ids(runtime_nodes, page)
        fragments = corpus_fragment_ids(runtime_nodes, page)
        logical_tables = len(tables) + (1 if fragments else 0)
        rows.append(
            {
                "page": page,
                "vl_blocks": len(blocks),
                "corpus_tables": tables,
                "corpus_fragments": len(fragments),
                "logical_tables": logical_tables,
                "multi_table": logical_tables > 1 or len(blocks) > 1,
            }
        )
    return rows


def _node_pages(node: dict[str, Any]) -> set[int]:
    """Pages a corpus node belongs to, across the three layer shapes.

    Runtime/experiment nodes carry ``page_number`` (int); clean-layer records
    carry ``page_numbers`` (list).  An empty set means the page cannot be
    verified — callers must refuse rather than silently skip the check.
    """
    pages: set[int] = set()
    single = node.get("page_number")
    if single is not None:
        pages.add(int(single))
    multi = node.get("page_numbers")
    if isinstance(multi, (list, tuple)):
        pages.update(int(item) for item in multi if item is not None)
    return pages


def validate_entry(entry: dict[str, Any], blocks: list[str], nodes_by_id: dict[str, dict]) -> list[str]:
    """Return the reasons why an entry must not be applied (empty = valid)."""
    errors: list[str] = []
    for field in REQUIRED_ENTRY_FIELDS:
        if entry.get(field) in (None, ""):
            errors.append(f"missing field '{field}'")
    if errors:
        return errors

    if str(entry["document_id"]) != DOC_ID:
        # This tool only writes the TT105 corpus files; an entry for another
        # document would create a foreign node inside them.
        errors.append(
            f"document_id {entry['document_id']!r} is not the corpus document "
            f"{DOC_ID!r} (this tool only writes the TT105 corpus)"
        )

    action = str(entry.get("action") or "")
    if action not in SUPPORTED_ACTIONS:
        errors.append(
            f"unsupported action '{action}' (allowed: {', '.join(sorted(SUPPORTED_ACTIONS))})"
        )

    if not entry.get("owner_ruling_ref"):
        errors.append("missing owner_ruling_ref (owner must sign the corpus change)")

    page = int(entry["page"])
    vl_source = str(entry.get("vl_source") or "").replace("\\", "/")
    # The source must be the VL reference of this page: a wrong (but existing)
    # reference would silently adopt another page's table into this one.
    expected_sources = {f"data/_backup/p29_vl_texts/p{page}.txt", f"p{page}.txt"}
    if vl_source not in expected_sources:
        errors.append(
            f"vl_source {vl_source!r} is not the VL reference of page {page} "
            f"(expected {sorted(expected_sources)})"
        )

    index = int(entry["vl_block_index"])
    if index < 0 or index >= len(blocks):
        errors.append(f"vl_block_index {index} out of range (page has {len(blocks)} blocks)")
        return errors

    block = blocks[index]
    if sha256_text(block.strip()) != str(entry["content_sha256"]):
        errors.append("content_sha256 does not match the current VL block")
    if not is_single_table_block(block):
        errors.append("VL block is not a single well-formed table (one header, one separator, uniform cells)")

    target_id = str(entry["target_node_id"])
    if target_id in PROTECTED_NODE_IDS:
        errors.append(
            f"target node {target_id} is protected evidence (Mục III) and can never be replaced"
        )
    drop_ids = {str(node_id) for node_id in entry.get("drop_node_ids", [])}
    if target_id in drop_ids:
        # The entry would delete the very node it adopts: the corpus would end
        # up without the target while the run still reports APPLIED.
        errors.append(
            f"target node {target_id} is also listed in drop_node_ids "
            "(an entry cannot adopt and drop the same node)"
        )
    target = nodes_by_id.get(target_id)
    if target is not None:
        target_pages = _node_pages(target)
        if not target_pages:
            # A node whose page cannot be verified must not be replaced
            # silently: the page check would be skipped entirely.
            errors.append(
                f"target node {target_id} has no page_number/page_numbers "
                "(its page cannot be verified)"
            )
        elif page not in target_pages:
            # Replacing a node of another page with this page's VL text would
            # put a table on the wrong page without anyone noticing.
            errors.append(
                f"target node {target_id} is on page(s) {sorted(target_pages)}, "
                f"not page {page}"
            )
        target_document = str(target.get("document_id") or "")
        if target_document and target_document != str(entry["document_id"]):
            errors.append(
                f"target node {target_id} belongs to {target_document!r}, "
                f"not {entry['document_id']!r}"
            )
    if action == "create_node" and target is not None:
        errors.append(f"target node {target_id} already exists")
    if action == "replace_node" and target is None:
        errors.append(f"target node {target_id} not found")
    if target is not None:
        metadata = target.get("metadata") or {}
        if metadata.get("verification_status") == "owner_manual_verified":
            if not entry.get("owner_ruling_ref"):
                errors.append("target node is owner-verified and needs an owner_ruling_ref")
        updates = entry.get("metadata_updates") or {}
        keeps_vlm_flag = updates.get("vlm_rectified", metadata.get("vlm_rectified"))
        keeps_hitl_flag = updates.get("hitl_rectified", metadata.get("hitl_rectified"))
        if keeps_vlm_flag or keeps_hitl_flag:
            backup = metadata.get("raw_content_backup")
            if not backup:
                errors.append("target node carries a rectification flag without raw_content_backup")
            elif not numbers_equal(str(backup), block):
                errors.append(
                    "number-lock would break: raw_content_backup numbers differ from the VL block "
                    "(declare metadata_updates to clear the rectification flag)"
                )
    for node_id in entry.get("drop_node_ids", []):
        if str(node_id) in PROTECTED_NODE_IDS:
            errors.append(
                f"drop id {node_id} is protected evidence (Mục III) and can never be dropped"
            )
        dropped = nodes_by_id.get(str(node_id))
        if dropped is None:
            errors.append(f"drop id not found in the corpus: {node_id}")
            continue
        dropped_pages = _node_pages(dropped)
        if not dropped_pages:
            errors.append(
                f"drop id {node_id} has no page_number/page_numbers "
                "(its page cannot be verified)"
            )
        elif page not in dropped_pages:
            # A signed entry must not drop a node of another page: the adoption
            # replaces this page's fragments, nothing else.
            errors.append(
                f"drop id {node_id} is on page(s) {sorted(dropped_pages)}, not page {page}"
            )
        dropped_document = str(dropped.get("document_id") or "")
        if dropped_document and dropped_document != str(entry["document_id"]):
            errors.append(
                f"drop id {node_id} belongs to {dropped_document!r}, "
                f"not {entry['document_id']!r}"
            )
    return errors


def new_table_node(entry: dict[str, Any], block: str) -> dict[str, Any]:
    """Build the corpus node of an adopted table block."""
    return {
        "id": str(entry["target_node_id"]),
        "document_id": str(entry["document_id"]),
        "document_name": str(entry.get("document_name") or "Thông tư 105"),
        "level": "TABLE",
        "title": str(entry.get("title") or f"Bảng phụ lục tiêu chuẩn sức khỏe (Trang {entry['page']})"),
        "content": block,
        "page_number": int(entry["page"]),
        "parent_id": str(entry.get("parent_id") or ""),
        "order": int(entry.get("order") or 0),
        "metadata": dict(entry.get("metadata") or {}),
    }


def insertion_index(nodes: list[dict], entry: dict[str, Any]) -> int:
    """Where a new table node must land to keep the reading order of the PDF.

    The node takes the place of the first fragment it replaces; without drop
    ids the manifest ``order`` decides the position inside the page.  Appending
    at the end of the page would put a Mục II table behind the Mục III heading
    and break the chunk order.
    """
    drop_ids = {str(node_id) for node_id in entry.get("drop_node_ids", [])}
    for index, node in enumerate(nodes):
        if str(node.get("id")) in drop_ids:
            return index
    page = int(entry["page"])
    order = int(entry.get("order") or 0)
    for index, node in enumerate(nodes):
        node_page = int(node.get("page_number") or 0)
        if node_page == page and int(node.get("order") or 0) > order:
            return index
        if node_page > page:
            return index
    return len(nodes)


def apply_entry(nodes: list[dict], entry: dict[str, Any], block: str) -> tuple[list[dict], dict[str, Any]]:
    """Apply one approved entry to a node list."""
    by_id = {str(node.get("id")): node for node in nodes}
    report: dict[str, Any] = {
        "entry": entry["id"],
        "page": entry["page"],
        "action": entry["action"],
        "target_node_id": entry["target_node_id"],
    }

    if entry["action"] == "replace_node":
        node = by_id[str(entry["target_node_id"])]
        old_content = str(node.get("content") or "")
        node["content"] = block
        if entry.get("title"):
            node["title"] = str(entry["title"])
        for key, value in (entry.get("metadata_updates") or {}).items():
            metadata = node.setdefault("metadata", {})
            metadata[key] = value
        report["replaced"] = True
        report["numbers"] = number_delta(old_content, block)
    elif entry["action"] == "create_node":
        node = new_table_node(entry, block)
        insert_at = insertion_index(nodes, entry)
        nodes.insert(insert_at, node)
        report["replaced"] = False
        report["inserted_at"] = insert_at
    else:
        raise ValueError(f"unsupported action '{entry['action']}'")

    dropped = [str(node_id) for node_id in entry.get("drop_node_ids", [])]
    if dropped:
        drop_set = set(dropped)
        nodes = [candidate for candidate in nodes if str(candidate.get("id")) not in drop_set]
    report["dropped_ids"] = dropped
    report["nodes_after"] = len(nodes)
    return nodes, report


def apply_to_layer(
    nodes: list[dict], entries: list[dict[str, Any]], layer: str
) -> tuple[list[dict], list[dict[str, Any]]]:
    """Apply every approved entry to one corpus layer."""
    reports: list[dict[str, Any]] = []
    for entry in entries:
        blocks = load_blocks(int(entry["page"]))
        by_id = {str(node.get("id")): node for node in nodes}
        errors = validate_entry(entry, blocks, by_id)
        if errors:
            reports.append({"entry": entry["id"], "layer": layer, "applied": False, "errors": errors})
            continue
        nodes, report = apply_entry(nodes, entry, blocks[int(entry["vl_block_index"])])
        report["layer"] = layer
        report["applied"] = True
        reports.append(report)
    return nodes, reports


def layer_nodes(path: Path) -> list[dict]:
    """Nodes of a runtime/experiment corpus layer."""
    return json.loads(path.read_text(encoding="utf-8"))["nodes"]


def clean_records() -> list[dict]:
    """Records of the clean-corpus layer."""
    return [
        json.loads(line)
        for line in CLEAN.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def preflight(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate every approved entry against every layer before writing.

    A refusal in one layer aborts the whole transaction: the layers must never
    drift apart (runtime adopted, experiment not, clean adopted).
    """
    refusals: list[dict[str, Any]] = []
    for layer, path in (("runtime", RUNTIME), ("experiment", EXPERIMENT)):
        by_id = {str(node.get("id")): node for node in layer_nodes(path)}
        for entry in entries:
            blocks = load_blocks(int(entry["page"]))
            errors = validate_entry(entry, blocks, by_id)
            if errors:
                refusals.append(
                    {"entry": entry["id"], "layer": layer, "applied": False, "errors": errors}
                )
    tt_records = [record for record in clean_records() if str(record.get("document_id")) == DOC_ID]
    by_id = {str(record.get("id")): record for record in tt_records}
    for entry in entries:
        blocks = load_blocks(int(entry["page"]))
        errors = validate_entry(entry, blocks, by_id)
        if errors:
            refusals.append(
                {"entry": entry["id"], "layer": "clean", "applied": False, "errors": errors}
            )
    return refusals


def stage_json(path: Path, payload: Any) -> Path:
    """Write a JSON payload to a temp file next to the target (no replace)."""
    handle = tempfile.NamedTemporaryFile(mode="wb", delete=False, dir=str(path.parent), suffix=".tmp")
    try:
        handle.write(json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
        handle.close()
    except BaseException:
        handle.close()
        Path(handle.name).unlink(missing_ok=True)
        raise
    return Path(handle.name)


def stage_jsonl(path: Path, records: list[dict]) -> Path:
    """Write JSONL records to a temp file next to the target (no replace)."""
    handle = tempfile.NamedTemporaryFile(mode="wb", delete=False, dir=str(path.parent), suffix=".tmp")
    try:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False).encode("utf-8") + b"\n")
        handle.close()
    except BaseException:
        handle.close()
        Path(handle.name).unlink(missing_ok=True)
        raise
    return Path(handle.name)


def write_atomic_json(path: Path, payload: Any) -> None:
    """Write JSON atomically (temp file + replace)."""
    staged = stage_json(path, payload)
    try:
        os.replace(staged, path)
    except BaseException:
        staged.unlink(missing_ok=True)
        raise


def write_atomic_jsonl(path: Path, records: list[dict]) -> None:
    """Write JSONL atomically (temp file + replace)."""
    staged = stage_jsonl(path, records)
    try:
        os.replace(staged, path)
    except BaseException:
        staged.unlink(missing_ok=True)
        raise


def backup_file_for(target: Path, backup_dir: Path) -> Path:
    """Backup copy of one corpus layer."""
    label = {RUNTIME: "runtime", EXPERIMENT: "experiment", CLEAN: "clean"}[target]
    return backup_dir / f"{label}_{target.name}"


def targets_missing(payloads: dict[Path, Any], entries: list[dict[str, Any]]) -> list[str]:
    """Targets that are not in every layer after the apply.

    A target that vanished (an entry that adopted and dropped the same node)
    would leave the layers without the adopted table while the run reports
    APPLIED, so the transaction is refused before anything is written.
    """
    missing: list[str] = []
    runtime_ids = {str(node.get("id")) for node in payloads[RUNTIME].get("nodes", [])}
    experiment_ids = {str(node.get("id")) for node in payloads[EXPERIMENT].get("nodes", [])}
    clean_ids = {str(record.get("id")) for record in payloads.get(CLEAN, [])}
    for entry in entries:
        target = str(entry["target_node_id"])
        for layer, ids in (
            ("runtime", runtime_ids),
            ("experiment", experiment_ids),
            ("clean", clean_ids),
        ):
            if target not in ids:
                missing.append(f"{entry['id']}: target {target} is missing from the {layer} layer")
    return missing


def validate_layer_schema(payloads: dict[Path, Any]) -> list[str]:
    """Schema checks of the three layers, run before anything is written.

    The clean layer stores ``hierarchy_path`` as a list; a record that breaks
    that convention would make the adopted corpus unreadable for the
    fine-tune pipeline, so the transaction is refused instead of written.
    """
    errors: list[str] = []
    for label, path in (("runtime", RUNTIME), ("experiment", EXPERIMENT)):
        payload = payloads.get(path)
        nodes = (payload or {}).get("nodes")
        if not isinstance(nodes, list):
            errors.append(f"{label} layer has no node list")
            continue
        for node in nodes:
            if not isinstance(node, dict) or not str(node.get("id") or ""):
                errors.append(f"{label} layer has a node without id")
            elif "content" not in node:
                errors.append(f"{label} node {node.get('id')} has no content")
    for record in payloads.get(CLEAN, []):
        if not isinstance(record, dict):
            errors.append("clean layer has a record that is not an object")
            continue
        if not isinstance(record.get("hierarchy_path"), list):
            errors.append(
                f"clean record {record.get('id')} has a non-list hierarchy_path "
                f"({type(record.get('hierarchy_path')).__name__})"
            )
        if "content" not in record:
            errors.append(f"clean record {record.get('id')} has no content")
    return errors


def commit_layers(payloads: dict[Path, Any], backup_dir: Path, report_path: Path, report: dict) -> None:
    """Stage every layer, then commit them; roll back when a write fails.

    A failure while writing the second layer must not leave the first layer
    adopted: the transaction restores every committed file from the backup it
    took before writing.
    """
    staged: list[tuple[Path, Path]] = []
    committed: list[Path] = []
    report_staged: Path | None = None
    try:
        for target, payload, writer in (
            (RUNTIME, payloads[RUNTIME], stage_json),
            (EXPERIMENT, payloads[EXPERIMENT], stage_json),
            (CLEAN, payloads[CLEAN], stage_jsonl),
        ):
            staged.append((writer(target, payload), target))
        report_staged = stage_json(report_path, report)
        for temp_path, target in staged:
            os.replace(temp_path, target)
            committed.append(target)
        os.replace(report_staged, report_path)
    except BaseException:
        for target in committed:
            backup = backup_file_for(target, backup_dir)
            if backup.is_file():
                shutil.copy2(backup, target)
        report_path.unlink(missing_ok=True)
        for temp_path, _ in staged:
            temp_path.unlink(missing_ok=True)
        if report_staged is not None:
            report_staged.unlink(missing_ok=True)
        raise


def clean_layer_record(entry: dict[str, Any], block: str) -> dict[str, Any]:
    """Build the clean-corpus record of an adopted table block.

    The clean layer stores ``hierarchy_path`` as a JSON array — the convention
    of every existing record (6756/6756 records of the current corpus) — not
    as the repr of a list.
    """
    return {
        "id": str(entry["target_node_id"]),
        "document_id": str(entry["document_id"]),
        "page_numbers": [int(entry["page"])],
        "hierarchy_path": list(entry.get("hierarchy_path") or []),
        "content": block,
        "source_sha256": sha256_text(block),
    }


def apply_to_clean_layer(records: list[dict], entries: list[dict[str, Any]]) -> tuple[list[dict], list[dict]]:
    """Apply every approved entry to the clean-corpus layer."""
    reports: list[dict] = []
    for entry in entries:
        blocks = load_blocks(int(entry["page"]))
        tt_records = [record for record in records if str(record.get("document_id")) == DOC_ID]
        by_id = {str(record.get("id")): record for record in tt_records}
        errors = validate_entry(entry, blocks, by_id)
        if errors:
            reports.append({"entry": entry["id"], "layer": "clean", "applied": False, "errors": errors})
            continue
        block = blocks[int(entry["vl_block_index"])]
        dropped = {str(node_id) for node_id in entry.get("drop_node_ids", [])}
        records = [record for record in records if str(record.get("id")) not in dropped]
        if entry["action"] == "replace_node":
            for record in records:
                if str(record.get("id")) == str(entry["target_node_id"]):
                    record["content"] = block
                    record["source_sha256"] = sha256_text(block)
                    if entry.get("hierarchy_path"):
                        record["hierarchy_path"] = list(entry["hierarchy_path"])
        elif entry["action"] == "create_node":
            records.append(clean_layer_record(entry, block))
        else:
            raise ValueError(f"unsupported action '{entry['action']}'")
        reports.append(
            {
                "entry": entry["id"],
                "layer": "clean",
                "applied": True,
                "dropped_ids": sorted(dropped),
                "records_after": len(records),
            }
        )
    return records, reports


def preview(entry: dict[str, Any]) -> str:
    """Validate a not-yet-approved entry against the real corpus (read-only).

    The owner sees what the tool would do once the entry is signed; the
    missing owner ruling is expected here and is not reported as a defect.
    """
    nodes = json.loads(RUNTIME.read_text(encoding="utf-8"))["nodes"]
    by_id = {str(node.get("id")): node for node in nodes}
    blocks = load_blocks(int(entry["page"]))
    errors = [error for error in validate_entry(entry, blocks, by_id) if "owner_ruling_ref" not in error]
    if errors:
        return f"validation FAILED: {errors}"
    return "validation OK (chờ owner ký)"


def relative_to_repo(path: Path) -> str:
    """Repo-relative path when the file lives in the repo, absolute otherwise."""
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detect", action="store_true", help="list pages holding several logical tables")
    parser.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    parser.add_argument("--manifest", default=str(MANIFEST), help="adoption manifest")
    parser.add_argument("--pages", default=None, help="comma-separated pages for --detect (default: 23-49)")
    args = parser.parse_args()

    pages = (
        [int(part) for part in str(args.pages).split(",") if part.strip()]
        if args.pages
        else list(PAGES)
    )

    if args.detect:
        rows = detect(pages)
        print(f"page  vl_blocks  logical_tables  corpus_tables  fragments  multi_table")
        for row in rows:
            print(
                f"  {row['page']:>3}  {row['vl_blocks']:>9}  {row['logical_tables']:>14}  "
                f"{len(row['corpus_tables']):>13}  {row['corpus_fragments']:>9}  {str(row['multi_table']):>11}"
            )
        multi = [row["page"] for row in rows if row["multi_table"]]
        print(f"multi-table pages: {multi}")
        return 0

    entries = load_manifest(Path(args.manifest))
    approved = [entry for entry in entries if str(entry.get("status")) == "approved"]
    pending = [entry for entry in entries if str(entry.get("status")) != "approved"]
    print(f"manifest entries: {len(entries)} | approved: {len(approved)} | not approved: {len(pending)}")
    for entry in pending:
        print(f"  skipped ({entry.get('status')}): {entry.get('id')} — {entry.get('logical_table')} — {preview(entry)}")
    if not approved:
        print("nothing to apply: no entry is approved by the owner")
        # An apply run that changes nothing because the owner has not signed
        # is not a success: automation must be able to tell them apart.
        return 2 if args.apply else 0

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "manifest": relative_to_repo(Path(args.manifest)),
        "layers": [],
    }
    payloads: dict[Path, Any] = {}

    refusals = preflight(approved)
    if refusals:
        for refusal in refusals:
            print(
                f"  REFUSED {refusal['entry']} -> {refusal['layer']}: {refusal['errors']}"
            )
        print("ABORT: the transaction was refused, no layer was written")
        return 1

    for layer, path in (("runtime", RUNTIME), ("experiment", EXPERIMENT)):
        data = json.loads(path.read_text(encoding="utf-8"))
        nodes, layer_reports = apply_to_layer(data["nodes"], approved, layer)
        data["nodes"] = nodes
        payloads[path] = data
        report["layers"].extend(layer_reports)

    clean_records_payload = clean_records()
    clean_records_payload, clean_reports = apply_to_clean_layer(clean_records_payload, approved)
    payloads[CLEAN] = clean_records_payload
    report["layers"].extend(clean_reports)

    for layer_report in report["layers"]:
        if layer_report.get("applied"):
            print(f"  applied {layer_report['entry']} -> {layer_report['layer']}")
        else:
            print(f"  REFUSED {layer_report['entry']} -> {layer_report['layer']}: {layer_report['errors']}")

    if any(not layer_report.get("applied") for layer_report in report["layers"]):
        print("ABORT: a layer refused during apply, no layer was written")
        return 1

    schema_errors = validate_layer_schema(payloads)
    if schema_errors:
        for error in schema_errors[:20]:
            print(f"  SCHEMA ERROR {error}")
        print("ABORT: the layer schema is not consistent, no layer was written")
        return 1

    missing_targets = targets_missing(payloads, approved)
    if missing_targets:
        for error in missing_targets[:20]:
            print(f"  TARGET MISSING {error}")
        print("ABORT: an adopted target is not in every layer, no layer was written")
        return 1

    if not args.apply:
        print("DRY-RUN: no files written. Re-run with --apply to write.")
        if pending:
            print(f"{len(pending)} manifest entries are not approved by the owner and were skipped")
        return 0

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_dir = BACKUP_ROOT / f"p48_node_level_{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    for label, src in (("runtime", RUNTIME), ("experiment", EXPERIMENT), ("clean", CLEAN)):
        shutil.copy2(src, backup_dir / f"{label}_{src.name}")
    print(f"backup: {backup_dir}")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        commit_layers(payloads, backup_dir, REPORT_PATH, report)
    except BaseException as error:  # noqa: BLE001 — the rollback must report the cause
        print(f"ABORT: writing a layer failed ({error}); every layer was restored from the backup")
        return 1
    print(f"report: {REPORT_PATH}")
    print("APPLIED")
    if pending:
        print(f"{len(pending)} manifest entries are not approved by the owner and were skipped")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
