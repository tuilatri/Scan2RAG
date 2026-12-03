"""Check selected Scan2RAG report docs for metric-evidence markers.

This checker intentionally emits WARNINGs instead of silently skipping metrics.
It does not edit docs.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL_EVAL_DIR = ROOT / "data" / "exports" / "evaluation_local"

CONTROLLED_DOCS = (
    ROOT / "docs" / "reports" / "EXPERIMENT_QWEN35_2B_INTERIM.md",
    ROOT / "docs" / "reports" / "METRICS_APPENDIX.md",
    ROOT / "docs" / "reports" / "TECHNICAL_ACADEMIC_REPORT.md",
    ROOT / "docs" / "ai-context" / "ACCEPTANCE_TIMELINE.md",
)

METRIC_LINE_RE = re.compile(r"\b\d{1,3}(?:[.,]\d{3})?\s*/\s*\d{1,3}\b")
EVIDENCE_RE = re.compile(
    r"artifact|json|generated_at|source|data/exports|docs/reports|acceptance|benchmark|eval_run|evidence",
    re.IGNORECASE,
)


def check_doc(path: Path) -> dict[str, object]:
    if not path.exists():
        return {"doc": str(path), "status": "MISSING ARTIFACT", "warnings": []}
    warnings: list[str] = []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for line_no, line in enumerate(lines, start=1):
        if METRIC_LINE_RE.search(line) and not EVIDENCE_RE.search(line):
            warnings.append(f"{line_no}: {line.strip()}")
    return {
        "doc": str(path),
        "status": "PASS" if not warnings else "WARNING",
        "warnings": warnings,
    }


def write_evidence(results: list[dict[str, object]]) -> Path | None:
    try:
        LOCAL_EVAL_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "docs": results,
        }
        path = LOCAL_EVAL_DIR / "metric_evidence_check.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
    except OSError:
        return None


def main() -> int:
    results = [check_doc(path) for path in CONTROLLED_DOCS]
    total_warnings = 0
    missing = 0

    for result in results:
        warnings = result["warnings"]
        assert isinstance(warnings, list)
        total_warnings += len(warnings)
        print(f"[{result['status']}] {Path(str(result['doc'])).name} :: {len(warnings)} metric line(s) without evidence marker")

    for result in results:
        if result["status"] == "MISSING ARTIFACT":
            missing += 1
            print(f"MISSING ARTIFACT: {result['doc']}")

    evidence = write_evidence(results)
    if evidence:
        print(f"Evidence: {evidence}")

    if missing:
        print("INCOMPLETE: controlled docs are missing")
        return 2
    if total_warnings:
        print(f"WARNING: {total_warnings} metric line(s) need explicit evidence")
    else:
        print("PASS: controlled metric lines have evidence markers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())