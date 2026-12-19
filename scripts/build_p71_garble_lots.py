"""P71.1 - build the G1 patch lots for the confirmed OCR-garble scope.

The P70.1 audit measured **3245** runtime nodes whose text differs from the
clean PaddleOCR-VL-1.8 transcription in a *confirmed* way; the 66 signed P69
lots only cover the 167 marker-set nodes, so **3078** confirmed nodes have no
lot at all.

This script turns that measured scope into **pending** lots. It never touches
the corpus, the index or an existing manifest: the owner signs a lot by
setting ``status=approved`` plus ``owner_ruling_ref`` (see
``docs/quality/p69_text_patch_manifest.json`` for the same convention).

Safety model of every generated entry:

* only ``confidence == "confirmed"`` findings are used - ``ambiguous`` and
  ``unaligned`` stay untouched (they need a stricter detector or human eyes);
* tier D (the medical point tables) and table nodes are never patched;
* the repair is **token level**: only the words the audit confirmed are
  replaced, the node keeps its own length and structure;
* three locks must hold before an entry is written:
  1. **number-lock** - every number of the node stays identical;
  2. **marker-lock** - the result carries no known mojibake marker;
  3. **provenance** - the patched text is a literal fragment of the VL-1.8
     page it comes from (case, marks and whitespace aside);
* a fourth check makes sure no confirmed finding survives the repair;
* the layer list only contains the layers whose current content is identical
  to the runtime text (the two OCR bakes differ, trap §52) - a layer with a
  different text is left alone and reported.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from audit_garble_scope import DocumentIndex, classify_node  # noqa: E402
from patch_p69_text_nodes import (  # noqa: E402
    garble_hits,
    number_multiset,
    read_layer_nodes,
    repair_candidate,
    sha256_text,
    squeeze,
    fold,
)

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = ROOT / "data" / "processed"
EVIDENCE_ROOT = ROOT / "data" / "vl18_evidence"
P69_MANIFEST = ROOT / "docs" / "quality" / "p69_text_patch_manifest.json"
AUDIT_DETAIL = ROOT / "data" / "exports" / "analysis" / "p70_garble_scope.json"

DEFAULT_MANIFEST = ROOT / "docs" / "quality" / "p71_garble_patch_manifest.json"
DEFAULT_REGISTRY = ROOT / "docs" / "quality" / "p71_lot_registry.md"
DEFAULT_REPORT = ROOT / "data" / "exports" / "analysis" / "p71_lot_registry.json"

LAYERS = ("runtime", "experiment", "clean")
MAX_LOT_SIZE = 5
EXCLUDED_TIERS = frozenset({"D"})

DOCUMENT_SLUG = {
    "thông_tư_106": "TT106",
    "thông_tư_88": "TT88",
    "thông_tư_105": "TT105",
    "thông_tư_68": "TT68",
    "hướng_dẫn_cục_quân_y": "HDCQY",
}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def configure_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is None:
        return
    try:
        reconfigure(encoding="utf-8")
    except (ValueError, OSError):
        pass


def replace_word(text: str, word: str, replacement: str) -> tuple[str, int]:
    """Replace every whole-word occurrence of ``word`` with ``replacement``.

    Surrounding punctuation stays in place, so ``"Ngui."`` becomes
    ``"Người đọc."`` and ``"-3D"`` keeps its sign.
    """
    pattern = re.compile(rf"(?<!\w){re.escape(word)}(?!\w)")
    return pattern.subn(lambda _match: replacement, text)


def confirmed_findings(record: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        finding
        for finding in record.get("findings", [])
        if finding.get("confidence") == "confirmed"
    ]


def suggestion_pairs(findings: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """The (word, suggestion) pairs the audit confirmed, in a stable order."""
    pairs: list[tuple[str, str]] = []
    for finding in findings:
        token = str(finding.get("token") or "")
        suggestion = str(finding.get("suggestion") or "")
        if token and suggestion and (token, suggestion) not in pairs:
            pairs.append((token, suggestion))
    return pairs


def vl_source_path(document_id: str, page: Any) -> str:
    return f"data/vl18_evidence/{document_id}/p{int(page):03d}.md"


def read_vl_page(document_id: str, page: Any) -> str | None:
    path = EVIDENCE_ROOT / document_id / f"p{int(page):03d}.md"
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# candidate repair
# --------------------------------------------------------------------------- #

def build_candidate(
    content: str,
    pairs: list[tuple[str, str]],
    vl_text: str,
) -> tuple[str | None, list[dict[str, str]], str]:
    """Apply the confirmed word pairs to the node text.

    Returns ``(candidate, applied_pairs, note)``; ``candidate`` is ``None``
    when a confirmed word could not be located in the node text.
    """
    candidate = content
    applied: list[dict[str, str]] = []
    for word, suggestion in pairs:
        candidate, count = replace_word(candidate, word, suggestion)
        if count:
            applied.append({"from": word, "to": suggestion, "count": str(count)})
        else:
            return None, applied, f"word not found in node: {word}"
    return candidate, applied, "audit-suggestion"


def check_candidate(
    candidate: str,
    content: str,
    vl_text: str,
    page_index: Any,
    vocabulary: set[str],
) -> str | None:
    """Return the reason the candidate is refused, or ``None`` when it is sound."""
    if candidate.strip() == content.strip():
        return "candidate equals the current text"
    if number_multiset(candidate) != number_multiset(content):
        return "number-lock would fail"
    if garble_hits(candidate):
        return "candidate still contains a mojibake marker"
    if squeeze(fold(candidate)) not in squeeze(fold(vl_text)):
        return "candidate is not literal in the VL page"
    residual = [
        finding
        for finding in classify_node(candidate, page_index, vocabulary)
        if finding.get("confidence") == "confirmed"
    ]
    if residual:
        kinds = ", ".join(sorted({str(finding.get("kind")) for finding in residual}))
        return f"confirmed findings survive the repair ({kinds})"
    return None


def repaired_pairs(old: str, candidate: str) -> list[dict[str, str]]:
    """The word pairs of a fallback repair, derived from the two texts."""
    old_words = old.split()
    new_words = candidate.split()
    pairs: list[dict[str, str]] = []
    for index in range(min(len(old_words), len(new_words))):
        if old_words[index] != new_words[index]:
            pairs.append({"from": old_words[index], "to": new_words[index], "count": "1"})
    return pairs


# --------------------------------------------------------------------------- #
# lot building
# --------------------------------------------------------------------------- #

def layer_expectations(document_id: str, node_id: str, runtime_sha: str) -> dict[str, bool]:
    """The layers whose current text is identical to the runtime text."""
    expectations: dict[str, bool] = {}
    for layer in LAYERS:
        nodes = read_layer_nodes(layer, document_id)
        node = nodes.get(node_id)
        if node is None:
            continue
        if sha256_text(str(node.get("content") or "")) == runtime_sha:
            expectations[layer] = True
    return expectations or {"runtime": True}


def build_entries(
    records: list[dict[str, Any]],
    p69_node_ids: set[str],
    allowed_tiers: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return ``(entries, skipped)`` for every confirmed record."""
    entries: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    documents: dict[str, DocumentIndex] = {}
    runtime_cache: dict[str, dict[str, dict[str, Any]]] = {}

    def sort_key(item: dict[str, Any]) -> tuple[str, int, str]:
        try:
            page_number = int(item.get("page") or 0)
        except (TypeError, ValueError):
            page_number = 0
        return (str(item["document_id"]), page_number, str(item["node_id"]))

    for record in sorted(records, key=sort_key):
        document_id = str(record["document_id"])
        node_id = str(record["node_id"])
        page = record.get("page")
        tier = str(record.get("tier") or "")
        findings = confirmed_findings(record)

        if node_id in p69_node_ids:
            skipped.append({"node_id": node_id, "document_id": document_id, "reason": "already in a P69 lot"})
            continue
        if tier in EXCLUDED_TIERS:
            skipped.append({"node_id": node_id, "document_id": document_id, "reason": "tier D (medical point table)"})
            continue
        if tier not in allowed_tiers:
            skipped.append({"node_id": node_id, "document_id": document_id, "reason": f"tier {tier or 'unknown'} not selected"})
            continue

        if document_id not in documents:
            documents[document_id] = DocumentIndex(document_id)
        if document_id not in runtime_cache:
            runtime_cache[document_id] = read_layer_nodes("runtime", document_id)
        node = runtime_cache[document_id].get(node_id)
        if node is None:
            skipped.append({"node_id": node_id, "document_id": document_id, "reason": "node missing in the runtime corpus"})
            continue
        if node.get("is_table"):
            skipped.append({"node_id": node_id, "document_id": document_id, "reason": "table node"})
            continue

        vl_text = read_vl_page(document_id, page)
        if vl_text is None:
            skipped.append({"node_id": node_id, "document_id": document_id, "reason": "no VL-1.8 page for this page number"})
            continue

        content = str(node.get("content") or "")
        page_index = documents[document_id].page(page if isinstance(page, int) else None)
        vocabulary = documents[document_id].vocabulary

        pairs = suggestion_pairs(findings)
        candidate, applied, method = build_candidate(content, pairs, vl_text)
        refusal: str | None = None
        if candidate is None:
            refusal = method
            candidate = None
        else:
            refusal = check_candidate(candidate, content, vl_text, page_index, vocabulary)
            if refusal and applied:
                # the confirmed word pairs are not enough - try the token
                # alignment of the P69 patcher as a fallback
                fallback, _confidence, _note = repair_candidate(content, vl_text)
                if fallback:
                    fallback_refusal = check_candidate(
                        fallback, content, vl_text, page_index, vocabulary
                    )
                    if fallback_refusal is None:
                        candidate = fallback
                        applied = repaired_pairs(content, fallback)
                        method = "token-alignment"
                        refusal = None
            elif refusal and not applied:
                fallback, _confidence, _note = repair_candidate(content, vl_text)
                if fallback:
                    fallback_refusal = check_candidate(
                        fallback, content, vl_text, page_index, vocabulary
                    )
                    if fallback_refusal is None:
                        candidate = fallback
                        applied = repaired_pairs(content, fallback)
                        method = "token-alignment"
                        refusal = None

        if candidate is None or refusal:
            skipped.append(
                {
                    "node_id": node_id,
                    "document_id": document_id,
                    "page": page,
                    "tier": tier,
                    "reason": refusal or "no candidate",
                }
            )
            continue

        runtime_sha = sha256_text(content)
        expectations = layer_expectations(document_id, node_id, runtime_sha)
        numbers_before = sorted(number_multiset(content))
        numbers_after = sorted(number_multiset(candidate))

        entries.append(
            {
                "node_id": node_id,
                "page": page,
                "tier": tier,
                "verification_status": "pending_signoff",
                "risk_class": "G1",
                "vl_source": vl_source_path(document_id, page),
                "old_content_preview": content[:160],
                "old_content_sha256": runtime_sha,
                "new_content": candidate,
                "new_content_sha256": sha256_text(candidate),
                "repair_confidence": 1.0 if method == "audit-suggestion" else 0.9,
                "repair_note": f"{method}: {len(applied)} word(s) replaced",
                "expect_in_layers": expectations,
                "token_diff": applied,
                "numbers_before": numbers_before,
                "numbers_after": numbers_after,
                "confidence": "confirmed",
            }
        )

    return entries, skipped


def group_lots(entries: list[dict[str, Any]], lot_size: int = MAX_LOT_SIZE) -> list[dict[str, Any]]:
    """Group the entries into per-document lots of at most ``lot_size`` nodes."""
    by_document: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        by_document[str(entry["_document_id"])].append(entry)

    lots: list[dict[str, Any]] = []
    for document_id in sorted(by_document):
        slug = DOCUMENT_SLUG.get(document_id, document_id)
        document_entries = by_document[document_id]
        for index in range(0, len(document_entries), lot_size):
            chunk = document_entries[index : index + lot_size]
            number = index // lot_size + 1
            lot_id = f"P71-G1-{slug}-{number:03d}"
            first_page = chunk[0].get("page")
            lots.append(
                {
                    "id": lot_id,
                    "lot": f"{document_id}-p{first_page}-G1-{number:03d}",
                    "document_id": document_id,
                    "risk_class": "G1",
                    "status": "pending",
                    "owner_ruling_ref": "",
                    "signed_by": "",
                    "signed_at": "",
                    "entries": [
                        {key: value for key, value in entry.items() if key != "_document_id"}
                        for entry in chunk
                    ],
                }
            )
    return lots


# --------------------------------------------------------------------------- #
# reports
# --------------------------------------------------------------------------- #

def build_markdown(
    lots: list[dict[str, Any]],
    skipped: list[dict[str, Any]],
    audit: dict[str, Any],
    p69_node_ids: set[str],
) -> str:
    """The owner-facing registry: scope, per-document table, skipped reasons."""
    confirmed = [
        record
        for record in audit.get("records", [])
        if any(finding.get("confidence") == "confirmed" for finding in record.get("findings", []))
    ]
    confirmed_ids = {str(record["node_id"]) for record in confirmed}
    skipped_reasons = Counter(item["reason"] for item in skipped)
    entries = [entry for lot in lots for entry in lot["entries"]]

    lines = [
        "# P71.1 — Lô G1 cho lỗi chữ xác nhận (chờ owner ký)",
        "",
        "> **Chưa áp gì.** Mọi lô ở đây đều `status=pending`; agent không tự ký.",
        "> Chỉ node `confidence=confirmed` của audit P70.1 mới được sinh lô;",
        "> tier D (bảng điểm) và node bảng không bao giờ được vá.",
        "",
        "## Phạm vi",
        "",
        "| Chỉ số | Giá trị |",
        "|---|---|",
        f"| Node runtime | {audit.get('runtime_nodes')} |",
        f"| Node lỗi chữ **xác nhận** | {len(confirmed)} |",
        f"| Node đã có lô P69 (marker set) | {len(confirmed_ids & p69_node_ids)} |",
        f"| Node xác nhận **ngoài** lô P69 | {len(confirmed_ids - p69_node_ids)} |",
        f"| **Node sinh lô G1** | **{len(entries)}** |",
        f"| Node bị bỏ qua (kèm lý do) | {len(skipped)} |",
        f"| Số lô | {len(lots)} |",
        "",
        "## Lý do bỏ qua",
        "",
        "| Lý do | Node |",
        "|---|---|",
    ]
    for reason, count in sorted(skipped_reasons.items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"| {reason} | {count} |")

    lines += ["", "## Lô theo văn bản", "", "| Văn bản | Lô | Node |", "|---|---|---|"]
    per_document_lots: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for lot in lots:
        per_document_lots[str(lot["document_id"])].append(lot)
    for document_id in sorted(per_document_lots):
        document_lots = per_document_lots[document_id]
        nodes = sum(len(lot["entries"]) for lot in document_lots)
        lines.append(f"| `{document_id}` | {len(document_lots)} | {nodes} |")

    lines += [
        "",
        "## Chi tiết node (theo văn bản)",
        "",
        "| Lô | node_id | trang | tier | sửa | lớp |",
        "|---|---|---|---|---|---|",
    ]
    for lot in lots:
        for entry in lot["entries"]:
            diff = "; ".join(
                f"`{item['from']}`→`{item['to']}`" for item in entry.get("token_diff", [])
            ) or "-"
            layers = ",".join(
                layer for layer, expected in entry.get("expect_in_layers", {}).items() if expected
            )
            lines.append(
                f"| `{lot['id']}` | `{entry['node_id']}` | {entry.get('page')} | {entry.get('tier')} | "
                f"{diff} | {layers} |"
            )

    lines += [
        "",
        "## Cách ký",
        "",
        "1. Owner đưa **một ruling cho một văn bản**, ví dụ: "
        "*\"ký toàn bộ lô TT106, ref P71-R01\"*.",
        "2. Agent chép **nguyên văn** ruling đó vào "
        "`docs/quality/p71_garble_patch_manifest.json`: `status=approved`, "
        "`owner_ruling_ref`, `signed_by`, `signed_at` — chỉ các lô thuộc văn bản/tier "
        "nêu trong ruling.",
        "3. Mọi lô ngoài phạm vi ruling vẫn `pending` và không thể áp "
        "(công cụ từ chối lô chưa ký).",
        "",
    ]
    return "\n".join(lines)


def build_report(
    lots: list[dict[str, Any]],
    skipped: list[dict[str, Any]],
    audit: dict[str, Any],
    p69_node_ids: set[str],
) -> dict[str, Any]:
    entries = [entry for lot in lots for entry in lot["entries"]]
    confirmed_ids = {
        str(record["node_id"])
        for record in audit.get("records", [])
        if any(finding.get("confidence") == "confirmed" for finding in record.get("findings", []))
    }
    patched_ids = {str(entry["node_id"]) for entry in entries}
    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "runtime_nodes": audit.get("runtime_nodes"),
        "confirmed_nodes": len(confirmed_ids),
        "confirmed_in_p69_manifest": len(confirmed_ids & p69_node_ids),
        "confirmed_outside_p69_manifest": len(confirmed_ids - p69_node_ids),
        "patchable_nodes": len(entries),
        "lots": len(lots),
        "lot_size": MAX_LOT_SIZE,
        "skipped_nodes": len(skipped),
        "skipped_by_reason": dict(Counter(item["reason"] for item in skipped)),
        "repair_methods": dict(
            Counter(
                entry.get("repair_note", "").split(":")[0] for entry in entries
            )
        ),
        "nodes_in_lots": sorted(patched_ids),
        "skipped": skipped,
        "lots_detail": [
            {
                "id": lot["id"],
                "document_id": lot["document_id"],
                "nodes": [entry["node_id"] for entry in lot["entries"]],
            }
            for lot in lots
        ],
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def load_audit(path: Path) -> dict[str, Any]:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    # the detail export is gitignored - rebuild it in memory when it is missing
    from audit_garble_scope import run_audit  # noqa: PLC0415

    return run_audit()


def manifest_has_signed_lots(path: Path) -> bool:
    """True when the manifest on disk already carries an owner signature."""
    if not path.is_file():
        return False
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return any(
        str(lot.get("status") or "") == "approved"
        or bool(str(lot.get("owner_ruling_ref") or "").strip())
        for lot in manifest.get("lots", [])
    )


def main(argv: list[str] | None = None) -> int:
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", default=str(AUDIT_DETAIL))
    parser.add_argument("--out-manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--out-registry", default=str(DEFAULT_REGISTRY))
    parser.add_argument("--out-report", default=str(DEFAULT_REPORT))
    parser.add_argument("--lot-size", type=int, default=MAX_LOT_SIZE)
    parser.add_argument(
        "--include-tiers",
        default="A,B,C",
        help="tiers to include (tier D is always excluded)",
    )
    args = parser.parse_args(argv)

    lot_size = max(1, min(int(args.lot_size), MAX_LOT_SIZE))
    allowed_tiers = {tier.strip().upper() for tier in args.include_tiers.split(",") if tier.strip()}
    allowed_tiers -= EXCLUDED_TIERS

    manifest_path = Path(args.out_manifest)
    if manifest_has_signed_lots(manifest_path):
        # the owner already signed lots in this file - regenerating it would
        # destroy that signature, so the builder refuses
        print(
            f"REFUSED: {manifest_path} already carries an owner signature "
            "(status=approved / owner_ruling_ref). Write the new lots to another "
            "file with --out-manifest, or let the owner decide."
        )
        return 3

    audit = load_audit(Path(args.audit))
    p69_node_ids: set[str] = set()
    if P69_MANIFEST.is_file():
        p69_manifest = json.loads(P69_MANIFEST.read_text(encoding="utf-8"))
        p69_node_ids = {
            str(entry.get("node_id"))
            for lot in p69_manifest.get("lots", [])
            for entry in lot.get("entries", [])
        }

    confirmed = [
        record
        for record in audit.get("records", [])
        if any(finding.get("confidence") == "confirmed" for finding in record.get("findings", []))
    ]

    entries, skipped = build_entries(confirmed, p69_node_ids, allowed_tiers)
    document_of = {str(record["node_id"]): str(record["document_id"]) for record in confirmed}
    for entry in entries:
        entry["_document_id"] = document_of[str(entry["node_id"])]
    lots = group_lots(entries, lot_size=lot_size)

    def display_path(path: Path) -> str:
        try:
            return str(path.relative_to(ROOT))
        except ValueError:
            return str(path)

    manifest = {
        "version": 1,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "note": (
            "P71.1 - pending lots for the confirmed OCR-garble scope measured by "
            "P70.1. The owner signs a lot by setting status=approved and filling "
            "owner_ruling_ref / signed_by / signed_at. The agent never self-approves, "
            "never applies an unsigned lot and never changes a signed expectation. "
            "Tier D (medical point tables) is excluded by design."
        ),
        "owner_signature_fields": [
            "status=approved",
            "owner_ruling_ref=<reference>",
            "signed_by=<name>",
            "signed_at=<iso8601>",
        ],
        "scope": {
            "audit": display_path(Path(args.audit)),
            "lot_size": lot_size,
            "included_tiers": sorted(allowed_tiers),
            "excluded_tiers": sorted(EXCLUDED_TIERS),
        },
        "lots": lots,
    }

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    registry_path = Path(args.out_registry)
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(build_markdown(lots, skipped, audit, p69_node_ids), encoding="utf-8")

    report_path = Path(args.out_report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report = build_report(lots, skipped, audit, p69_node_ids)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "manifest": str(manifest_path),
                "registry": str(registry_path),
                "report": str(report_path),
                "lots": len(lots),
                "patchable_nodes": report["patchable_nodes"],
                "skipped_nodes": report["skipped_nodes"],
                "skipped_by_reason": report["skipped_by_reason"],
                "repair_methods": report["repair_methods"],
            },
            ensure_ascii=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
