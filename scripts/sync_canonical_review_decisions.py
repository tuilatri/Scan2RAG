"""P11-00D: sync owner-approved canonical decisions to the runtime store.

The P9-04 review decisions are produced by the human reviewer in the experiment
workspace (`data_experiments/qwen3.5-2b/scripts/review_canonical_fact.py`).
This script copies **approved** decisions into the runtime store
(`data/canonical/medical_scores.json`) and the runtime decisions file
(`data/canonical/review_decisions.json`).

Safety rules:
- Only decisions with `approved=true` and a human reviewer are copied.
- A fact is copied only when the runtime store has the same id **and** the same
  numeric value; mismatches are reported and skipped.
- The runtime `condition` is never overwritten — it already holds the
  owner-corrected text; only review metadata is applied.
- `--dry-run` is the default (and is accepted explicitly): it reports what would
  change without writing; `--apply` writes.

Usage:
  python scripts/sync_canonical_review_decisions.py --dry-run
  python scripts/sync_canonical_review_decisions.py --apply
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Fact ids contain Vietnamese diacritics; a cp932/legacy console must not crash
# the sync report.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
EXPERIMENT_STORE = (
    ROOT / "data_experiments" / "qwen3.5-2b" / "data" / "canonical" / "medical_scores.json"
)
EXPERIMENT_DECISIONS = (
    ROOT / "data_experiments" / "qwen3.5-2b" / "data" / "canonical" / "review_decisions.json"
)
RUNTIME_STORE = ROOT / "data" / "canonical" / "medical_scores.json"
RUNTIME_DECISIONS = ROOT / "data" / "canonical" / "review_decisions.json"


def _is_human_approved(decision: dict[str, Any]) -> bool:
    reviewer = str(decision.get("reviewer", "")).strip()
    return (
        bool(decision.get("approved"))
        and bool(decision.get("evidence_checked"))
        and reviewer.lower() != "agent"
        and bool(reviewer)
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="explicit dry-run (default; writes nothing)",
    )
    parser.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    args = parser.parse_args()

    if not EXPERIMENT_DECISIONS.exists():
        print(f"SYNC FAIL: missing owner decisions {EXPERIMENT_DECISIONS}")
        print("        The owner must run the P9-04 review CLI first.")
        return 1
    if not RUNTIME_STORE.exists():
        print(f"SYNC FAIL: missing runtime store {RUNTIME_STORE}")
        return 1

    decisions = json.loads(EXPERIMENT_DECISIONS.read_text(encoding="utf-8"))
    payload = json.loads(RUNTIME_STORE.read_text(encoding="utf-8"))
    runtime_facts = {fact["id"]: fact for fact in payload.get("facts", [])}
    experiment_payload = json.loads(EXPERIMENT_STORE.read_text(encoding="utf-8"))
    experiment_facts = {fact["id"]: fact for fact in experiment_payload.get("facts", [])}

    applied: list[str] = []
    skipped: list[str] = []
    rejected: list[str] = []
    for fact_id, decision in decisions.items():
        if not _is_human_approved(decision):
            rejected.append(fact_id)
            continue
        fact = runtime_facts.get(fact_id)
        if fact is None:
            skipped.append(f"{fact_id}: not present in runtime store")
            continue
        source_fact = experiment_facts.get(fact_id)
        if source_fact is None:
            skipped.append(f"{fact_id}: not present in experiment store")
            continue
        if float(source_fact["value"]) != float(fact["value"]):
            skipped.append(
                f"{fact_id}: value mismatch exp={source_fact['value']} run={fact['value']}"
            )
            continue
        applied.append(fact_id)

    print(f"decisions={len(decisions)} approved_for_sync={len(applied)} skipped={len(skipped)} not_approved={len(rejected)}")
    for item in skipped:
        print("  SKIP", item)
    for item in rejected:
        print("  NOT-APPROVED", item)

    if not args.apply:
        print("dry-run: nothing written")
        return 0

    now = datetime.now(timezone.utc).isoformat()
    runtime_decisions: dict[str, Any] = {}
    if RUNTIME_DECISIONS.exists():
        runtime_decisions = json.loads(RUNTIME_DECISIONS.read_text(encoding="utf-8"))
    for fact_id in applied:
        decision = decisions[fact_id]
        fact = runtime_facts[fact_id]
        fact["reviewer"] = decision["reviewer"]
        fact["needs_human"] = False
        fact["authoritative"] = True
        fact["authoritative_source"] = "human_review"
        fact["metadata"] = fact.get("metadata", {})
        fact["metadata"]["review_note"] = decision.get("note", "")
        fact["metadata"]["reviewed_at"] = decision.get("reviewed_at", now)
        fact["metadata"]["synced_from"] = "P9-04 experiment review_decisions.json"
        runtime_decisions[fact_id] = {
            "reviewer": decision["reviewer"],
            "approved": True,
            "evidence_checked": True,
            "note": decision.get("note", ""),
            "reviewed_at": decision.get("reviewed_at", now),
            "synced_at": now,
        }

    RUNTIME_STORE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    RUNTIME_DECISIONS.parent.mkdir(parents=True, exist_ok=True)
    RUNTIME_DECISIONS.write_text(
        json.dumps(runtime_decisions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"applied={len(applied)} store={RUNTIME_STORE} decisions={RUNTIME_DECISIONS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
