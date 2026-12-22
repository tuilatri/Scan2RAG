"""Rebuild the BM25 index artifact with the full LegalChunk contract.

Safety rails (P13):
  - dry-run by default; ``--apply`` is required to write
  - the current index is backed up before it is replaced
  - the report shows the owner-reviewed damage markers before/after, so a stale
    index cannot pass unnoticed
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))

from app.retrieval.bm25_searcher import LegalBM25Searcher  # noqa: E402
from audit_hybrid_retrieval import load_all_corpus_chunks  # noqa: E402

BACKUP_ROOT = ROOT / "data" / "_backup"
REPORT_PATH = ROOT / "data" / "exports" / "analysis" / "p13_bm25_rebuild.json"

# OCR damage classes the owner reviewed (P11/P12) — they must not survive.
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


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _marker_counts(chunks: list[dict]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for chunk in chunks:
        content = str(chunk.get("content", ""))
        for marker in DAMAGE_MARKERS:
            if marker in content:
                counts[marker] += 1
    return counts


def _current_chunks(index_path: Path) -> list[dict]:
    if not index_path.exists():
        return []
    payload = json.loads(index_path.read_text(encoding="utf-8"))
    chunks = payload.get("corpus_chunks")
    return chunks if isinstance(chunks, list) else []


def main() -> int:
    parser = argparse.ArgumentParser()
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="explicitly request the default dry-run mode (nothing is written)",
    )
    mode_group.add_argument(
        "--apply",
        action="store_true",
        help="write the rebuilt index (default: dry-run only)",
    )
    parser.add_argument("--backup-dir", default=str(BACKUP_ROOT / f"p13_{_stamp()}"))
    parser.add_argument("--report", default=str(REPORT_PATH))
    parser.add_argument(
        "--write-idf-snapshot",
        action="store_true",
        help=(
            "freeze IDF/avgdl of the rebuilt corpus into data/idf_snapshot.json for "
            "BM25_STABLE_IDF scoring (refresh only under a new ruling - a stale IDF "
            "is the price of retrieval stability)"
        ),
    )
    parser.add_argument("--idf-snapshot-path", default=None)
    args = parser.parse_args()

    searcher = LegalBM25Searcher()
    index_path = Path(searcher.index_path)
    chunks = load_all_corpus_chunks()
    current = _current_chunks(index_path)

    before = _marker_counts(current)
    after = _marker_counts(chunks)

    print(f"chunks: current={len(current)} rebuilt={len(chunks)}")
    print(f"index: {index_path}")
    print("owner damage markers (current index -> rebuilt chunks):")
    for marker in DAMAGE_MARKERS:
        print(f"  {marker:30s} {before[marker]:>5} -> {after[marker]:>5}")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "apply" if args.apply else "dry-run",
        "index_path": str(index_path),
        "chunks_current": len(current),
        "chunks_rebuilt": len(chunks),
        "markers_before": dict(before),
        "markers_after": dict(after),
    }

    if not args.apply:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"\ndry-run: nothing written — report: {args.report}")
        return 0

    backup_dir = Path(args.backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    if index_path.exists():
        backup = backup_dir / "bm25_index.json"
        shutil.copy2(index_path, backup)
        print(f"backup: {backup}")

    searcher.fit_from_chunks(chunks)
    searcher.save()

    if args.write_idf_snapshot:
        from app.retrieval.stable_idf import write_snapshot

        snapshot = write_snapshot(searcher._tokenized_corpus, Path(args.idf_snapshot_path) if args.idf_snapshot_path else None)
        report["idf_snapshot"] = {
            "corpus_chunks": snapshot["corpus_chunks"],
            "terms": len(snapshot["idf"]),
            "avgdl": snapshot["avgdl"],
        }
        print(
            f"idf snapshot: {snapshot['corpus_chunks']} chunks · {len(snapshot['idf'])} terms · "
            f"avgdl {snapshot['avgdl']}"
        )

    rebuilt = _current_chunks(index_path)
    report["markers_written"] = dict(_marker_counts(rebuilt))
    report["backup"] = str(backup_dir / "bm25_index.json")
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\nrebuilt: {len(rebuilt)} chunks -> {index_path}")
    print(f"report: {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
