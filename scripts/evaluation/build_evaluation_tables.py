"""Loaders for real Scan2RAG evaluation artifacts.

The loaders intentionally read existing JSON artifacts only. They never run
the retrieval/OCR/LLM pipeline and never fabricate missing metrics.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(os.getenv("EVAL_DATA_ROOT", REPO_ROOT / "data")).resolve()
EXPERIMENT_ROOT = Path(
    os.getenv("EVAL_EXPERIMENT_ROOT", REPO_ROOT / "data_experiments" / "qwen3.5-2b")
).resolve()

BENCHMARKS = DATA_ROOT / "benchmarks"
EXPORTS = DATA_ROOT / "exports"
EXPERIMENT_EXPORTS = EXPERIMENT_ROOT / "data" / "exports"

PLANNED_ARTIFACTS = [
    ("OCR benchmark", BENCHMARKS / "ocr_engine_comparison.json"),
    ("Diacritics verification", BENCHMARKS / "diacritics_verification.json"),
    ("RAGAS milestone 2", BENCHMARKS / "ragas_milestone2_report.json"),
    ("OCR comparison summary", BENCHMARKS / "ocr_comparison" / "benchmark_summary.json"),
    ("Gemini auditor", BENCHMARKS / "ocr_comparison" / "gemini_auditor_report.json"),
    ("Qwen3-VL auditor", BENCHMARKS / "ocr_comparison" / "qwen3_vl_4b_report.json"),
    ("Acceptance timeline report", DATA_ROOT / "exports" / "acceptance_report.json"),
    ("Acceptance milestone 2", DATA_ROOT / "exports" / "acceptance_report_m2.json"),
    ("Acceptance milestone 3", DATA_ROOT / "exports" / "acceptance_report_m3.json"),
    ("Acceptance milestone 5", DATA_ROOT / "exports" / "acceptance_report_m5.json"),
    ("Eval run 1", DATA_ROOT / "exports" / "eval_run1.json"),
    ("Eval run 2", DATA_ROOT / "exports" / "eval_run2.json"),
    ("Eval run 3", DATA_ROOT / "exports" / "eval_run3.json"),
    ("Experiment variance", EXPERIMENT_EXPORTS / "acceptance_variance_summary_v3.json"),
    ("Experiment cloud verify", EXPERIMENT_EXPORTS / "cloud_verify_groq.json"),
]

METRIC_COLUMNS = [
    "answer_hit",
    "semantic_hit",
    "citation_doc_hit",
    "citation_page_hit",
    "refusal_marker",
]


def read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def split_fraction(value: Any) -> tuple[int | None, int | None]:
    if not isinstance(value, str) or "/" not in value:
        return None, None
    left, right = value.split("/", 1)
    try:
        return int(left), int(right)
    except ValueError:
        return None, None


def artifact_inventory() -> pd.DataFrame:
    rows = []
    for purpose, path in PLANNED_ARTIFACTS:
        size_kb = round(path.stat().st_size / 1024, 1) if path.exists() else None
        payload = read_json(path) if path.exists() else None
        rows.append(
            {
                "purpose": purpose,
                "path": str(path),
                "exists": path.exists(),
                "size_kb": size_kb,
                "generated_at": payload.get("generated_at") if isinstance(payload, dict) else None,
            }
        )
    return pd.DataFrame(rows)


def missing_artifacts() -> pd.DataFrame:
    inventory = artifact_inventory()
    return inventory[~inventory["exists"]].reset_index(drop=True)


def _acceptance_rows_from_file(path: Path) -> list[dict[str, Any]]:
    payload = read_json(path)
    if not payload:
        return []
    generated_at = payload.get("generated_at")
    rows: list[dict[str, Any]] = []
    for mode, result in payload.get("results", {}).items():
        summary = result.get("summary") if isinstance(result, dict) else None
        if not summary:
            continue
        row: dict[str, Any] = {
            "file": path.name,
            "generated_at": generated_at,
            "mode": mode,
            "questions": summary.get("questions"),
        }
        for metric in METRIC_COLUMNS:
            numerator, denominator = split_fraction(summary.get(metric))
            row[f"{metric}_hit"] = summary.get(metric)
            row[f"{metric}_num"] = numerator
            row[f"{metric}_den"] = denominator
        row["secondary_cloud_count"] = summary.get("secondary_cloud_count")
        row["local_fallback_count"] = summary.get("local_fallback_count")
        row["providers"] = ", ".join(summary.get("providers", []))
        rows.append(row)
    return rows


def acceptance_rows() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for path in sorted(EXPORTS.glob("acceptance_*.json")) + sorted(EXPORTS.glob("eval_run*.json")):
        rows.extend(_acceptance_rows_from_file(path))
    return pd.DataFrame(rows)


def experiment_acceptance_rows(version: str = "v3") -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for path in sorted(EXPERIMENT_EXPORTS.glob("acceptance_local_*.json")):
        rows.extend(_acceptance_rows_from_file(path))
    frame = pd.DataFrame(rows)
    if frame.empty or version == "all":
        return frame
    return frame[frame["file"].str.contains(version, na=False)].reset_index(drop=True)


def hybrid_index_rows() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for path in sorted(EXPORTS.glob("acceptance_*.json")):
        payload = read_json(path)
        if not payload:
            continue
        for mode, result in payload.get("results", {}).items():
            if not isinstance(result, dict):
                continue
            if "points" not in result:
                continue
            rows.append(
                {
                    "file": path.name,
                    "generated_at": payload.get("generated_at"),
                    "mode": mode,
                    "points": result.get("points"),
                    "expected_points": result.get("expected_points"),
                    "pass": result.get("pass"),
                    "exit_code": result.get("exit_code"),
                }
            )
    return pd.DataFrame(rows)


def variance_rows() -> pd.DataFrame:
    payload = read_json(EXPERIMENT_EXPORTS / "acceptance_variance_summary_v3.json")
    if not payload:
        return pd.DataFrame()
    rows = []
    for model, model_payload in payload.get("models", {}).items():
        for metric, metric_payload in model_payload.get("metrics", {}).items():
            rows.append(
                {
                    "model": model,
                    "metric": metric,
                    "runs": ", ".join(str(item) for item in metric_payload.get("runs", [])),
                    "mean": metric_payload.get("mean"),
                    "median": metric_payload.get("median"),
                    "denominator": metric_payload.get("denominator"),
                }
            )
    return pd.DataFrame(rows)


def citation_failure_rows() -> pd.DataFrame:
    candidates = [
        path
        for path in EXPORTS.glob("acceptance_*.json")
        if read_json(path)
    ]
    if not candidates:
        return pd.DataFrame()
    latest_path = max(candidates, key=lambda path: path.stat().st_mtime)
    payload = read_json(latest_path)
    rows: list[dict[str, Any]] = []
    for mode, result in payload.get("results", {}).items():
        if not isinstance(result, dict):
            continue
        for record in result.get("records", []):
            metrics = record.get("metrics", {})
            failed = any(
                metrics.get(key) is False
                for key in ("answer_hit", "citation_doc_hit", "citation_page_hit")
            )
            if not failed:
                continue
            rows.append(
                {
                    "source_file": latest_path.name,
                    "id": record.get("id"),
                    "mode": mode,
                    "answer_hit": metrics.get("answer_hit", pd.NA),
                    "semantic_hit": metrics.get("semantic_hit", pd.NA),
                    "citation_doc_hit": metrics.get("citation_doc_hit", pd.NA),
                    "citation_page_hit": metrics.get("citation_page_hit", pd.NA),
                    "refusal_marker": metrics.get("refusal_marker", pd.NA),
                    "secondary_cloud_used": metrics.get("secondary_cloud_used", pd.NA),
                    "local_fallback_used": metrics.get("local_fallback_used", pd.NA),
                    "query": record.get("query"),
                }
            )
    return pd.DataFrame(rows)


def scalar_report_rows(paths: list[Path]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for path in paths:
        payload = read_json(path)
        if not payload:
            continue
        for key, value in payload.items():
            if isinstance(value, (str, int, float, bool)) or value is None:
                rows.append(
                    {
                        "source": path.name,
                        "key": key,
                        "value": json.dumps(value, ensure_ascii=False),
                    }
                )
            elif isinstance(value, list):
                rows.append({"source": path.name, "key": key, "value": f"list[{len(value)}]"})
            elif isinstance(value, dict):
                rows.append({"source": path.name, "key": key, "value": f"dict[{len(value)}]"})
    return pd.DataFrame(rows)


def benchmark_scalar_rows() -> pd.DataFrame:
    return scalar_report_rows(
        [
            BENCHMARKS / "ocr_engine_comparison.json",
            BENCHMARKS / "diacritics_verification.json",
            BENCHMARKS / "ocr_comparison" / "benchmark_summary.json",
            BENCHMARKS / "ocr_comparison" / "gemini_auditor_report.json",
            BENCHMARKS / "ocr_comparison" / "qwen3_vl_4b_report.json",
        ]
    )


def experiment_scalar_rows() -> pd.DataFrame:
    return scalar_report_rows(
        [
            EXPERIMENT_EXPORTS / "acceptance_variance_summary_v3.json",
            EXPERIMENT_EXPORTS / "cloud_verify_groq.json",
        ]
    )