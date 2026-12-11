"""Patch the 22 P12 round-3 residual nodes with the owner's corrected texts.

Owner decision (2026-12-11, supersedes P12-00F "keep unchanged"): every
residual node carries an owner-written standard version ("Bản chuẩn") in
``drafts/p12/p12_round_3_residual_22_node_p12_00f.txt``. This script applies
exactly those texts, and only those node ids, across the corpus layers the
ingestion pipeline maintains:

  1. runtime processed JSONs      (data/processed/*.json)
  2. experiment processed JSONs   (data_experiments/qwen3.5-2b/data/processed/*.json)
  3. experiment clean corpus     (data_experiments/qwen3.5-2b/data/finetune/corpus_clean.jsonl)

Safety rules (mirroring patch_signature_timestamp.py):
  - dry-run by default; ``--apply`` writes
  - only node ids parsed from the signed owner sheet may change
  - only the ``content`` field is rewritten; new text must be NFC
  - backup before writing, atomic writes, JSON report with digit-run deltas

After applying, rebuild BM25 (scripts/rebuild_bm25_index.py --apply) and
re-ingest Qdrant (scripts/ingest_chunks_to_qdrant.py) so all layers agree.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_SHEET = ROOT / "drafts/p12/p12_round_3_residual_22_node_p12_00f.txt"
DEFAULT_RUNTIME = ROOT / "data/processed"
DEFAULT_EXPERIMENT = ROOT / "data_experiments/qwen3.5-2b/data/processed"
DEFAULT_CLEAN = ROOT / "data_experiments/qwen3.5-2b/data/finetune/corpus_clean.jsonl"
BACKUP_ROOT = ROOT / "data/_backup"
REPORT_ROOT = ROOT / "data/exports/analysis"

BLOCK_RE = re.compile(r"^## (\S+) — \[ \] keep$", re.MULTILINE)
CURRENT_RE = re.compile(r"^- Nội dung: (.*)$", re.MULTILINE)
FIXED_RE = re.compile(r"Bản chuẩn: `(.*)`\s*$", re.MULTILINE)
DIGIT_RUN_RE = re.compile(r"\d+(?:\.\d+)?")


def parse_owner_sheet(path: Path) -> dict[str, tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    corrections: dict[str, tuple[str, str]] = {}
    blocks = list(BLOCK_RE.finditer(text))
    for index, match in enumerate(blocks):
        end = blocks[index + 1].start() if index + 1 < len(blocks) else len(text)
        segment = text[match.end():end]
        current = CURRENT_RE.search(segment)
        fixed = FIXED_RE.search(segment)
        assert current and fixed, f"{match.group(1)}: sheet block lacks Nội dung/Bản chuẩn"
        corrections[match.group(1)] = (current.group(1).strip(), fixed.group(1).strip())
    return corrections


def _write_atomic_json(path: Path, payload: dict[str, Any]) -> None:
    handle = tempfile.NamedTemporaryFile(
        mode="wb", delete=False, dir=str(path.parent), suffix=".tmp"
    )
    try:
        with handle:
            handle.write(json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8") + b"\n")
        shutil.copystat(path, handle.name)
        os.replace(handle.name, path)
    except Exception:
        Path(handle.name).unlink(missing_ok=True)
        raise


def _check(layer: str, node_id: str, current: str, corrections: dict[str, tuple[str, str]],
           changes: list[dict[str, Any]], violations: list[str]) -> str | None:
    fixed = corrections[node_id][1]
    if current == fixed:
        return None
    if unicodedata.normalize("NFC", fixed) != fixed:
        violations.append(f"{layer}/{node_id}: owner text is not NFC-normalized")
        return None
    changes.append({
        "layer": layer,
        "node_id": node_id,
        "old": current,
        "new": fixed,
        "digit_runs_before": DIGIT_RUN_RE.findall(current),
        "digit_runs_after": DIGIT_RUN_RE.findall(fixed),
    })
    return fixed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--dry-run", action="store_true", help="explicit dry-run (default)")
    mode_group.add_argument("--apply", action="store_true", help="write the patched files")
    parser.add_argument("--sheet", default=str(DEFAULT_SHEET))
    parser.add_argument("--runtime-dir", default=str(DEFAULT_RUNTIME))
    parser.add_argument("--experiment-dir", default=str(DEFAULT_EXPERIMENT))
    parser.add_argument("--clean-jsonl", default=str(DEFAULT_CLEAN))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    parser.add_argument("--backup-dir", default=str(BACKUP_ROOT / f"p12_round3_{stamp}"))
    parser.add_argument("--report", default=None, help="evidence file (JSON)")
    args = parser.parse_args()

    mode = "apply" if args.apply else "dry-run"
    report_path = Path(args.report) if args.report else REPORT_ROOT / f"p12_round3_residual.{mode}.json"
    corrections = parse_owner_sheet(Path(args.sheet))
    print(f"mode={mode} | owner corrections parsed: {len(corrections)}")

    changes: list[dict[str, Any]] = []
    violations: list[str] = []
    already_ok: list[str] = []
    writes: list[tuple[Path, Any, str]] = []  # (path, payload-or-lines, backup subpath)

    for layer, processed_dir in (("runtime", Path(args.runtime_dir)), ("experiment", Path(args.experiment_dir))):
        if not processed_dir.is_dir():
            violations.append(f"{layer}: processed dir missing: {processed_dir}")
            continue
        for path in sorted(processed_dir.glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            touched = False
            for node in payload.get("nodes") or []:
                node_id = str(node.get("id", ""))
                if node_id not in corrections:
                    continue
                current = node.get("content")
                if not isinstance(current, str):
                    violations.append(f"{layer}/{node_id}: content not a string")
                    continue
                sheet_current = corrections[node_id][0]
                if layer == "experiment" and current != sheet_current:
                    violations.append(f"{layer}/{node_id}: sheet Nội dung differs from experiment corpus")
                    continue
                fixed = _check(layer, node_id, current, corrections, changes, violations)
                if fixed is not None:
                    node["content"] = fixed
                    touched = True
                elif current == corrections[node_id][1]:
                    already_ok.append(f"{layer}/{node_id}")
            if touched:
                writes.append((path, payload, layer))

    clean_path = Path(args.clean_jsonl)
    if not clean_path.is_file():
        violations.append(f"clean corpus missing: {clean_path}")
    else:
        lines = clean_path.read_text(encoding="utf-8").splitlines()
        new_lines: list[str] = []
        clean_touched = False
        for line in lines:
            if not line.strip():
                new_lines.append(line)
                continue
            record = json.loads(line)
            node_id = str(record.get("id", ""))
            if node_id in corrections and isinstance(record.get("content"), str):
                current = record["content"]
                if current != corrections[node_id][0]:
                    violations.append(f"clean/{node_id}: sheet Nội dung differs from corpus_clean")
                fixed = _check("clean", node_id, current, corrections, changes, violations)
                if fixed is not None:
                    record["content"] = fixed
                    clean_touched = True
                elif current == corrections[node_id][1]:
                    already_ok.append(f"clean/{node_id}")
            new_lines.append(json.dumps(record, ensure_ascii=False))
        if clean_touched:
            writes.append((clean_path, "\n".join(new_lines) + "\n", "clean"))

    print(f"changes: {len(changes)} | already_ok: {len(already_ok)} | violations: {len(violations)}")
    for layer in ("runtime", "experiment", "clean"):
        layer_changes = [c for c in changes if c["layer"] == layer]
        print(f"  {layer}: {len(layer_changes)} node(s)")
    for violation in violations:
        print(f"  ! {violation}")

    backup_dir = Path(args.backup_dir)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "sheet": str(args.sheet),
        "backup_dir": str(backup_dir) if args.apply else None,
        "report_path": str(report_path),
        "approved_nodes": sorted(corrections),
        "totals": {"changes": len(changes), "already_ok": len(already_ok), "violations": len(violations)},
        "changes": changes,
        "violations": violations,
    }

    def emit_report() -> None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if violations:
        emit_report()
        print("NOT APPLIED: safety violations")
        print(f"report: {report_path}")
        return 1
    if not args.apply:
        emit_report()
        print("dry-run: nothing written")
        print(f"report: {report_path}")
        return 0

    backup_dir.mkdir(parents=True, exist_ok=True)
    for path, payload, sub in writes:
        dest = backup_dir / sub / path.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
    for path, payload, _sub in writes:
        if isinstance(payload, str):
            handle = tempfile.NamedTemporaryFile(
                mode="wb", delete=False, dir=str(path.parent), suffix=".tmp"
            )
            try:
                with handle:
                    handle.write(payload.encode("utf-8"))
                shutil.copystat(path, handle.name)
                os.replace(handle.name, path)
            except Exception:
                Path(handle.name).unlink(missing_ok=True)
                raise
        else:
            _write_atomic_json(path, payload)
    emit_report()
    print(f"APPLIED: {len(changes)} node edit(s) across {len(writes)} file(s) | backup: {backup_dir} | report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
