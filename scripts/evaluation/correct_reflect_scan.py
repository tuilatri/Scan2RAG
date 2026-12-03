"""Scan KNOWN_TRAPS.md for mechanical enforcement gaps.

This scan is read-only. It reports enforcement gaps; it does not edit docs.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRAPS_DOC = ROOT / "docs" / "ai-context" / "KNOWN_TRAPS.md"
LOCAL_EVAL_DIR = ROOT / "data" / "exports" / "evaluation_local"

ENFORCEMENT_PATTERNS = {
    "pytest": re.compile(r"\bpytest\b|\btest_[A-Za-z0-9_]+\.py\b|\btests?/", re.IGNORECASE),
    "ruff": re.compile(r"\bruff\b", re.IGNORECASE),
    "verify.mjs": re.compile(r"verify\.mjs|doc-truth", re.IGNORECASE),
    "script-gate": re.compile(r"scripts/[A-Za-z0-9_/.-]+\.py", re.IGNORECASE),
    "lint-rule": re.compile(r"\blint rule\b|\blint\b", re.IGNORECASE),
}


@dataclass(frozen=True)
class TrapScan:
    heading: str
    enforcements: list[str]
    gap: bool


def scan_traps(path: Path) -> list[TrapScan]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"^##\s+", text, flags=re.MULTILINE)[1:]
    scans: list[TrapScan] = []
    for block in blocks:
        lines = block.splitlines()
        heading = lines[0].strip().lstrip("#").strip()
        body = "\n".join(lines[1:])
        enforcements = [
            name
            for name, pattern in ENFORCEMENT_PATTERNS.items()
            if pattern.search(body)
        ]
        scans.append(TrapScan(heading=heading, enforcements=enforcements, gap=not bool(enforcements)))
    return scans


def write_evidence(scans: list[TrapScan]) -> Path | None:
    try:
        LOCAL_EVAL_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "traps_scanned": len(scans),
            "traps_with_gap": sum(1 for scan in scans if scan.gap),
            "traps": [
                {
                    "heading": scan.heading,
                    "enforcements": scan.enforcements,
                    "gap": scan.gap,
                }
                for scan in scans
            ],
        }
        path = LOCAL_EVAL_DIR / "correct_reflect_scan.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
    except OSError:
        return None


def main() -> int:
    if not TRAPS_DOC.exists():
        print(f"MISSING ARTIFACT: {TRAPS_DOC}")
        return 2

    scans = scan_traps(TRAPS_DOC)
    print(f"Scanned {len(scans)} KNOWN_TRAPS sections")
    for scan in scans:
        if scan.gap:
            print(f"[GAP] {scan.heading} :: no mechanical enforcement keyword detected")
        else:
            print(f"[ENFORCED] {scan.heading} :: {', '.join(scan.enforcements)}")

    evidence = write_evidence(scans)
    if evidence:
        print(f"Evidence: {evidence}")
    gap_count = sum(1 for scan in scans if scan.gap)
    if gap_count:
        print(f"WARNING: {gap_count} trap section(s) without detected enforcement keyword")
    print("PASS: correct/reflect scan completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())