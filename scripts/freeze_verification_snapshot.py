"""Freeze an immutable snapshot of the corpus/state under verification."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "exports" / "reverify" / "snapshot.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    processed = sorted((ROOT / "data" / "processed").glob("*.json"))
    qdrant_hashes = []
    try:
        from qdrant_client import QdrantClient

        client = QdrantClient(host="localhost", port=6333)
        offset = None
        hasher = hashlib.sha256()
        while True:
            points, offset = client.scroll(
                collection_name="vietnamese_legal_docs",
                limit=1000,
                offset=offset,
                with_payload=False,
                with_vectors=False,
            )
            for point in points:
                hasher.update(str(point.id).encode())
            if offset is None:
                break
        qdrant_hashes.append(hasher.hexdigest())
        total_points = client.get_collection("vietnamese_legal_docs").points_count
    except Exception as exc:  # keep the snapshot honest even if Qdrant is down
        qdrant_hashes.append(f"ERROR:{type(exc).__name__}")
        total_points = -1

    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        commit = "unknown"

    try:
        with urllib.request.urlopen("http://localhost:1234/v1/models", timeout=3) as r:
            models = sorted(
                str(model.get("id"))
                for model in json.loads(r.read().decode()).get("data", [])
            )
    except Exception:
        models = []

    snapshot = {
        "frozen_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "git_head": commit,
        "processed_files": [
            {"name": p.name, "sha256": _sha256(p)} for p in processed
        ],
        "qdrant": {"points": total_points, "point_id_sha256": qdrant_hashes[0]},
        "lm_studio_models": models,
        "note": "Mốc 1–11 không còn là bằng chứng cho snapshot này.",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"SNAPSHOT {OUT.relative_to(ROOT)} files={len(processed)} points={total_points}")


if __name__ == "__main__":
    main()
