"""Repair: undo an unintended probe write on the runtime canonical store.

A probe run of `scripts/review_canonical_fact.py` against the runtime store
recorded `reviewer="Test Human"` + `metadata.review_note/reviewed_at` on
`thông_tư_105_p23_score_001` and created `data/canonical/review_decisions.json`.

This script restores the fact to the exact shape shared by all other 928
runtime facts (`reviewer="agent"`, `needs_human=true`, `authoritative=false`,
empty `metadata`) and removes the probe decision file.

Usage:
  python scripts/repair_runtime_store_probe.py [--apply]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "data" / "canonical" / "medical_scores.json"
DECISIONS = ROOT / "data" / "canonical" / "review_decisions.json"
PROBE_FACT = "thông_tư_105_p23_score_001"
PROBE_REVIEWER = "Test Human"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write (default: dry-run)")
    args = parser.parse_args()

    payload = json.loads(STORE.read_text(encoding="utf-8"))
    facts = payload.get("facts", [])
    target = next((f for f in facts if f.get("id") == PROBE_FACT), None)
    if target is None:
        print(f"REPAIR: fact {PROBE_FACT} not found — nothing to do")
        return 0

    if target.get("reviewer") != PROBE_REVIEWER:
        print(f"REPAIR: fact {PROBE_FACT} reviewer is {target.get('reviewer')!r} — no probe marker")
    else:
        target["reviewer"] = "agent"
        target["needs_human"] = True
        target["authoritative"] = False
        target["metadata"] = {}
        print(f"REPAIR: restored {PROBE_FACT} -> reviewer='agent', metadata={{}}")

    shapes = Counter(
        (f.get("reviewer"), f.get("needs_human"), f.get("authoritative"), tuple(sorted((f.get("metadata") or {}).keys())))
        for f in facts
    )
    print("shape distribution after repair:", dict(shapes))
    print(f"decisions file present: {DECISIONS.exists()}")

    if not args.apply:
        print("dry-run: nothing written")
        return 0

    STORE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if DECISIONS.exists():
        DECISIONS.unlink()
        print(f"REPAIR: removed {DECISIONS}")
    print(f"REPAIR: wrote {STORE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
