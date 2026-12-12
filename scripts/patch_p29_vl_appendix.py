"""Replace TT105 appendix table nodes (pages 23-49) with PaddleOCR-VL texts.

P29 (plan ``drafts/plans/121126_10_done``): the appendix disease-score tables
were re-extracted with PaddleOCR-VL, verified cell-by-cell by the agent
against 300-DPI page images, and assembled into ``data/_backup/p29_vl_texts/``.
This script applies those texts across the three corpus layers:

  1. runtime processed JSON   (data/processed/thong_tu_105.json)
  2. experiment processed JSON (data_experiments/.../processed/...)
  3. experiment clean corpus   (data_experiments/.../finetune/corpus_clean.jsonl)

Per page 23-49 it rewrites exactly one node (``..._table_pNN``) and deletes
the duplicated garbled "Muc II" fragment nodes on the same pages (their rows
are covered by the VL full-page table). All other nodes are untouched.
Use ``--pages 37,38`` for a narrow BP-pages-only run (no fragment deletion
outside the selected pages; pages 37/38 have no fragments).

Safety (mirroring patch_p12_round3_residual.py): dry-run by default,
``--apply`` writes, full-file backups under ``data/_backup/``, atomic writes,
JSON report. Afterwards rebuild BM25 and re-ingest Qdrant, then restore the
critical-rule anchors (scripts/rebuild_critical_rules.py).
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

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")

TEXTS_DIR = ROOT / "data/_backup/p29_vl_texts"
RUNTIME = ROOT / "data/processed/thông_tư_105.json"
EXPERIMENT = ROOT / "data_experiments/qwen3.5-2b/data/processed/thông_tư_105.json"
CLEAN = ROOT / "data_experiments/qwen3.5-2b/data/finetune/corpus_clean.jsonl"
BACKUP_ROOT = ROOT / "data/_backup"
REPORT_PATH = ROOT / "data/exports/analysis/p29_patch_report.json"
PAGES = range(23, 50)
DOC_ID = "thông_tư_105"


def parse_pages(spec: str | None) -> list[int]:
    """Parse the --pages argument; default keeps the full 23-49 range."""
    if spec is None or not str(spec).strip():
        return list(PAGES)
    pages = sorted({int(part.strip()) for part in str(spec).split(",") if part.strip()})
    if not pages or any(p < 23 or p > 49 for p in pages):
        raise ValueError(f"pages must be a subset of 23-49, got: {spec!r}")
    return pages


def load_texts(pages: list[int]) -> dict[int, str]:
    texts: dict[int, str] = {}
    for page in pages:
        path = TEXTS_DIR / f"p{page}.txt"
        assert path.is_file(), f"missing VL text for page {page}: {path}"
        texts[page] = path.read_text(encoding="utf-8").strip()
    return texts


def is_fragment(node: dict, pages: list[int]) -> bool:
    """Clean-corpus fragment test: Muc II node on selected pages that is not a table node."""
    page_set = set(pages)
    node_pages = node.get("page_numbers") or []
    if not any(p in page_set for p in node_pages):
        return False
    hier = " > ".join(str(x) for x in node.get("hierarchy_path") or [])
    if "Mục II" not in hier:
        return False
    node_id = str(node.get("id") or "")
    return not any(node_id.endswith(f"_table_p{p}") for p in pages)


def patch_nodes(
    nodes: list[dict],
    texts: dict[int, str],
    layer: str,
    fragment_ids: set[str],
    pages: list[int],
) -> dict:
    by_id = {str(n.get("id")): n for n in nodes}
    replaced = []
    for page in pages:
        node_id = f"{DOC_ID}_table_p{page}"
        node = by_id.get(node_id)
        assert node is not None, f"{layer}: missing node {node_id}"
        old_len = len(str(node.get("content") or ""))
        node["content"] = texts[page]
        replaced.append({"id": node_id, "old_chars": old_len, "new_chars": len(texts[page])})
    kept = [n for n in nodes if str(n.get("id")) not in fragment_ids]
    deleted = [str(n.get("id")) for n in nodes if str(n.get("id")) in fragment_ids]
    missing = sorted(fragment_ids - set(by_id))
    return {
        "layer": layer,
        "nodes_before": len(nodes),
        "nodes_after": len(kept),
        "replaced": replaced,
        "deleted_ids": deleted,
        "fragment_ids_missing": missing,
    }, kept


def write_atomic_json(path: Path, payload: dict) -> None:
    handle = tempfile.NamedTemporaryFile(
        mode="wb", delete=False, dir=str(path.parent), suffix=".tmp"
    )
    try:
        handle.write(json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
        handle.close()
        os.replace(handle.name, path)
    except BaseException:
        handle.close()
        Path(handle.name).unlink(missing_ok=True)
        raise


def write_atomic_jsonl(path: Path, records: list[dict]) -> None:
    handle = tempfile.NamedTemporaryFile(
        mode="wb", delete=False, dir=str(path.parent), suffix=".tmp"
    )
    try:
        for rec in records:
            handle.write(json.dumps(rec, ensure_ascii=False).encode("utf-8") + b"\n")
        handle.close()
        os.replace(handle.name, path)
    except BaseException:
        handle.close()
        Path(handle.name).unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    parser.add_argument(
        "--pages",
        default=None,
        help="comma-separated subset of 23-49 (default: all). Narrow runs delete no fragments outside selected pages.",
    )
    args = parser.parse_args()

    pages = parse_pages(args.pages)
    texts = load_texts(pages)
    report: dict = {"generated_at": datetime.now(timezone.utc).isoformat(), "layers": []}
    payloads: dict[Path, object] = {}

    # Fragment ids are defined once from the clean corpus (only layer whose
    # nodes carry hierarchy_path); processed layers share the same node ids.
    clean_records = [
        json.loads(l) for l in CLEAN.read_text(encoding="utf-8").splitlines() if l.strip()
    ]
    fragment_ids = {
        str(r.get("id"))
        for r in clean_records
        if str(r.get("document_id") or "") == DOC_ID and is_fragment(r, pages)
    }
    print(f"fragment ids (from clean corpus): {len(fragment_ids)}")

    for layer, path in (("runtime", RUNTIME), ("experiment", EXPERIMENT)):
        data = json.loads(path.read_text(encoding="utf-8"))
        info, kept = patch_nodes(data["nodes"], texts, layer, fragment_ids, pages)
        data["nodes"] = kept
        payloads[path] = data
        report["layers"].append(info)

    records = clean_records
    tt105_idx = [i for i, r in enumerate(records) if str(r.get("document_id") or "") == DOC_ID]
    tt_nodes = [records[i] for i in tt105_idx]
    info, _kept_tt = patch_nodes(tt_nodes, texts, "clean", fragment_ids, pages)
    info["total_records"] = len(records)
    report["layers"].append(info)
    # patch_nodes mutated the TT105 dicts in place; drop deleted fragments.
    deleted_ids = set(info["deleted_ids"])
    new_records = [r for r in records if str(r.get("id")) not in deleted_ids]
    payloads[CLEAN] = new_records

    for info in report["layers"]:
        print(
            f"{info['layer']}: nodes {info['nodes_before']} -> {info['nodes_after']} "
            f"(deleted fragments: {len(info['deleted_ids'])}, missing ids: "
            f"{len(info['fragment_ids_missing'])})"
        )
    print(f"deleted sample: {report['layers'][0]['deleted_ids'][:8]}")

    if not args.apply:
        print("DRY-RUN: no files written. Re-run with --apply to write.")
        return 0

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_dir = BACKUP_ROOT / f"p29_vl_appendix_{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    for label, src in (("runtime", RUNTIME), ("experiment", EXPERIMENT), ("clean", CLEAN)):
        shutil.copy2(src, backup_dir / f"{label}_{src.name}")
    print(f"backup: {backup_dir}")

    write_atomic_json(RUNTIME, payloads[RUNTIME])
    write_atomic_json(EXPERIMENT, payloads[EXPERIMENT])
    write_atomic_jsonl(CLEAN, payloads[CLEAN])
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    write_atomic_json(REPORT_PATH, report)
    print(f"report: {REPORT_PATH}")
    print("APPLIED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
