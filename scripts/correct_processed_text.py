"""Apply curated OCR corrections to processed JSON before VLM/audio review.

Safety rails (P13):
  - dry-run by default; ``--apply`` is required to write
  - a backup copy is written before any file is modified
  - number lock: every numeric literal must survive unchanged (digit runs are
    compared, so a glued number may be separated but never rewritten) and a
    second lock keeps the signed values in order (a sign flip or a reordering
    is rejected even when the digits are identical)
  - NFC: a field that was NFC-normalized must stay NFC-normalized
  - only node-level text fields are touched: ``content``, ``title``, ``breadcrumb``
    (``metadata`` — including ``raw_content_backup`` — is never rewritten)
  - the ``title`` of a machine rule anchor (``metadata.rule_anchor``) is an
    identifier and stays byte-identical
  - atomic write (temp file in the same directory + ``os.replace``)
  - idempotent: a second run reports 0 changes
  - the dry-run evidence file and the apply evidence file are separate, so a
    later dry run never overwrites the record of what was applied

Run after `ingest_documents.py --all` and before `fix_medical_table_columns.py`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app.ingestion.vietnamese_corrector import correct  # noqa: E402
from audit_processed_data import extract_numbers  # noqa: E402

DEFAULT_PROCESSED = ROOT / "data" / "processed"
BACKUP_ROOT = ROOT / "data" / "_backup"
REPORT_ROOT = ROOT / "data" / "exports" / "analysis"
DEFAULT_REPORT = REPORT_ROOT / "p13_runtime_corrections.json"
DRY_RUN_REPORT = REPORT_ROOT / "p13_runtime_corrections.dryrun.json"
TEXT_FIELDS = ("content", "title", "breadcrumb")
SNIPPET_WIDTH = 45
DIGIT_RUN_PATTERN = re.compile(r"\d+(?:\.\d+)?")
SIGNED_VALUE_PATTERN = re.compile(r"[+-]?\d+(?:[.,]\d+)?")


def _digit_runs(text: str) -> list[str]:
    """Every numeric literal, regardless of word boundaries.

    `extract_numbers` only sees standalone tokens, so a rule that separates a
    glued number (`tháng11` -> `tháng 11`) looks like a new number. The digit
    runs are the stable invariant: the value may not change, the tokenisation
    may.
    """
    return DIGIT_RUN_PATTERN.findall(text)


def _signed_values(text: str) -> list[str]:
    """Every numeric literal with its sign, in order of appearance.

    The digit-run multiset alone cannot see a sign flip (`-3D` -> `3D`) or a
    reordering (`1 2` -> `2 1`): both keep the same digits. In the medical
    corpus a sign is the difference between cận thị and viễn thị, so the
    ordered signed values are a second, independent lock.
    """
    values: list[str] = []
    for token in SIGNED_VALUE_PATTERN.findall(text):
        sign = "-" if token.startswith("-") else ("+" if token.startswith("+") else "")
        body = token.lstrip("+-").replace(",", ".")
        values.append(sign + body)
    return values


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iter_nodes(payload: dict[str, Any]) -> Iterator[dict[str, Any]]:
    nodes = payload.get("nodes")
    if not isinstance(nodes, list):
        return
    for node in nodes:
        if isinstance(node, dict):
            yield node


def _diff_snippet(old: str, new: str, width: int = SNIPPET_WIDTH) -> tuple[str, str]:
    """Return a compact window around the first/last difference."""
    limit = min(len(old), len(new))
    prefix = 0
    while prefix < limit and old[prefix] == new[prefix]:
        prefix += 1
    suffix = 0
    while suffix < limit - prefix and old[len(old) - 1 - suffix] == new[len(new) - 1 - suffix]:
        suffix += 1
    start = max(0, prefix - width)
    end_old = min(len(old), len(old) - suffix + width)
    end_new = min(len(new), len(new) - suffix + width)
    old_part = old[start:end_old]
    new_part = new[start:end_new]
    if start > 0:
        old_part = "..." + old_part
        new_part = "..." + new_part
    if end_old < len(old):
        old_part += "..."
        new_part += "..."
    return old_part, new_part


def _is_anchor_node(node: dict[str, Any]) -> bool:
    """True for the 3 machine rule anchors written by `rebuild_critical_rules.py`.

    Their `title` is the anchor key itself (`ELIGIBILITY_LOAI_1_2_3`,
    `KHONG_GOI_NHAP_NGU_VIEN_THI`) and must stay byte-identical to
    `metadata.rule_anchor`; a phrase rule would otherwise mangle the key
    (`LOAI` -> `loại`) and break the anchor lookup.
    """
    metadata = node.get("metadata")
    return isinstance(metadata, dict) and bool(metadata.get("rule_anchor"))


def _plan_file(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """Return (payload, planned changes, safety violations) for one processed file."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    changes: list[dict[str, Any]] = []
    violations: list[str] = []

    for node in _iter_nodes(payload):
        node_id = str(node.get("id", "<no-id>"))
        anchor_node = _is_anchor_node(node)
        for field in TEXT_FIELDS:
            if anchor_node and field == "title":
                continue
            value = node.get(field)
            if not isinstance(value, str) or not value:
                continue
            fixed = correct(value)
            if fixed == value:
                continue

            if Counter(_digit_runs(value)) != Counter(_digit_runs(fixed)):
                violations.append(
                    f"{node_id}.{field}: number lock broken "
                    f"({_digit_runs(value)} -> {_digit_runs(fixed)})"
                )
                continue
            if _signed_values(value) != _signed_values(fixed):
                violations.append(
                    f"{node_id}.{field}: number sign/order lock broken "
                    f"({_signed_values(value)} -> {_signed_values(fixed)})"
                )
                continue
            retokenized = Counter(extract_numbers(value)) != Counter(extract_numbers(fixed))
            if unicodedata.normalize("NFC", value) == value and unicodedata.normalize(
                "NFC", fixed
            ) != fixed:
                violations.append(f"{node_id}.{field}: output is not NFC-normalized")
                continue

            old_snippet, new_snippet = _diff_snippet(value, fixed)
            changes.append(
                {
                    "node_id": node_id,
                    "field": field,
                    "old_snippet": old_snippet,
                    "new_snippet": new_snippet,
                    "retokenized_numbers": retokenized,
                    "old": value,
                    "new": fixed,
                }
            )
    return payload, changes, violations


def _apply_changes(payload: dict[str, Any], changes: list[dict[str, Any]]) -> None:
    index = {str(node.get("id", "<no-id>")): node for node in _iter_nodes(payload)}
    for change in changes:
        node = index[change["node_id"]]
        node[change["field"]] = change["new"]


def _write_atomic(path: Path, payload: dict[str, Any], template: bytes) -> None:
    newline = "\r\n" if b"\r\n" in template else "\n"
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if newline == "\r\n":
        text = text.replace("\n", "\r\n")
    if template.endswith(b"\n"):
        text += newline
    data = text.encode("utf-8")

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.stem}_",
            suffix=".tmp",
            delete=False,
        ) as tmp_f:
            tmp_path = Path(tmp_f.name)
            tmp_f.write(data)
            tmp_f.flush()
            os.fsync(tmp_f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink()
        raise


def _signature(changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group changes by (old_snippet, new_snippet) for quick owner review."""
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for change in changes:
        key = (change["old_snippet"], change["new_snippet"])
        bucket = grouped.setdefault(
            key,
            {
                "old_snippet": change["old_snippet"],
                "new_snippet": change["new_snippet"],
                "count": 0,
                "node_ids": [],
            },
        )
        bucket["count"] += 1
        bucket["node_ids"].append(change["node_id"])
    return sorted(grouped.values(), key=lambda item: -item["count"])


def main() -> int:
    parser = argparse.ArgumentParser()
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="explicitly request the default dry-run mode (nothing is written)",
    )
    mode_group.add_argument(
        "--apply",
        action="store_true",
        help="write the corrected files (default: dry-run only)",
    )
    parser.add_argument("--processed-dir", default=str(DEFAULT_PROCESSED))
    parser.add_argument("--backup-dir", default=str(BACKUP_ROOT / f"p13_{_stamp()}"))
    parser.add_argument(
        "--report",
        default=None,
        help=(
            "evidence file (default: p13_runtime_corrections.json for --apply, "
            "p13_runtime_corrections.dryrun.json for a dry run — a dry run never "
            "overwrites the apply evidence)"
        ),
    )
    args = parser.parse_args()

    processed_dir = Path(args.processed_dir)
    if not processed_dir.is_dir():
        raise SystemExit(f"processed dir not found: {processed_dir}")

    backup_dir = Path(args.backup_dir)
    mode = "apply" if args.apply else "dry-run"
    report_path = (
        Path(args.report)
        if args.report
        else (DEFAULT_REPORT if mode == "apply" else DRY_RUN_REPORT)
    )

    files_report: list[dict[str, Any]] = []
    all_changes: list[dict[str, Any]] = []
    all_violations: list[str] = []

    for path in sorted(processed_dir.glob("*.json")):
        payload, changes, violations = _plan_file(path)
        all_changes.extend(changes)
        all_violations.extend(f"{path.name}: {item}" for item in violations)
        files_report.append(
            {
                "file": path.name,
                "sha256_before": _sha256(path),
                "changed_fields": len(changes),
                "violations": violations,
                "changes": changes,
            }
        )
        status = "VIOLATION" if violations else ("CHANGED" if changes else "clean")
        print(f"{path.name}: {len(changes)} field(s) would change [{status}]")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "processed_dir": str(processed_dir),
        "backup_dir": str(backup_dir) if args.apply else None,
        "report_path": str(report_path),
        "totals": {
            "files": len(files_report),
            "changed_fields": len(all_changes),
            "violations": len(all_violations),
            "retokenized_numbers": sum(
                1 for change in all_changes if change.get("retokenized_numbers")
            ),
        },
        "signatures": _signature(all_changes),
        "violations": all_violations,
        "files": files_report,
    }

    if all_violations:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print("\nviolations (nothing written):")
        for violation in all_violations[:20]:
            print(f"  ! {violation}")
        raise SystemExit(f"{len(all_violations)} safety violation(s) — nothing written")

    print("\nchange signatures (old -> new):")
    for item in report["signatures"][:30]:
        print(f"  [{item['count']:>4}] {item['old_snippet']!r} -> {item['new_snippet']!r}")
    if len(report["signatures"]) > 30:
        print(f"  ... {len(report['signatures']) - 30} more signature(s) in the report")

    if not args.apply:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"\ndry-run: {len(all_changes)} field(s) would change — nothing written")
        print(f"report: {report_path}")
        return 0

    if not all_changes:
        print("\napply: 0 change(s) — corpus already up to date")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return 0

    backup_dir.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, Any]] = []
    for entry in files_report:
        if not entry["changed_fields"]:
            continue
        path = processed_dir / entry["file"]
        template = path.read_bytes()
        backup = backup_dir / "processed" / entry["file"]
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, backup)
        manifest.append(
            {
                "file": entry["file"],
                "backup": str(backup),
                "sha256_before": entry["sha256_before"],
            }
        )

        payload = json.loads(template.decode("utf-8"))
        changes = [change for change in entry["changes"]]
        _apply_changes(payload, changes)
        _write_atomic(path, payload, template)
        entry["sha256_after"] = _sha256(path)
        print(f"applied: {entry['file']} ({entry['changed_fields']} field(s))")

    (backup_dir / "BACKUP_MANIFEST.json").write_text(
        json.dumps(
            {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "processed_dir": str(processed_dir),
                "files": manifest,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\nbackup: {backup_dir}")
    print(f"applied: {len(all_changes)} field(s) across {len(manifest)} file(s)")
    print(f"report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
