"""P71.X2 - turn the sentence-level analysis into pending patch lots.

The builder is deliberately dumb on purpose: it takes the nodes
``analyze_p71_x2_sentence_repair.py`` marked eligible, re-checks every one of
them against the **real** gates of ``patch_p69_text_nodes.validate_lot``
(provenance in the clean page, number-lock, marker-lock, layer shas) and only
then writes a manifest in the same schema as the P69/P71 lots so the proven
patcher can apply it unchanged.

Every lot is written with ``status=pending`` and empty signature fields: the
agent never signs a lot. Nothing touches the corpus, the index or the manifest
until the owner signs.

Usage:
    python scripts/build_p71_x2_sentence_lots.py
        --analysis data/exports/analysis/p71_x2_sentence_repair.json
        --audit data/exports/analysis/p71_x2_scope_detail.json
        --out-manifest data/exports/analysis/p71_x2_manifest_draft.json
        [--lot-size 5] [--document thông_tư_68] [--out-report <json>]
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import patch_p69_text_nodes as patcher  # noqa: E402
from build_p71_garble_lots import layer_expectations, vl_source_path  # noqa: E402

MAX_LOT_SIZE = 5
RISK_CLASS = "G2"


def sha256_text(text: str) -> str:
    import hashlib

    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def page_number(page: Any) -> int:
    try:
        return int(str(page))
    except (TypeError, ValueError):
        return 0


def build_entries(
    analysis: dict[str, Any], audit: dict[str, Any], document_filter: str | None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return ``(entries, skipped)`` for the eligible nodes."""
    records = {str(r.get("node_id")): r for r in audit.get("records") or []}
    entries: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    for row in analysis.get("nodes") or []:
        node_id = str(row.get("node_id") or "")
        document_id = str(row.get("document_id") or "")
        status = str(row.get("status") or "")
        tier = str(row.get("tier") or "")

        if document_filter and document_id != document_filter:
            continue
        if status != "repairable_all_sentences":
            continue
        if not all((row.get("validator") or {}).values()):
            skipped.append({"node_id": node_id, "reason": "validator lock"})
            continue
        if tier.upper() == "D":
            skipped.append({"node_id": node_id, "reason": "tier D excluded"})
            continue

        record = records.get(node_id) or {}
        old_content = str(record.get("old_content") or "")
        new_content = str(row.get("new_content") or "")
        if not old_content or not new_content or new_content == old_content:
            skipped.append({"node_id": node_id, "reason": "empty or unchanged content"})
            continue
        if patcher.garble_hits(new_content):
            skipped.append({"node_id": node_id, "reason": "marker in new content"})
            continue
        if patcher.number_multiset(new_content) != patcher.number_multiset(old_content):
            skipped.append({"node_id": node_id, "reason": "number-lock"})
            continue

        runtime_sha = sha256_text(old_content)
        entries.append(
            {
                "_document_id": document_id,
                "node_id": node_id,
                "page": row.get("page"),
                "tier": tier,
                "verification_status": str(record.get("verification_status") or "pending_signoff"),
                "risk_class": RISK_CLASS,
                "vl_source": vl_source_path(document_id, row.get("page")),
                "old_content_preview": old_content[:160],
                "old_content_sha256": runtime_sha,
                "new_content": new_content,
                "new_content_sha256": sha256_text(new_content),
                "repair_confidence": 0.9,
                "repair_note": (
                    f"sentence-alignment: {len(row.get('sentence_statuses') or [])} sentence(s) "
                    f"replaced from the clean page (similarity >= {analysis.get('min_similarity')})"
                ),
                "expect_in_layers": layer_expectations(document_id, node_id, runtime_sha),
                "token_diff": [],
                "numbers_before": sorted(patcher.number_multiset(old_content)),
                "numbers_after": sorted(patcher.number_multiset(new_content)),
                "confidence": "confirmed",
                "findings": int(row.get("findings") or 0),
            }
        )

    entries.sort(
        key=lambda e: (
            e["_document_id"],
            page_number(e["page"]),
            str(e["node_id"]),
        )
    )
    return entries, skipped


def group_lots(entries: list[dict[str, Any]], lot_size: int) -> list[dict[str, Any]]:
    by_document: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        by_document[str(entry["_document_id"])].append(entry)

    lots: list[dict[str, Any]] = []
    for document_id in sorted(by_document):
        items = by_document[document_id]
        for index in range(0, len(items), lot_size):
            chunk = items[index : index + lot_size]
            number = len([lot for lot in lots if lot["document_id"] == document_id]) + 1
            lots.append(
                {
                    "id": f"P71-X2-{document_id}-{number:03d}",
                    "lot": f"{document_id}-p{chunk[0]['page']}-X2-{number:03d}",
                    "document_id": document_id,
                    "risk_class": RISK_CLASS,
                    "status": "pending",
                    "owner_ruling_ref": "",
                    "signed_by": "",
                    "signed_at": "",
                    "entries": [
                        {k: v for k, v in entry.items() if not k.startswith("_")}
                        for entry in chunk
                    ],
                }
            )
    return lots


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", required=True, type=Path)
    parser.add_argument("--audit", required=True, type=Path)
    parser.add_argument("--out-manifest", required=True, type=Path)
    parser.add_argument("--out-report", type=Path, default=None)
    parser.add_argument("--lot-size", type=int, default=MAX_LOT_SIZE)
    parser.add_argument("--document", default=None, help="restrict to one document (pilot)")
    parser.add_argument(
        "--max-entries",
        type=int,
        default=None,
        help=(
            "cap the number of nodes in this manifest so a large document is measured in "
            "sub-batches (entries are sorted by document, page, node id, so successive "
            "runs with --offset walk the document deterministically)"
        ),
    )
    parser.add_argument("--offset", type=int, default=0, help="skip the first N eligible nodes")
    args = parser.parse_args(argv)

    analysis = json.loads(args.analysis.read_text(encoding="utf-8"))
    audit = json.loads(args.audit.read_text(encoding="utf-8"))
    entries, skipped = build_entries(analysis, audit, args.document)
    if args.offset:
        entries = entries[args.offset :]
    if args.max_entries is not None:
        entries = entries[: args.max_entries]
    lots = group_lots(entries, args.lot_size)

    # Prove the lots against the patcher's real gates before writing anything.
    refusals: list[dict[str, Any]] = []
    for lot in lots:
        problems = patcher.validate_lot(lot)
        if problems:
            refusals.append({"lot": lot["id"], "problems": problems[:5], "count": len(problems)})

    manifest = {
        "version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "note": (
            "P71.X2 - sentence-level repair lots for the OCR-garble nodes that survived the "
            "P71.1 token-level batches. Every lot is PENDING and unsigned: the owner signs by "
            "setting status=approved and filling owner_ruling_ref / signed_by / signed_at. "
            "The agent never self-approves. Tier D (medical point tables) is excluded."
        ),
        "owner_signature_fields": [
            "status=approved",
            "owner_ruling_ref=<reference>",
            "signed_by=<name>",
            "signed_at=<ISO timestamp>",
        ],
        "scope": {
            "analysis": str(args.analysis),
            "min_similarity": analysis.get("min_similarity"),
            "eligible_after_validator": analysis.get("eligible_after_validator"),
            "lot_size": args.lot_size,
            "document_filter": args.document,
            "offset": args.offset,
            "max_entries": args.max_entries,
        },
        "lots": lots,
        "owner_ruling": None,
    }

    args.out_manifest.parent.mkdir(parents=True, exist_ok=True)
    args.out_manifest.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    report = {
        "generated_at": manifest["generated_at"],
        "entries": len(entries),
        "lots": len(lots),
        "skipped": len(skipped),
        "skipped_reasons": dict(collections.Counter(s["reason"] for s in skipped)),
        "validate_lot_refusals": refusals,
        "lots_by_document": dict(collections.Counter(lot["document_id"] for lot in lots)),
        "entries_by_document": dict(collections.Counter(e["_document_id"] for e in entries)),
        "out_manifest": str(args.out_manifest),
    }
    if args.out_report:
        args.out_report.parent.mkdir(parents=True, exist_ok=True)
        args.out_report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=True, indent=1))
    return 0 if not refusals else 1


if __name__ == "__main__":
    raise SystemExit(main())
