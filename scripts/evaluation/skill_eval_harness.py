"""Compare two Scan2RAG acceptance artifacts: baseline vs treatment.

This is an artifact comparison harness. It does not run OCR, retrieval, or LLM.
It aggregates acceptance summaries and reports deltas.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL_EVAL_DIR = ROOT / "data" / "exports" / "evaluation_local"

METRICS = (
    "answer_hit",
    "semantic_hit",
    "citation_doc_hit",
    "citation_page_hit",
    "refusal_marker",
    "secondary_cloud_count",
    "local_fallback_count",
)


@dataclass(frozen=True)
class RunSummary:
    source: str
    mode: str
    generated_at: str | None
    metrics: dict[str, str]


def _read_json(path: Path) -> dict[str, object] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def extract_runs(path: Path) -> list[RunSummary]:
    payload = _read_json(path)
    if not payload:
        return []
    generated_at = payload.get("generated_at")
    runs: list[RunSummary] = []
    for mode, result in payload.get("results", {}).items():
        summary = result.get("summary") if isinstance(result, dict) else None
        if not summary:
            continue
        metrics = {metric: str(summary.get(metric)) for metric in METRICS if metric in summary}
        runs.append(
            RunSummary(
                source=str(path),
                mode=mode,
                generated_at=generated_at if isinstance(generated_at, str) else None,
                metrics=metrics,
            )
        )
    return runs


def _match_run(runs: list[RunSummary], mode: str | None) -> RunSummary | None:
    if mode:
        for run in runs:
            if run.mode == mode:
                return run
        return None
    for preferred in ("local", "cloud", "langgraph"):
        for run in runs:
            if run.mode == preferred:
                return run
    return runs[0] if runs else None


def _metric_number(raw: str) -> tuple[int, int] | None:
    if "/" not in raw:
        return None
    left, right = raw.split("/", 1)
    try:
        return int(left), int(right)
    except ValueError:
        return None


def build_report(args: argparse.Namespace) -> dict[str, object]:
    baseline_path = Path(args.baseline).resolve()
    treatment_path = Path(args.treatment).resolve()
    baseline_runs = extract_runs(baseline_path)
    treatment_runs = extract_runs(treatment_path)

    if not baseline_runs or not treatment_runs:
        return {
            "name": args.name,
            "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "status": "INCOMPLETE",
            "reason": "baseline or treatment artifact has no acceptance summary rows",
            "baseline_path": str(baseline_path),
            "treatment_path": str(treatment_path),
        }

    baseline = _match_run(baseline_runs, args.mode)
    treatment = _match_run(treatment_runs, args.mode)

    if baseline is None or treatment is None:
        return {
            "name": args.name,
            "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "status": "INCOMPLETE",
            "reason": f"requested mode {args.mode!r} missing in one artifact",
            "baseline_path": str(baseline_path),
            "treatment_path": str(treatment_path),
        }

    metric_rows: list[dict[str, object]] = []
    for metric in METRICS:
        baseline_raw = baseline.metrics.get(metric)
        treatment_raw = treatment.metrics.get(metric)
        if baseline_raw is None or treatment_raw is None:
            continue
        baseline_num = _metric_number(baseline_raw)
        treatment_num = _metric_number(treatment_raw)
        metric_rows.append(
            {
                "metric": metric,
                "baseline": baseline_raw,
                "treatment": treatment_raw,
                "baseline_num": baseline_num,
                "treatment_num": treatment_num,
            }
        )

    return {
        "name": args.name,
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "PASS",
        "mode": baseline.mode,
        "baseline_path": str(baseline_path),
        "treatment_path": str(treatment_path),
        "baseline_generated_at": baseline.generated_at,
        "treatment_generated_at": treatment.generated_at,
        "skill": args.skill,
        "branch": args.branch,
        "commit": args.commit,
        "model": args.model,
        "corpus_root": args.corpus_root,
        "metrics": metric_rows,
    }


def print_report(report: dict[str, object]) -> None:
    print(f"Skill eval: {report['name']}")
    print(f"Status: {report['status']}")
    print(f"Baseline: {report['baseline_path']}")
    print(f"Treatment: {report['treatment_path']}")
    rows = report.get("metrics")
    if isinstance(rows, list):
        for row in rows:
            print(
                f"- {row['metric']}: baseline={row['baseline']} "
                f"treatment={row['treatment']}"
            )
    if isinstance(report.get("reason"), str):
        print(f"Reason: {report['reason']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare Scan2RAG acceptance baseline vs treatment artifacts.")
    parser.add_argument("--baseline", required=True, help="Path to baseline acceptance JSON artifact")
    parser.add_argument("--treatment", required=True, help="Path to treatment acceptance JSON artifact")
    parser.add_argument("--name", required=True, help="Eval run name, no spaces")
    parser.add_argument("--mode", default=None, help="Acceptance mode to compare (default: first of local/cloud/langgraph)")
    parser.add_argument("--skill", default=None, help="Skill/prompt identifier under test")
    parser.add_argument("--branch", default=None, help="Git branch used for treatment")
    parser.add_argument("--commit", default=None, help="Git commit used for treatment")
    parser.add_argument("--model", default=None, help="Model/provider used for treatment")
    parser.add_argument("--corpus-root", default=None, help="Corpus/experiment root used for treatment")
    args = parser.parse_args(argv)

    report = build_report(args)
    print_report(report)

    try:
        LOCAL_EVAL_DIR.mkdir(parents=True, exist_ok=True)
        out_path = LOCAL_EVAL_DIR / f"skill_eval_{args.name}.json"
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Evidence: {out_path}")
    except OSError as exc:
        print(f"WARNING: could not write local evidence: {exc}")

    return 0 if report["status"] in {"PASS", "NEEDS-REVIEW"} else 2


if __name__ == "__main__":
    raise SystemExit(main())