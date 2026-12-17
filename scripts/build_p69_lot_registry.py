"""P69 — build the owner-ruling lot registry from the current corpus.

Read-only by default: it scans the runtime corpus for mojibake nodes, aligns
each node against its PaddleOCR-VL-1.8 page and proposes a corrected content.
The output is a **manifest with pending entries** — the owner signs a lot by
setting ``status=approved`` plus ``owner_ruling_ref``; the agent never does.

Usage:
    backend\\.venv\\Scripts\\python.exe scripts\\build_p69_lot_registry.py
    backend\\.venv\\Scripts\\python.exe scripts\\build_p69_lot_registry.py --write
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from patch_p69_text_nodes import (  # noqa: E402
    DEFAULT_MANIFEST,
    EVIDENCE_ROOT,
    REPORT_DIR,
    ROOT,
    RUNTIME_DIR,
    fold,
    garble_hits,
    number_multiset,
    read_layer_nodes,
    repair_candidate,
    sha256_text,
    squeeze,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PLAN_DIR = ROOT / "drafts" / "plans" / "121426_49_draft"

# Risk classes: tier D tables are the hot spot, tier A verified text needs a
# PDF proof, tier B pending text is the cheapest.
RISK_BY_TIER = {"A": "G2", "B": "G1", "D": "G3", "C": "G2"}
MAX_NODES = {"G1": 5, "G2": 5, "G3": 2, "G4": 2}


def classify(node: dict[str, Any]) -> str:
    metadata = node.get("metadata") or {}
    tier = str(metadata.get("source_tier") or node.get("source_tier") or "B")
    if node.get("is_table") or tier == "D":
        return "G3"
    return RISK_BY_TIER.get(tier, "G2")


def evidence_file(document_id: str, page: Any) -> Path | None:
    try:
        number = int(page)
    except (TypeError, ValueError):
        return None
    if number < 1:
        return None
    path = EVIDENCE_ROOT / document_id / f"p{number:03d}.md"
    return path if path.is_file() else None


def build_entries() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (entries, notes) for every dirty node of the runtime corpus."""
    entries: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    for path in sorted(RUNTIME_DIR.glob("*.json")):
        document_id = path.stem
        runtime_nodes = read_layer_nodes("runtime", document_id)
        experiment_nodes = read_layer_nodes("experiment", document_id)
        clean_nodes = read_layer_nodes("clean", document_id)
        for node_id, node in runtime_nodes.items():
            content = str(node.get("content") or "")
            if not garble_hits(content):
                continue
            metadata = node.get("metadata") or {}
            page = node.get("page_number") or metadata.get("page_number") or metadata.get("page")
            risk = classify(node)
            vl_path = evidence_file(document_id, page)
            entry: dict[str, Any] = {
                "node_id": node_id,
                "document_id": document_id,
                "page": page,
                "tier": metadata.get("source_tier") or node.get("source_tier"),
                "verification_status": metadata.get("verification_status"),
                "is_table": bool(node.get("is_table")),
                "risk_class": risk,
                "old_content": content,
                "old_content_sha256": sha256_text(content),
                "expect_in_layers": {
                    "runtime": node_id in runtime_nodes,
                    "experiment": node_id in experiment_nodes,
                    "clean": node_id in clean_nodes,
                },
                "vl_source": str(vl_path.relative_to(ROOT)) if vl_path else "",
                "new_content": "",
                "new_content_sha256": "",
                "repair_confidence": 0.0,
                "repair_note": "",
            }
            if not vl_path:
                entry["repair_note"] = "no VL-1.8 page for this document/page"
                notes.append({"node_id": node_id, "document_id": document_id, "reason": entry["repair_note"]})
                entries.append(entry)
                continue
            vl_text = vl_path.read_text(encoding="utf-8")
            candidate, confidence, note = repair_candidate(content, vl_text)
            entry["repair_confidence"] = confidence
            entry["repair_note"] = note
            if candidate:
                entry["new_content"] = candidate
                entry["new_content_sha256"] = sha256_text(candidate)
            else:
                notes.append(
                    {
                        "node_id": node_id,
                        "document_id": document_id,
                        "reason": f"no candidate: {note}",
                    }
                )
            entries.append(entry)
    return entries, notes


def group_lots(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group dirty nodes into deterministic lots (document + page cluster + risk)."""
    buckets: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        page = entry.get("page") if isinstance(entry.get("page"), int) else 0
        cluster = (entry["document_id"], entry["risk_class"], page // 5)
        buckets[cluster].append(entry)

    lots: list[dict[str, Any]] = []
    counter = 0
    # Document order: TT106 (pilot) -> TT68 -> TT88 -> TT105
    order = {"thông_tư_106": 0, "thông_tư_68": 1, "thông_tư_88": 2, "thông_tư_105": 3}
    for (document_id, risk, _cluster), bucket in sorted(
        buckets.items(), key=lambda item: (order.get(item[0][0], 9), item[0][2], item[0][1])
    ):
        bucket.sort(key=lambda entry: (entry.get("page") if isinstance(entry.get("page"), int) else 0, entry["node_id"]))
        limit = MAX_NODES.get(risk, 5)
        for start in range(0, len(bucket), limit):
            chunk = bucket[start : start + limit]
            counter += 1
            lot_id = f"P69-L{counter:02d}"
            pages = sorted({entry.get("page") for entry in chunk if entry.get("page")})
            lots.append(
                {
                    "id": lot_id,
                    "lot": f"{document_id}-p{pages[0] if pages else '?'}-{risk}-"
                    f"{chunk[0]['node_id'].rsplit('_', 1)[-1]}",
                    "document_id": document_id,
                    "risk_class": risk,
                    "status": "pending",
                    "owner_ruling_ref": "",
                    "signed_by": "",
                    "signed_at": "",
                    "entries": [
                        {
                            "node_id": entry["node_id"],
                            "page": entry.get("page"),
                            "tier": entry.get("tier"),
                            "verification_status": entry.get("verification_status"),
                            "risk_class": entry.get("risk_class"),
                            "vl_source": entry.get("vl_source"),
                            "old_content_preview": entry.get("old_content"),
                            "old_content_sha256": entry.get("old_content_sha256"),
                            "new_content": entry.get("new_content"),
                            "new_content_sha256": entry.get("new_content_sha256"),
                            "repair_confidence": entry.get("repair_confidence"),
                            "repair_note": entry.get("repair_note"),
                            "expect_in_layers": entry.get("expect_in_layers"),
                        }
                        for entry in chunk
                    ],
                }
            )
    return lots


def write_registry_md(lots: list[dict[str, Any]], notes: list[dict[str, Any]]) -> Path:
    lines = [
        "# P69 — Lot registry (danh sách lô để owner ruling)",
        "",
        f"- **Sinh lúc:** {dt.datetime.now(dt.timezone.utc).isoformat()}",
        "- **Trạng thái:** mọi lô đều `pending` — owner ký bằng `status=approved` + `owner_ruling_ref`.",
        "",
        "| Lô | Văn bản | Rủi ro | Node | Trang | Cần owner đối chiếu PDF 200 DPI |",
        "|---|---|---|---|---|---|",
    ]
    for lot in lots:
        pages = sorted({entry.get("page") for entry in lot["entries"] if entry.get("page")})
        needs_pdf = "CÓ" if lot["risk_class"] in {"G2", "G3"} else "không"
        lines.append(
            f"| `{lot['id']}` | {lot['document_id']} | {lot['risk_class']} | "
            f"{len(lot['entries'])} | {', '.join(str(page) for page in pages)} | {needs_pdf} |"
        )
    lines += ["", "## Node chưa có ứng viên sửa (cần owner tự so PDF)", ""]
    for note in notes:
        lines.append(f"- `{note['node_id']}` ({note['document_id']}): {note['reason']}")
    lines.append("")
    path = PLAN_DIR / "lot_registry.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the manifest + registry")
    parser.add_argument("--out", default=str(DEFAULT_MANIFEST))
    args = parser.parse_args()

    entries, notes = build_entries()
    lots = group_lots(entries)

    candidates = sum(1 for entry in entries if entry["new_content"])
    print(f"dirty nodes: {len(entries)} | lots: {len(lots)} | candidates: {candidates} | notes: {len(notes)}")
    for lot in lots:
        print(
            f"  {lot['id']} {lot['document_id']} {lot['risk_class']} "
            f"entries={len(lot['entries'])} {lot['lot']}"
        )

    if not args.write:
        print("dry-run: use --write to create the manifest and the registry")
        return 0

    manifest = {
        "version": 1,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "note": (
            "Owner signs a lot by setting status=approved and filling owner_ruling_ref. "
            "The agent never self-approves, never edits status and never applies an unsigned lot. "
            "new_content is a proposal taken from the VL-1.8 page and must be checked against "
            "the PDF page render before signing."
        ),
        "owner_signature_fields": [
            "status=approved",
            "owner_ruling_ref=<reference>",
            "signed_by=<name>",
            "signed_at=<iso8601>",
        ],
        "lots": lots,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"manifest -> {out_path}")

    PLAN_DIR.mkdir(parents=True, exist_ok=True)
    registry_path = write_registry_md(lots, notes)
    print(f"registry -> {registry_path}")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / "p69_lot_registry.json"
    report_path.write_text(
        json.dumps(
            {"generated_at": manifest["generated_at"], "entries": entries, "notes": notes},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"report -> {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
