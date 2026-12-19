"""Compare two acceptance reports and classify the drift against an owner budget.

This is the in-repo successor of the ad-hoc diff script that lived in ``%TEMP%``
during P48/P71.  It keeps the raw diff output and adds an explicit, signed
budget, because the strict criterion ("the context of the 78 frozen questions
must stay byte-identical") is provably impossible for a batch of corpus
patches: any token change moves the corpus-wide BM25 statistics and therefore
the retrieval order (KNOWN_TRAPS #97).

Usage:
    python scripts/acceptance_diff.py --left <a.json> --right <b.json>
             [--mode local] [--budget <budget.json>] [--out <report.json>]

Without ``--budget`` the tool only reports the raw diffs (legacy behaviour, no
verdict).  With ``--budget`` every changed question is classified:

* ``metric_breaking`` - a protected metric regressed, a refusal marker turned
  on, the provider changed, or the cloud fallback was used.  Always FAIL.
* ``bounded`` - the answer text or the citations changed but no metric broke.
  Consumes the owner-signed budget.
* ``known_drift`` - a protected metric regressed on a question/metric pair the
  owner has explicitly excepted in ``known_baseline_drift`` (measured
  baseline drift, see KNOWN_TRAPS #108).  Reported, never a violation, and
  never downgrades refusal/cloud/provider breaks.
* ``no_op`` - nothing changed.

The budget file must be signed by the owner (see
``docs/quality/p71_acceptance_budget.json``); an unsigned or malformed budget
is rejected before anything is measured.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DIFF_KEYS = ("metric_diffs", "provider_diffs", "answer_diffs", "citation_diffs")
VALID_OPTIONS = {"a", "b", "c"}
REQUIRED_SIGNATURE_FIELDS = ("owner_ruling_ref", "signed_by", "signed_at")
DEFAULT_PROTECTED_METRICS = (
    "answer_hit",
    "semantic_hit",
    "citation_doc_hit",
    "citation_page_hit",
)
ANSWER_PREVIEW_CHARS = 400


class BudgetError(ValueError):
    """Raised when the owner-signed budget is missing, unsigned or malformed."""


def load_report(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def index_records(report: dict[str, Any], mode: str) -> dict[str, dict[str, Any]]:
    results = report.get("results", {}).get(mode, {})
    items = results.get("records") if isinstance(results, dict) else results
    out: dict[str, dict[str, Any]] = {}
    for item in items or []:
        out[str(item.get("id"))] = item
    return out


def citation_signature(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Citation identity of an answer.

    The acceptance schema stores the page in ``page_number``.  The legacy
    ``%TEMP%`` diff script read ``page`` instead, so every page compared as
    ``None`` and a citation that moved to another page looked unchanged.  The
    page is part of the legal identity of a citation, so it is compared here.
    """
    out: list[dict[str, Any]] = []
    for citation in result.get("citations") or []:
        page = citation.get("page_number")
        if page is None:
            page = citation.get("page")
        if isinstance(page, bool):
            page = None
        elif isinstance(page, (int, float)):
            page = int(page)
        else:
            page = None
        out.append(
            {
                "document_id": str(citation.get("document_id") or ""),
                "page_number": page,
            }
        )
    return out


def _is_regression(left: Any, right: Any) -> bool:
    """A metric regressed when it was true and is not true any more."""
    return bool(left) and not bool(right)


def _turned_on(left: Any, right: Any) -> bool:
    """A hard flag was switched on (refusal marker, cloud fallback)."""
    return not bool(left) and bool(right)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _page_changes(
    left: list[dict[str, Any]], right: list[dict[str, Any]]
) -> dict[str, list[str]]:
    left_set = {(c["document_id"], c["page_number"]) for c in left}
    right_set = {(c["document_id"], c["page_number"]) for c in right}
    return {
        "removed": sorted(f"{doc}:{page}" for doc, page in left_set - right_set),
        "added": sorted(f"{doc}:{page}" for doc, page in right_set - left_set),
    }


def classify_question(
    left: dict[str, Any],
    right: dict[str, Any],
    protected_metrics: list[str] | tuple[str, ...],
) -> dict[str, Any]:
    """Classify one question pair against the protected metrics."""
    left_metrics = left.get("metrics") or {}
    right_metrics = right.get("metrics") or {}
    left_result = left.get("result") or {}
    right_result = right.get("result") or {}

    metric_changes = {
        key: [left_metrics.get(key), right_metrics.get(key)]
        for key in sorted(set(left_metrics) | set(right_metrics))
        if left_metrics.get(key) != right_metrics.get(key)
    }
    regressions = [
        key
        for key in protected_metrics
        if _is_regression(left_metrics.get(key), right_metrics.get(key))
    ]
    refusal_on = _turned_on(
        left_metrics.get("refusal_marker"), right_metrics.get("refusal_marker")
    )
    cloud_on = _turned_on(
        left_metrics.get("secondary_cloud_used"), right_metrics.get("secondary_cloud_used")
    )
    provider_left = str(left_result.get("provider") or "")
    provider_right = str(right_result.get("provider") or "")
    provider_changed = provider_left != provider_right

    answer_left = str(left_result.get("answer") or "").strip()
    answer_right = str(right_result.get("answer") or "").strip()
    answer_changed = answer_left != answer_right

    citations_left = citation_signature(left_result)
    citations_right = citation_signature(right_result)
    citation_changed = citations_left != citations_right
    count_delta = len(citations_right) - len(citations_left)

    reasons: list[str] = []
    if regressions:
        reasons.append("metric_regression:" + ",".join(regressions))
    if refusal_on:
        reasons.append("refusal_marker_on")
    if cloud_on:
        reasons.append("cloud_fallback_used")
    if provider_changed:
        reasons.append(f"provider_changed:{provider_left}->{provider_right}")

    if reasons:
        classification = "metric_breaking"
    elif answer_changed or citation_changed or metric_changes:
        classification = "bounded"
    else:
        classification = "no_op"

    return {
        "classification": classification,
        "reasons": reasons,
        "metric_changes": metric_changes,
        "regressions": regressions,
        "answer_changed": answer_changed,
        "answer_sha256": [_sha256(answer_left), _sha256(answer_right)],
        "answer_preview": [answer_left[:ANSWER_PREVIEW_CHARS], answer_right[:ANSWER_PREVIEW_CHARS]],
        "citation_changed": citation_changed,
        "citation_count_delta": count_delta,
        "citation_abs_count_delta": abs(count_delta),
        "citation_page_changes": _page_changes(citations_left, citations_right),
        "provider": [provider_left, provider_right],
    }


def _require_int(value: Any, field: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BudgetError(f"{field} must be an integer, got {value!r}")
    if value < minimum:
        raise BudgetError(f"{field} must be >= {minimum}, got {value!r}")
    return value


def load_budget(path: Path) -> dict[str, Any]:
    """Load and validate the owner-signed budget.

    An unsigned, incomplete or malformed budget is rejected: the agent may not
    widen the acceptance criterion on its own.
    """
    if not path.is_file():
        raise BudgetError(f"budget file not found: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BudgetError(f"budget file is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise BudgetError("budget file must contain a JSON object")
    for field in REQUIRED_SIGNATURE_FIELDS:
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            raise BudgetError(f"budget is not signed: missing '{field}'")
    option = payload.get("accepted_option")
    if option not in VALID_OPTIONS:
        raise BudgetError(
            f"accepted_option must be one of {sorted(VALID_OPTIONS)}, got {option!r}"
        )
    max_changed = _require_int(
        payload.get("max_changed_questions"), "max_changed_questions"
    )
    max_delta = _require_int(
        payload.get("max_citation_delta_per_question"),
        "max_citation_delta_per_question",
    )
    protected = payload.get("protected_metrics")
    if (
        not isinstance(protected, list)
        or not protected
        or not all(isinstance(item, str) and item.strip() for item in protected)
    ):
        raise BudgetError("protected_metrics must be a non-empty list of metric names")
    forbidden = payload.get("forbidden_question_ids", [])
    if not isinstance(forbidden, list) or not all(
        isinstance(item, str) and item.strip() for item in forbidden
    ):
        raise BudgetError("forbidden_question_ids must be a list of question ids")
    known_drift = _parse_known_baseline_drift(
        payload.get("known_baseline_drift", []), list(protected)
    )
    return {
        "owner_ruling_ref": payload["owner_ruling_ref"].strip(),
        "signed_by": payload["signed_by"].strip(),
        "signed_at": payload["signed_at"].strip(),
        "accepted_option": option,
        "max_changed_questions": max_changed,
        "max_citation_delta_per_question": max_delta,
        "protected_metrics": list(protected),
        "forbidden_question_ids": list(forbidden),
        "known_baseline_drift": known_drift,
        "source": str(path),
    }


def _parse_known_baseline_drift(raw: Any, protected: list[str]) -> list[dict[str, str]]:
    """Validate the owner-signed baseline-drift exceptions (P72.D1, trap #108).

    Each entry excepts exactly one (question, protected metric) pair and must
    carry the ruling reference that backs it.  Anything broader - an unknown
    metric, a duplicate pair, a missing reference - is rejected so an
    exception can never silently widen into a general threshold change.
    """
    if not isinstance(raw, list):
        raise BudgetError("known_baseline_drift must be a list")
    out: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            raise BudgetError("known_baseline_drift entries must be objects")
        qid = entry.get("question_id")
        metric = entry.get("metric")
        ruling_ref = entry.get("ruling_ref")
        if not isinstance(qid, str) or not qid.strip():
            raise BudgetError("known_baseline_drift.question_id must be a non-empty string")
        if metric not in protected:
            raise BudgetError(
                f"known_baseline_drift.metric must be a protected metric, got {metric!r}"
            )
        if not isinstance(ruling_ref, str) or not ruling_ref.strip():
            raise BudgetError("known_baseline_drift.ruling_ref must be a non-empty string")
        pair = (qid.strip(), metric)
        if pair in seen:
            raise BudgetError(f"known_baseline_drift duplicate entry: {pair}")
        seen.add(pair)
        out.append(
            {
                "question_id": qid.strip(),
                "metric": metric,
                "ruling_ref": ruling_ref.strip(),
            }
        )
    return out


def apply_budget(
    questions: dict[str, dict[str, Any]], budget: dict[str, Any]
) -> dict[str, Any]:
    """Apply the owner budget to the classified questions."""
    exceptions: dict[str, set[str]] = {}
    for entry in budget.get("known_baseline_drift", []) or []:
        exceptions.setdefault(str(entry.get("question_id")), set()).add(
            str(entry.get("metric"))
        )

    def _is_known_drift(qid: str, item: dict[str, Any]) -> bool:
        # An exception covers ONLY the metric regressions it names: a refusal
        # flip, a cloud fallback or a provider change on the same question
        # still breaks, and callers that do not carry "regressions" (the
        # shadow gate) can never be downgraded by an exception.
        regressions = set(item.get("regressions") or [])
        if not regressions or not regressions <= exceptions.get(qid, set()):
            return False
        other = [
            reason
            for reason in (item.get("reasons") or [])
            if not str(reason).startswith("metric_regression:")
        ]
        return not other

    known_drift = sorted(
        qid
        for qid, item in questions.items()
        if item["classification"] == "metric_breaking" and _is_known_drift(qid, item)
    )
    metric_breaking = sorted(
        qid
        for qid, item in questions.items()
        if item["classification"] == "metric_breaking" and qid not in known_drift
    )
    bounded = sorted(
        qid for qid, item in questions.items() if item["classification"] == "bounded"
    )
    no_op = sorted(
        qid for qid, item in questions.items() if item["classification"] == "no_op"
    )

    violations: list[dict[str, Any]] = []
    for qid in metric_breaking:
        violations.append(
            {
                "kind": "metric_breaking",
                "question_id": qid,
                "reasons": questions[qid]["reasons"],
            }
        )

    forbidden = set(budget["forbidden_question_ids"])
    # A forbidden question fails even when its drift is excepted: the
    # exception covers a stale baseline, never permission to move AC-27.
    changed = set(metric_breaking) | set(bounded) | set(known_drift)
    for qid in sorted(forbidden & changed):
        violations.append({"kind": "forbidden_question", "question_id": qid})

    if len(bounded) > budget["max_changed_questions"]:
        violations.append(
            {
                "kind": "budget_exceeded",
                "field": "max_changed_questions",
                "used": len(bounded),
                "limit": budget["max_changed_questions"],
            }
        )
    for qid in bounded:
        delta = questions[qid]["citation_abs_count_delta"]
        if delta > budget["max_citation_delta_per_question"]:
            violations.append(
                {
                    "kind": "budget_exceeded",
                    "field": "max_citation_delta_per_question",
                    "question_id": qid,
                    "used": delta,
                    "limit": budget["max_citation_delta_per_question"],
                }
            )

    max_used_delta = max(
        (questions[qid]["citation_abs_count_delta"] for qid in bounded), default=0
    )
    return {
        "verdict": "FAIL" if violations else "PASS",
        "violations": violations,
        "classification": {
            "metric_breaking": metric_breaking,
            "bounded": bounded,
            "known_drift": known_drift,
            "no_op": no_op,
        },
        "budget_usage": {
            "max_changed_questions": budget["max_changed_questions"],
            "used_changed_questions": len(bounded),
            "max_citation_delta_per_question": budget["max_citation_delta_per_question"],
            "used_max_citation_delta": max_used_delta,
            "forbidden_question_ids": sorted(forbidden),
            "forbidden_hit": sorted(forbidden & changed),
            "known_baseline_drift": budget.get("known_baseline_drift", []),
            "known_drift_hit": known_drift,
        },
    }


def build_report(
    left_path: Path,
    right_path: Path,
    mode: str = "local",
    budget: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare two acceptance reports and build the machine-readable report."""
    left_records = index_records(load_report(left_path), mode)
    right_records = index_records(load_report(right_path), mode)
    common = sorted(set(left_records) & set(right_records))

    protected = (
        budget["protected_metrics"] if budget else list(DEFAULT_PROTECTED_METRICS)
    )
    questions = {
        qid: classify_question(left_records[qid], right_records[qid], protected)
        for qid in common
    }

    metric_diffs = {
        qid: item["metric_changes"] for qid, item in questions.items() if item["metric_changes"]
    }
    provider_diffs = {
        qid: item["provider"]
        for qid, item in questions.items()
        if item["provider"][0] != item["provider"][1]
    }
    answer_diffs = {
        qid: {
            "left_sha256": item["answer_sha256"][0],
            "right_sha256": item["answer_sha256"][1],
            "left_preview": item["answer_preview"][0],
            "right_preview": item["answer_preview"][1],
        }
        for qid, item in questions.items()
        if item["answer_changed"]
    }
    citation_diffs = {
        qid: {
            "count_delta": item["citation_count_delta"],
            "pages": item["citation_page_changes"],
        }
        for qid, item in questions.items()
        if item["citation_changed"]
    }

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "left": str(left_path),
        "right": str(right_path),
        "questions": {
            "left": len(left_records),
            "right": len(right_records),
            "common": len(common),
            "only_left": sorted(set(left_records) - set(right_records)),
            "only_right": sorted(set(right_records) - set(left_records)),
        },
        "metric_diffs": metric_diffs,
        "provider_diffs": provider_diffs,
        "answer_diffs": answer_diffs,
        "citation_diffs": citation_diffs,
        "all_diffs_empty": not any(
            [metric_diffs, provider_diffs, answer_diffs, citation_diffs]
        ),
    }

    if budget is None:
        report["budget"] = None
        report["verdict"] = None
        report["violations"] = []
        report["note"] = "legacy mode: no budget supplied, no verdict is computed"
        report["classification"] = {
            "metric_breaking": sorted(
                qid
                for qid, item in questions.items()
                if item["classification"] == "metric_breaking"
            ),
            "bounded": sorted(
                qid
                for qid, item in questions.items()
                if item["classification"] == "bounded"
            ),
            "no_op": sorted(
                qid for qid, item in questions.items() if item["classification"] == "no_op"
            ),
        }
        return report

    applied = apply_budget(questions, budget)
    report["budget"] = {
        "owner_ruling_ref": budget["owner_ruling_ref"],
        "signed_by": budget["signed_by"],
        "signed_at": budget["signed_at"],
        "accepted_option": budget["accepted_option"],
        "max_changed_questions": budget["max_changed_questions"],
        "max_citation_delta_per_question": budget["max_citation_delta_per_question"],
        "protected_metrics": budget["protected_metrics"],
        "forbidden_question_ids": budget["forbidden_question_ids"],
        "known_baseline_drift": budget.get("known_baseline_drift", []),
        "source": budget["source"],
    }
    report["classification"] = applied["classification"]
    report["budget_usage"] = applied["budget_usage"]
    report["verdict"] = applied["verdict"]
    report["violations"] = applied["violations"]
    report["changed_questions"] = {
        qid: questions[qid]
        for qid in sorted(
            set(report["classification"]["metric_breaking"])
            | set(report["classification"]["bounded"])
            | set(report["classification"].get("known_drift", []))
        )
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--left", required=True, type=Path, help="baseline report")
    parser.add_argument("--right", required=True, type=Path, help="current report")
    parser.add_argument("--mode", default="local", help="results mode (default: local)")
    parser.add_argument("--budget", type=Path, help="owner-signed budget json")
    parser.add_argument("--out", type=Path, help="write the report json here")
    args = parser.parse_args(argv)

    budget = None
    if args.budget:
        try:
            budget = load_budget(args.budget)
        except BudgetError as exc:
            print(
                json.dumps({"verdict": "FAIL", "error": str(exc)}, ensure_ascii=True),
                file=sys.stderr,
            )
            return 2

    report = build_report(args.left, args.right, args.mode, budget)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    summary = {
        "left": str(args.left),
        "right": str(args.right),
        "questions": report["questions"]["common"],
        "all_diffs_empty": report["all_diffs_empty"],
        "metric_diffs": sorted(report["metric_diffs"]),
        "provider_diffs": sorted(report["provider_diffs"]),
        "answer_diffs": sorted(report["answer_diffs"]),
        "citation_diffs": sorted(report["citation_diffs"]),
        "classification": report["classification"],
        "budget_usage": report.get("budget_usage"),
        "verdict": report["verdict"],
        "violations": report["violations"],
        "out": str(args.out) if args.out else None,
    }
    print(json.dumps(summary, ensure_ascii=True, indent=1))
    if report["verdict"] is None:
        return 0
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
