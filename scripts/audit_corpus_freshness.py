"""Gate: the served corpus layers must carry the same text (P13).

`audit_index_consistency.py` only compares chunk counts, ids and required
fields — it cannot see a stale index. This gate compares the **content** of
the three corpus views:

  1. `data/processed/*.json` (the source documents)
  2. `data/bm25_index.json` (the lexical index the QA service loads)
  3. the Qdrant payloads (the dense index)

and asserts that the owner-reviewed OCR damage classes do not survive in any
of them.

Coverage: the chunk **text** and the fields every layer must agree on
(`breadcrumb`, `document_id`, `is_table`, `page_numbers`, `is_superseded`,
`is_consolidated`, `source_tier`, `verification_status`, `superseded_by`,
`effective_date`) — a tier that changed in the corpus but not in the vector
store would silently change which chunks the fidelity gate accepts.

Known limits (documented, not silently ignored):
  - the gate compares the **payload text**, not the vector itself; whether the
    embedding still matches the text is covered by the `vector-audit` gate;
  - it audits whichever store `LegalVectorStore` resolved (remote when
    reachable, local disk otherwise) — the summary reports which one
    (`qdrant_store`);
  - the 3 rule anchors are compared by `chunk_id` only, because their payload
    carries the *node* text instead of a chunk copy.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.chunking.semantic_chunker import SemanticLegalChunker  # noqa: E402
from app.retrieval.qdrant_client import LegalVectorStore  # noqa: E402

# OCR damage classes the owner reviewed (P11/P12).
DAMAGE_MARKERS = (
    "Sửa đổi, bổ sung mt s Điều ca",
    "Điều ca",
    "Si quan Quân",
    "Vit Nam",
    "Lut v quân s",
    "Lut Nghĩa vu quân s",
    "nghĩa vu quân s",
    "Súc khe",
    "Đin tim",
    "quc",
    "tù ngày",
    "qun lý",
    "hiu lc",
    "tháng11",
)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# Fields that every layer must agree on — not only the chunk text. A tier or a
# breadcrumb that changed in the corpus but not in the index silently changes
# the answers (the fidelity gate reads `source_tier` from the Qdrant payload).
COMPARED_FIELDS = (
    "content",
    "breadcrumb",
    "document_id",
    "document_name",
    "is_table",
    "page_numbers",
    "is_superseded",
    "is_consolidated",
    "source_tier",
    "verification_status",
    "superseded_by",
    "effective_date",
)

# The ingest script fills the payload from the chunk metadata and falls back to
# these defaults; the comparison must use the same defaults or a node without a
# tier would look like drift.
DEFAULT_SOURCE_TIER = "B"
DEFAULT_VERIFICATION_STATUS = "pending_signoff"


def _comparable(chunk: dict[str, Any], *, payload: bool) -> tuple[Any, ...]:
    """Normalise a chunk (or a Qdrant payload) into comparable values.

    `source_tier` / `verification_status` / `is_consolidated` live in
    `metadata` for a chunk and at the top level of a Qdrant payload (the
    ingest script copies them out of the metadata); `page_numbers` is a list
    everywhere.
    """
    metadata = chunk.get("metadata") or {}
    if payload:
        tier = chunk.get("source_tier", DEFAULT_SOURCE_TIER)
        verification = chunk.get("verification_status", DEFAULT_VERIFICATION_STATUS)
        consolidated = bool(chunk.get("is_consolidated", False))
    else:
        tier = metadata.get("source_tier", DEFAULT_SOURCE_TIER)
        verification = metadata.get("verification_status", DEFAULT_VERIFICATION_STATUS)
        consolidated = bool(metadata.get("is_consolidated", False))
    values: list[Any] = []
    for field in COMPARED_FIELDS:
        if field == "source_tier":
            values.append(tier)
        elif field == "verification_status":
            values.append(verification)
        elif field == "is_consolidated":
            values.append(consolidated)
        else:
            value = chunk.get(field)
            if isinstance(value, list):
                value = tuple(value)
            values.append(value)
    return tuple(values)


def _field_drift(
    left: dict[str, tuple[Any, ...]], right: dict[str, tuple[Any, ...]]
) -> dict[str, list[str]]:
    """Chunk ids whose compared fields differ, grouped by field name."""
    drift: dict[str, list[str]] = {}
    for chunk_id, left_values in left.items():
        right_values = right.get(chunk_id)
        if right_values is None:
            continue
        for index, field in enumerate(COMPARED_FIELDS):
            if left_values[index] != right_values[index]:
                drift.setdefault(field, []).append(chunk_id)
    return {field: sorted(ids)[:5] for field, ids in sorted(drift.items())}


def _marker_counts(chunks: list[dict[str, Any]]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for chunk in chunks:
        content = str(chunk.get("content", ""))
        for marker in DAMAGE_MARKERS:
            if marker in content:
                counts[marker] += 1
    return counts


def check_freshness(
    processed_chunks: list[dict[str, Any]],
    bm25_chunks: list[dict[str, Any]],
    qdrant_points: list[dict[str, Any]],
) -> tuple[bool, dict[str, Any]]:
    errors: list[str] = []

    processed_by_id = {str(chunk.get("id")): str(chunk.get("content", "")) for chunk in processed_chunks}
    bm25_by_id = {str(chunk.get("id")): str(chunk.get("content", "")) for chunk in bm25_chunks}

    processed_fields = {
        str(chunk.get("id")): _comparable(chunk, payload=False) for chunk in processed_chunks
    }
    bm25_fields = {
        str(chunk.get("id")): _comparable(chunk, payload=False) for chunk in bm25_chunks
    }

    # The 3 rule anchors are extra points whose payload carries the *node* text,
    # not a chunk copy — they are compared against the corpus nodes instead.
    anchor_points = [
        point for point in qdrant_points if point.get("payload", {}).get("rule_anchor")
    ]
    chunk_points = [
        point for point in qdrant_points if not point.get("payload", {}).get("rule_anchor")
    ]
    qdrant_by_id = {
        str(point.get("payload", {}).get("chunk_id")): str(point.get("payload", {}).get("content", ""))
        for point in chunk_points
        if point.get("payload", {}).get("chunk_id")
    }
    qdrant_fields = {
        str(point.get("payload", {}).get("chunk_id")): _comparable(point.get("payload", {}), payload=True)
        for point in chunk_points
        if point.get("payload", {}).get("chunk_id")
    }

    if set(processed_by_id) != set(bm25_by_id):
        errors.append("bm25_chunk_id_set_mismatch")
    if set(processed_by_id) != set(qdrant_by_id):
        errors.append("qdrant_chunk_id_set_mismatch")

    bm25_stale = sorted(
        chunk_id
        for chunk_id, content in processed_by_id.items()
        if chunk_id in bm25_by_id and _digest(content) != _digest(bm25_by_id[chunk_id])
    )
    qdrant_stale = sorted(
        chunk_id
        for chunk_id, content in processed_by_id.items()
        if chunk_id in qdrant_by_id and _digest(content) != _digest(qdrant_by_id[chunk_id])
    )
    if bm25_stale:
        errors.append(f"bm25_content_drift:{len(bm25_stale)}")
    if qdrant_stale:
        errors.append(f"qdrant_content_drift:{len(qdrant_stale)}")

    bm25_field_drift = _field_drift(processed_fields, bm25_fields)
    qdrant_field_drift = _field_drift(processed_fields, qdrant_fields)
    if bm25_field_drift:
        errors.append("bm25_field_drift:" + ",".join(sorted(bm25_field_drift)))
    if qdrant_field_drift:
        errors.append("qdrant_field_drift:" + ",".join(sorted(qdrant_field_drift)))

    anchor_stale = sorted(
        str(point.get("payload", {}).get("rule_anchor"))
        for point in anchor_points
        if point.get("payload", {}).get("chunk_id") not in processed_by_id
    )
    if anchor_stale:
        errors.append(f"anchor_chunk_id_unknown:{len(anchor_stale)}")

    processed_markers = _marker_counts(processed_chunks)
    bm25_markers = _marker_counts(bm25_chunks)
    qdrant_markers = _marker_counts(
        [{"content": point.get("payload", {}).get("content", "")} for point in qdrant_points]
    )
    for marker in DAMAGE_MARKERS:
        if processed_markers[marker] or bm25_markers[marker] or qdrant_markers[marker]:
            errors.append(f"damage_marker_present:{marker}")

    summary = {
        "processed_chunks": len(processed_by_id),
        "bm25_chunks": len(bm25_by_id),
        "qdrant_points": len(qdrant_points),
        "qdrant_chunk_ids": len(qdrant_by_id),
        "rule_anchors": len(anchor_points),
        "bm25_stale_chunks": len(bm25_stale),
        "qdrant_stale_chunks": len(qdrant_stale),
        "bm25_stale_sample": bm25_stale[:5],
        "qdrant_stale_sample": qdrant_stale[:5],
        "bm25_field_drift": bm25_field_drift,
        "qdrant_field_drift": qdrant_field_drift,
        "compared_fields": list(COMPARED_FIELDS),
        "anchor_chunk_id_unknown": len(anchor_stale),
        "damage_markers": {
            marker: {
                "processed": processed_markers[marker],
                "bm25": bm25_markers[marker],
                "qdrant": qdrant_markers[marker],
            }
            for marker in DAMAGE_MARKERS
        },
        "errors": errors,
    }
    return not errors, summary


def main() -> int:
    chunker = SemanticLegalChunker()
    chunks: list[dict[str, Any]] = []
    for file_path in sorted(ROOT.glob("data/processed/*.json")):
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        chunks.extend(
            chunk.model_dump() if hasattr(chunk, "model_dump") else chunk
            for chunk in chunker.chunk_document(payload)
        )

    bm_path = ROOT / "data/bm25_index.json"
    if not bm_path.exists():
        print(json.dumps({"errors": ["bm25_index_missing"]}, ensure_ascii=True))
        print("CORPUS FRESHNESS FAIL")
        return 1
    bm_data = json.loads(bm_path.read_text(encoding="utf-8"))
    bm25_chunks = [
        chunk.model_dump() if hasattr(chunk, "model_dump") else chunk
        for chunk in bm_data.get("corpus_chunks", [])
    ]

    store = LegalVectorStore()
    raw_points, _ = store.client.scroll(
        collection_name=store.collection_name, limit=20000, with_payload=True
    )
    points = [{"id": point.id, "payload": point.payload} for point in raw_points]

    ok, summary = check_freshness(chunks, bm25_chunks, points)
    # Which store was actually audited — the app prefers a reachable remote
    # Qdrant and falls back to the local disk store, so a green gate that
    # audited a different store than the app serves would be a false green.
    summary["qdrant_store"] = "local-disk (DEGRADED)" if store.degraded_mode else "remote"
    print(json.dumps(summary, ensure_ascii=True))
    print("CORPUS FRESHNESS PASS" if ok else "CORPUS FRESHNESS FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
