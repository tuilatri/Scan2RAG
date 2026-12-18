"""P71 - surgical rollback of selected lots.

The patch tool writes one full-file backup per lot
(``data/_backup/p69_<lot>_<stamp>/``). Restoring such a file would undo every
lot applied before it, so this script performs a **surgical** rollback instead:
only the nodes of the selected lots go back to the content they had in their
own backup. Every other patched node stays patched.

The script touches the three corpus layers only:

* ``data/processed/<document>.json`` (runtime)
* ``data_experiments/qwen3.5-2b/data/processed/<document>.json`` (experiment)
* ``data_experiments/qwen3.5-2b/data/finetune/corpus_clean.jsonl`` (clean)

For the clean layer the ``source_sha256`` of the restored record is taken from
the backup as well, so the layer stays self-consistent.

Usage:
    python scripts/p71_rollback_lots.py --manifest <manifest> --lots <lot,lot,...>
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

BACKUP_ROOT = ROOT / "data" / "_backup"
RUNTIME_DIR = ROOT / "data" / "processed"
EXPERIMENT_DIR = ROOT / "data_experiments" / "qwen3.5-2b" / "data" / "processed"
CLEAN_FILE = ROOT / "data_experiments" / "qwen3.5-2b" / "data" / "finetune" / "corpus_clean.jsonl"


def find_backup(lot_id: str) -> Path | None:
    candidates = sorted(path for path in BACKUP_ROOT.glob(f"p69_{lot_id}_*") if path.is_dir())
    return candidates[-1] if candidates else None


def backup_file(backup: Path, prefix: str) -> Path | None:
    return next((path for path in sorted(backup.iterdir()) if path.name.startswith(prefix)), None)


def load_runtime(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_clean(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--lots", required=True, help="comma separated lot ids")
    parser.add_argument("--out", help="report path")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    lots = {str(lot.get("id")): lot for lot in manifest.get("lots", [])}
    selected = [item.strip() for item in args.lots.split(",") if item.strip()]

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dry_run": args.dry_run,
        "lots": [],
        "nodes_restored": 0,
        "problems": [],
    }

    # collect the original content of every node of the selected lots
    originals: dict[str, dict[str, Any]] = {}
    for lot_id in selected:
        lot = lots.get(lot_id)
        if lot is None:
            report["problems"].append(f"unknown lot {lot_id}")
            continue
        backup = find_backup(lot_id)
        if backup is None:
            report["problems"].append(f"no backup for {lot_id}")
            continue
        document = str(lot.get("document_id"))
        runtime_backup = backup_file(backup, "runtime__")
        experiment_backup = backup_file(backup, "experiment__")
        clean_backup = backup_file(backup, "clean__")
        if not (runtime_backup and experiment_backup and clean_backup):
            report["problems"].append(f"incomplete backup for {lot_id}")
            continue
        runtime_nodes = {
            str(node["id"]): node
            for node in load_runtime(runtime_backup).get("nodes", [])
        }
        experiment_nodes = {
            str(node["id"]): node
            for node in load_runtime(experiment_backup).get("nodes", [])
        }
        clean_records = {str(record.get("id")): record for record in load_clean(clean_backup)}
        lot_report = {"lot": lot_id, "document_id": document, "nodes": []}
        for entry in lot.get("entries", []):
            node_id = str(entry.get("node_id"))
            expect = entry.get("expect_in_layers") or {}
            wanted = (
                [layer for layer in ("runtime", "experiment", "clean") if expect.get(layer)]
                if expect
                else ["runtime", "experiment", "clean"]
            )
            original: dict[str, Any] = {"document_id": document}
            missing = False
            for layer in wanted:
                if layer == "runtime":
                    node = runtime_nodes.get(node_id)
                    if node is None:
                        missing = True
                        break
                    original["runtime_content"] = str(node.get("content") or "")
                elif layer == "experiment":
                    node = experiment_nodes.get(node_id)
                    if node is None:
                        missing = True
                        break
                    original["experiment_content"] = str(node.get("content") or "")
                else:
                    record = clean_records.get(node_id)
                    if record is None:
                        missing = True
                        break
                    original["clean_content"] = str(record.get("content") or "")
                    original["clean_source_sha256"] = record.get("source_sha256")
            if missing:
                report["problems"].append(
                    f"{lot_id}: node {node_id} missing in a backup layer ({','.join(wanted)})"
                )
                continue
            originals[node_id] = original
            lot_report["nodes"].append(node_id)
        report["lots"].append(lot_report)

    if not args.dry_run:
        by_document: dict[str, list[str]] = {}
        for node_id, original in originals.items():
            by_document.setdefault(original["document_id"], []).append(node_id)

        for document, node_ids in by_document.items():
            runtime_path = RUNTIME_DIR / f"{document}.json"
            runtime = load_runtime(runtime_path)
            runtime_changed = False
            for node in runtime.get("nodes", []):
                original = originals.get(str(node.get("id")))
                if not original or "runtime_content" not in original:
                    continue
                if str(node.get("content") or "") != original["runtime_content"]:
                    node["content"] = original["runtime_content"]
                    runtime_changed = True
            if runtime_changed:
                runtime_path.write_text(
                    json.dumps(runtime, ensure_ascii=False, indent=2), encoding="utf-8"
                )

            experiment_path = EXPERIMENT_DIR / f"{document}.json"
            if experiment_path.is_file():
                experiment = load_runtime(experiment_path)
                experiment_changed = False
                for node in experiment.get("nodes", []):
                    original = originals.get(str(node.get("id")))
                    if not original or "experiment_content" not in original:
                        continue
                    if str(node.get("content") or "") != original["experiment_content"]:
                        node["content"] = original["experiment_content"]
                        experiment_changed = True
                if experiment_changed:
                    experiment_path.write_text(
                        json.dumps(experiment, ensure_ascii=False, indent=2), encoding="utf-8"
                    )

            clean_records = load_clean(CLEAN_FILE)
            clean_changed = False
            for record in clean_records:
                original = originals.get(str(record.get("id")))
                if not original or "clean_content" not in original:
                    continue
                if str(record.get("content") or "") != original["clean_content"]:
                    record["content"] = original["clean_content"]
                    clean_changed = True
                if original.get("clean_source_sha256") is not None:
                    record["source_sha256"] = original["clean_source_sha256"]
                    clean_changed = True
            if clean_changed:
                CLEAN_FILE.write_text(
                    "\n".join(json.dumps(record, ensure_ascii=False) for record in clean_records)
                    + "\n",
                    encoding="utf-8",
                )

    report["nodes_restored"] = len(originals)
    out = args.out or str(
        ROOT / "data" / "exports" / "analysis" / "p71_rollback_lots.json"
    )
    Path(out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "lots": len(report["lots"]),
                "nodes_restored": report["nodes_restored"],
                "problems": report["problems"],
                "out": out,
            },
            ensure_ascii=True,
        )
    )
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
