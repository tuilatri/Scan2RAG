"""Absolute, repo-root-relative paths for runtime data artifacts.

Using these constants keeps behaviour identical whether the process starts
from the repo root, from backend/, or from any other working directory.
"""

import os
from pathlib import Path


def _resolve_root() -> Path:
    """Resolve the repo root for both host runs and the `/app` Docker image."""
    candidates = [
        os.getenv("SCAN2RAG_ROOT"),
        Path(__file__).resolve().parents[3],
        Path("/app"),
    ]
    for candidate in candidates:
        if candidate and (Path(candidate) / "data").exists():
            return Path(candidate)
    return Path(__file__).resolve().parents[3]


ROOT = _resolve_root()
DATA_DIR = ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"
BM25_INDEX = DATA_DIR / "bm25_index.json"
QDRANT_DB = DATA_DIR / "qdrant_db"
ENV_FILE = ROOT / ".env"
