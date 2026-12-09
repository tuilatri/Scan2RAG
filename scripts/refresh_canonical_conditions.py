"""Refresh canonical `condition` text with the same corrector the corpus uses.

The runtime corpus is corrected with `vietnamese_corrector.correct`; canonical
facts extracted before that correction still carry the raw OCR phrasing. This
script re-derives **only** the `condition` field from the corrector output.

Safety rails (P13):
  - dry-run by default; ``--apply`` is required to write
  - facts the owner approved (``authoritative`` or a ``reviewer``) are never
    touched — owner text always wins
  - numeric literals must survive unchanged (digit runs are compared)
  - every other field, the fact count and the ``rules`` block stay identical
  - a backup copy is written before the store is modified
  - idempotent: a second run reports 0 changes
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import sys
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8")

from app.ingestion.vietnamese_corrector import correct  # noqa: E402

DEFAULT_STORE = ROOT / "data" / "canonical" / "medical_scores.json"
BACKUP_DIR = ROOT / "data" / "canonical" / "_backup"
DEFAULT_REPORT = ROOT / "data" / "exports" / "analysis" / "p13_canonical_conditions.json"
DIGIT_RUN_PATTERN = re.compile(r"\d+(?:\.\d+)?")

FROZEN_FIELDS = (
    "id",
    "document_id",
    "page",
    "value",
    "value_type",
    "source_kind",
    "evidence_image",
    "raw_row",
    "reviewer",
    "needs_human",
    "authoritative",
    "authoritative_source",
    "review_needed",
    "valid_from",
    "superseded_by",
    "metadata",
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _digit_runs(text: str) -> list[str]:
    return DIGIT_RUN_PATTERN.findall(text)


def _is_owner_approved(fact: dict[str, Any]) -> bool:
    """True when a human approved the fact (`reviewer` is `agent` for machine drafts)."""
    if fact.get("authoritative"):
        return True
    reviewer = fact.get("reviewer")
    if not reviewer:
        return False
    return str(reviewer).strip().lower() != "agent"


def _plan(payload: dict[str, Any]) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    for fact in payload.get("facts", []):
        if not isinstance(fact, dict):
            continue
        condition = fact.get("condition")
        if not isinstance(condition, str) or not condition:
            continue
        if _is_owner_approved(fact):
            continue
        fixed = correct(condition)
        if fixed == condition:
            continue
        if Counter(_digit_runs(condition)) != Counter(_digit_runs(fixed)):
            raise SystemExit(
                f"{fact.get('id')}: number lock broken "
                f"({_digit_runs(condition)} -> {_digit_runs(fixed)})"
            )
        if correct(fixed) != fixed:
            raise SystemExit(f"{fact.get('id')}: corrector output is not idempotent")
        if unicodedata.normalize("NFC", condition) == condition and unicodedata.normalize(
            "NFC", fixed
        ) != fixed:
            raise SystemExit(f"{fact.get('id')}: output is not NFC-normalized")
        changes.append({"id": str(fact.get("id")), "old": condition, "new": fixed})
    return changes


def _diff_facts(before: dict[str, Any], after: dict[str, Any]) -> list[tuple[str, str]]:
    old_facts = {str(item.get("id")): item for item in before.get("facts", [])}
    new_facts = {str(item.get("id")): item for item in after.get("facts", [])}
    differences: list[tuple[str, str]] = []
    for fact_id, old_fact in old_facts.items():
        new_fact = new_facts.get(fact_id)
        if new_fact is None:
            differences.append((fact_id, "<removed>"))
            continue
        for key in sorted(set(old_fact) | set(new_fact)):
            if old_fact.get(key) != new_fact.get(key):
                differences.append((fact_id, key))
    for fact_id in new_facts:
        if fact_id not in old_facts:
            differences.append((fact_id, "<added>"))
    return differences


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
        help="write the refreshed conditions (default: dry-run only)",
    )
    parser.add_argument("--store", default=str(DEFAULT_STORE))
    parser.add_argument("--backup-dir", default=str(BACKUP_DIR))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    args = parser.parse_args()

    store = Path(args.store)
    if not store.exists():
        raise SystemExit(f"store not found: {store}")

    raw = store.read_bytes()
    payload = json.loads(raw.decode("utf-8"))
    changes = _plan(payload)

    owner_skipped = sum(
        1
        for fact in payload.get("facts", [])
        if isinstance(fact, dict)
        and _is_owner_approved(fact)
        and isinstance(fact.get("condition"), str)
    )

    print(f"store: {store}")
    print(f"facts: {len(payload.get('facts', []))}")
    print(f"owner-approved facts skipped: {owner_skipped}")
    print(f"conditions that would change: {len(changes)}")
    for change in changes[:20]:
        print(f"  [{change['id']}]")
        print(f"      old: {change['old']!r}")
        print(f"      new: {change['new']!r}")
    if len(changes) > 20:
        print(f"  ... {len(changes) - 20} more (see report)")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "apply" if args.apply else "dry-run",
        "store": str(store),
        "facts": len(payload.get("facts", [])),
        "owner_approved_skipped": owner_skipped,
        "changes": changes,
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    if not args.apply:
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"\ndry-run: nothing written — report: {report_path}")
        return 0

    if not changes:
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print("\napply: 0 change(s) — store already up to date")
        return 0

    facts = {str(item.get("id")): item for item in payload.get("facts", [])}
    before = copy.deepcopy(payload)
    for change in changes:
        facts[change["id"]]["condition"] = change["new"]

    backup_dir = Path(args.backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"{store.name}.{_now()}.bak"
    shutil.copy2(store, backup)

    newline = "\r\n" if b"\r\n" in raw else "\n"
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if newline == "\r\n":
        text = text.replace("\n", "\r\n")
    if raw.endswith(b"\n"):
        text += newline
    store.write_bytes(text.encode("utf-8"))

    after = json.loads(store.read_bytes().decode("utf-8"))
    differences = _diff_facts(before, after)
    unexpected = [
        item for item in differences if not (item[1] == "condition" and item[0] in {c["id"] for c in changes})
    ]
    for fact_id in {c["id"] for c in changes}:
        old_fact = next(f for f in before["facts"] if str(f.get("id")) == fact_id)
        new_fact = next(f for f in after["facts"] if str(f.get("id")) == fact_id)
        frozen_before = {key: old_fact.get(key) for key in FROZEN_FIELDS}
        frozen_after = {key: new_fact.get(key) for key in FROZEN_FIELDS}
        if frozen_before != frozen_after:
            raise SystemExit(f"{fact_id}: frozen field changed {frozen_before} -> {frozen_after}")
    if before.get("rules") != after.get("rules"):
        raise SystemExit("rules block changed")
    if len(before.get("facts", [])) != len(after.get("facts", [])):
        raise SystemExit("fact count changed")

    report["backup"] = str(backup)
    report["applied"] = len(changes)
    report["changed_fields"] = [list(item) for item in differences]
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"\nbackup: {backup}")
    print(f"applied: {len(changes)} condition(s)")
    if unexpected:
        raise SystemExit(f"unexpected differences: {unexpected}")
    print("verify: only `condition` changed on non-approved facts; rules and count intact")
    print(f"report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
