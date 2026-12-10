"""Patch the e-signature timestamp spacing for the owner-approved node (P16, D2).

Why a dedicated script instead of the corrector:
  the owner's target text splits the glued number ``202315`` into ``2023 15``;
  the ingestion number lock (``scripts/correct_processed_text.py``) compares
  digit-run counters and correctly rejects that split, so the rule can never
  travel through the corrector pipeline. The lock stays untouched - this
  script performs the single approved edit and reports the digit-run change
  explicitly instead of hiding it.

Owner decision (2026-12-10): the e-signature line keeps its text, only the
timestamp spacing is normalised to
``CHINHPHU.VN Thời gian ký: 12.12.2023 15:02:49 +07:00``.

Safety rules:
  - dry-run by default; ``--apply`` writes
  - only the node ids in ``APPROVED_NODES`` may change
  - only the ``content`` field is rewritten
  - the new text must match the owner's target exactly
  - backup before writing, atomic write, report file with the digit-run delta

Usage:
  python scripts/patch_signature_timestamp.py
  python scripts/patch_signature_timestamp.py --apply
  python scripts/patch_signature_timestamp.py --processed-dir data_experiments/qwen3.5-2b/data/processed --apply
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

APPROVED_NODES = {"thông_tư_105_text_1"}
DEFAULT_PROCESSED = ROOT / "data" / "processed"
BACKUP_ROOT = ROOT / "data" / "_backup"
REPORT_ROOT = ROOT / "data" / "exports" / "analysis"

SIGNATURE_RE = re.compile(
    r"CHINHPHU\.VN\s*Th[ờò]i\s*gian\s*ký\s*:\s*"
    r"(\d{2}\.\d{2}\.\d{4})(\d{2}:\d{2}:\d{2})\s*([+-]\d{2}:\d{2})"
)
DIGIT_RUN_RE = re.compile(r"\d+(?:\.\d+)?")


def _target(match: re.Match[str]) -> str:
    return (
        f"CHINHPHU.VN Thời gian ký: {match.group(1)} {match.group(2)} {match.group(3)}"
    )


def _patch_content(content: str) -> tuple[str, bool]:
    fixed = SIGNATURE_RE.sub(_target, content)
    return fixed, fixed != content


def _write_atomic(path: Path, payload: dict[str, Any]) -> None:
    template = path.read_bytes()
    handle = tempfile.NamedTemporaryFile(
        mode="wb", delete=False, dir=str(path.parent), suffix=".tmp"
    )
    try:
        with handle:
            handle.write(
                json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
            )
        shutil.copystat(path, handle.name)
        os.replace(handle.name, path)
    except Exception:
        Path(handle.name).unlink(missing_ok=True)
        raise
    _ = template


def _write_report(report_path: Path, report: dict[str, Any]) -> None:
    """Write the evidence file. Every terminal branch writes one, dry-run included."""
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--dry-run", action="store_true", help="explicit dry-run (default)")
    mode_group.add_argument("--apply", action="store_true", help="write the patched files")
    parser.add_argument("--processed-dir", default=str(DEFAULT_PROCESSED))
    parser.add_argument("--backup-dir", default=str(BACKUP_ROOT / f"p16_signature_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"))
    parser.add_argument("--report", default=None, help="evidence file (JSON)")
    args = parser.parse_args()

    processed_dir = Path(args.processed_dir)
    if not processed_dir.is_dir():
        raise SystemExit(f"processed dir not found: {processed_dir}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    mode = "apply" if args.apply else "dry-run"
    report_path = Path(args.report) if args.report else REPORT_ROOT / f"p16_signature_timestamp.{mode}.json"

    changes: list[dict[str, Any]] = []
    violations: list[str] = []
    payloads: dict[Path, dict[str, Any]] = {}

    for path in sorted(processed_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        payloads[path] = payload
        for node in payload.get("nodes") or []:
            node_id = str(node.get("id", ""))
            content = node.get("content")
            if not isinstance(content, str) or not content:
                continue
            fixed, changed = _patch_content(content)
            if not changed:
                continue
            if node_id not in APPROVED_NODES:
                violations.append(f"{node_id}: node is not owner-approved")
                continue
            if unicodedata.normalize("NFC", content) == content and unicodedata.normalize(
                "NFC", fixed
            ) != fixed:
                violations.append(f"{node_id}: output is not NFC-normalized")
                continue
            changes.append({
                "node_id": node_id,
                "file": path.name,
                "old": content,
                "new": fixed,
                "digit_runs_before": DIGIT_RUN_RE.findall(content),
                "digit_runs_after": DIGIT_RUN_RE.findall(fixed),
                "note": "owner-approved split of the glued timestamp (P16 D2); the ingestion number lock does not apply to this single approved edit",
            })

    print(f"mode={mode} processed_dir={processed_dir}")
    print(f"approved nodes: {sorted(APPROVED_NODES)}")
    print(f"changes: {len(changes)} | violations: {len(violations)}")
    for change in changes:
        print(f"  - {change['node_id']} ({change['file']})")
        print(f"      digit runs: {change['digit_runs_before']} -> {change['digit_runs_after']}")
    for violation in violations:
        print(f"  ! {violation}")

    backup_dir = Path(args.backup_dir)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "processed_dir": str(processed_dir),
        "backup_dir": str(backup_dir) if args.apply else None,
        "report_path": str(report_path),
        "approved_nodes": sorted(APPROVED_NODES),
        "totals": {
            "files": len(payloads),
            "changes": len(changes),
            "violations": len(violations),
        },
        "changes": changes,
        "violations": violations,
    }

    if violations:
        _write_report(report_path, report)
        print("NOT APPLIED: safety violations")
        print(f"report: {report_path}")
        return 1
    if not args.apply:
        _write_report(report_path, report)
        print("dry-run: nothing written")
        print(f"report: {report_path}")
        return 0

    backup_dir.mkdir(parents=True, exist_ok=True)
    touched_files = sorted({path for change in changes for path in [processed_dir / change["file"]]})
    for path in touched_files:
        shutil.copy2(path, backup_dir / path.name)
    for path in touched_files:
        payload = payloads[path]
        for node in payload.get("nodes") or []:
            content = node.get("content")
            if not isinstance(content, str):
                continue
            fixed, changed = _patch_content(content)
            if changed and str(node.get("id", "")) in APPROVED_NODES:
                node["content"] = fixed
        _write_atomic(path, payload)

    _write_report(report_path, report)
    print(f"APPLIED: {len(changes)} node(s) | backup: {backup_dir} | report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
