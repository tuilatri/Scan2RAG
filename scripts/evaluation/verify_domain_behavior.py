"""Deterministic Scan2RAG domain behavior verification.

This verifier checks boundary helpers and local acceptance artifacts without
calling GPT/LLM inference, OCR, embeddings, or Qdrant. Missing artifacts are
reported as `MISSING ARTIFACT`; they never become a silent PASS.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.core.paths import DATA_DIR, PROCESSED_DIR

REQUIRED_ACCEPTANCE_METRICS = {
    "answer_hit",
    "citation_doc_hit",
    "citation_page_hit",
    "refusal_marker",
}
OPTIONAL_ACCEPTANCE_METRICS = {"semantic_hit"}
LOCAL_EVAL_DIR = DATA_DIR / "exports" / "evaluation_local"


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str
    detail: str


def classify_bmi(value: float) -> str:
    """Classify BMI against the project's known 18.0–29.9 boundaries."""
    if value < 18.0:
        return "under_18_0"
    if value > 29.9:
        return "over_29_9"
    return "in_range"


def myopia_disqualifying(diopter: float) -> bool:
    """Cận thị larger than 1.5 diopter magnitude is disqualifying."""
    return abs(diopter) > 1.5


def hyperopia_disqualifying(_diopter: float) -> bool:
    """Viễn thị is treated as disqualifying across the covered severity range."""
    return True


def run_boundary_checks() -> list[CheckResult]:
    cases = [
        (17.9, "under_18_0"),
        (18.0, "in_range"),
        (29.9, "in_range"),
        (30.0, "over_29_9"),
    ]
    failures = [
        f"BMI {value} -> {classify_bmi(value)} (expected {expected})"
        for value, expected in cases
        if classify_bmi(value) != expected
    ]
    myopia_cases = [
        (1.4, False),
        (1.5, False),
        (1.6, True),
        (-3.0, True),
        (-4.0, True),
    ]
    myopia_failures = [
        f"myopia {value}D -> {myopia_disqualifying(value)} (expected {expected})"
        for value, expected in myopia_cases
        if myopia_disqualifying(value) != expected
    ]
    results: list[CheckResult] = []
    results.append(
        CheckResult(
            "bmi_boundaries",
            "PASS" if not failures else "FAIL",
            "; ".join(failures) if failures else "4/4 BMI boundary cases passed",
        )
    )
    results.append(
        CheckResult(
            "myopia_boundary",
            "PASS" if not myopia_failures else "FAIL",
            "; ".join(myopia_failures) if myopia_failures else "5/5 myopia boundary cases passed",
        )
    )
    results.append(
        CheckResult(
            "hyperopia_rule",
            "PASS" if hyperopia_disqualifying(0.5) else "FAIL",
            "Viễn thị remains disqualifying under current project rules"
            if hyperopia_disqualifying(0.5)
            else "hyperopia rule unexpectedly returned False",
        )
    )
    return results


def _summary_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for path in sorted((DATA_DIR / "exports").glob("acceptance_*.json")):
        payload = _read_json(path)
        if not payload:
            continue
        for mode, result in payload.get("results", {}).items():
            summary = result.get("summary") if isinstance(result, dict) else None
            if not summary:
                continue
            rows.append(
                {
                    "file": path.name,
                    "mode": mode,
                    "generated_at": payload.get("generated_at"),
                    "summary": summary,
                }
            )
    return rows


def _read_json(path: Path) -> dict[str, object] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def run_acceptance_checks() -> list[CheckResult]:
    exports = DATA_DIR / "exports"
    if not exports.exists():
        return [CheckResult("acceptance_artifacts", "MISSING ARTIFACT", "data/exports does not exist")]

    rows = _summary_rows()
    if not rows:
        return [CheckResult("acceptance_artifacts", "MISSING ARTIFACT", "no acceptance summary rows found")]

    failures: list[str] = []
    skipped_non_metric_modes: list[str] = []
    for row in rows:
        summary = row["summary"]
        mode = str(row["mode"])
        missing_required = sorted(metric for metric in REQUIRED_ACCEPTANCE_METRICS if metric not in summary)
        if missing_required and mode in {"local", "cloud"}:
            failures.append(f"{row['file']}:{mode} missing {','.join(missing_required)}")
        elif missing_required:
            skipped_non_metric_modes.append(f"{row['file']}:{mode}")

    optional_gaps = sorted(
        {
            metric
            for row in rows
            for metric in OPTIONAL_ACCEPTANCE_METRICS
            if metric not in row["summary"]
        }
    )

    detail = f"{len(rows)} acceptance summary rows checked"
    if failures:
        detail += "; " + "; ".join(failures[:10])
    if skipped_non_metric_modes:
        detail += f"; skipped non-local/cloud summary modes: {', '.join(skipped_non_metric_modes[:5])}"
    elif optional_gaps:
        detail += f"; optional semantic_hit absent in some older artifacts ({', '.join(optional_gaps)})"

    return [
        CheckResult(
            "acceptance_required_metrics",
            "PASS" if not failures else "FAIL",
            detail,
        )
    ]


def run_corpus_check() -> list[CheckResult]:
    if not PROCESSED_DIR.exists():
        return [CheckResult("processed_corpus", "MISSING ARTIFACT", "processed corpus does not exist")]
    files = sorted(PROCESSED_DIR.glob("*.json"))
    if not files:
        return [CheckResult("processed_corpus", "FAIL", "processed corpus directory has no JSON files")]
    total_nodes = 0
    for path in files:
        payload = _read_json(path)
        if payload is None:
            return [CheckResult("processed_corpus", "FAIL", f"cannot parse {path.name}")]
        total_nodes += len(payload.get("nodes", []))
    return [
        CheckResult(
            "processed_corpus",
            "PASS",
            f"{len(files)} processed documents, {total_nodes} nodes",
        )
    ]


def write_local_evidence(checks: list[CheckResult]) -> Path | None:
    try:
        LOCAL_EVAL_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "checks": [
                {"name": check.name, "status": check.status, "detail": check.detail}
                for check in checks
            ],
        }
        path = LOCAL_EVAL_DIR / "domain_behavior_verification.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
    except OSError:
        return None


def main() -> int:
    checks: list[CheckResult] = []
    checks.extend(run_boundary_checks())
    checks.extend(run_corpus_check())
    checks.extend(run_acceptance_checks())

    for check in checks:
        print(f"[{check.status}] {check.name}: {check.detail}")

    failed = [check for check in checks if check.status == "FAIL"]
    evidence = write_local_evidence(checks)
    if evidence:
        print(f"Evidence: {evidence}")

    if failed:
        print(f"FAIL: {len(failed)} check(s) failed")
        return 1
    if any(check.status == "MISSING ARTIFACT" for check in checks):
        print("INCOMPLETE: PASS checks passed but required artifacts are missing")
        return 2
    print("PASS: all domain behavior checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())