"""Shared test environment: keep the local dev API usable without a real key."""

import hashlib
import os
from pathlib import Path

import pytest

os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("ALLOW_UNAUTHENTICATED_DEV", "true")

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNTIME_PROCESSED = REPO_ROOT / "data" / "processed"
RUNTIME_CANONICAL = REPO_ROOT / "data" / "canonical"
RUNTIME_BM25 = REPO_ROOT / "data" / "bm25_index.json"


def _corpus_snapshot() -> dict[str, str]:
    """SHA256 of every runtime artifact a test could silently rewrite.

    The processed corpus, the canonical fact store and the BM25 index are all
    gitignored runtime state: a test that mutates one of them makes every
    later acceptance measurement non-reproducible. The Qdrant sqlite store is
    deliberately **not** hashed — opening the local store rewrites its pages
    even without a logical change, so its file hash is not a mutation signal
    (the payload content is checked by the `corpus-freshness` gate instead).
    """
    snapshot: dict[str, str] = {}
    if RUNTIME_PROCESSED.is_dir():
        for path in sorted(RUNTIME_PROCESSED.glob("*.json")):
            snapshot[f"processed/{path.name}"] = hashlib.sha256(path.read_bytes()).hexdigest()
    if RUNTIME_CANONICAL.is_dir():
        for path in sorted(RUNTIME_CANONICAL.glob("*.json")):
            snapshot[f"canonical/{path.name}"] = hashlib.sha256(path.read_bytes()).hexdigest()
    if RUNTIME_BM25.is_file():
        snapshot["bm25_index.json"] = hashlib.sha256(RUNTIME_BM25.read_bytes()).hexdigest()
    return snapshot


@pytest.fixture(scope="session", autouse=True)
def runtime_corpus_must_stay_immutable():
    """Fail the session when a test writes into the runtime corpus (P13).

    Tests must copy corpus documents into `tmp_path` and monkeypatch
    `PROCESSED_DIR`; a test that mutates `data/processed/` makes every later
    acceptance measurement non-reproducible.
    """
    before = _corpus_snapshot()
    yield
    after = _corpus_snapshot()
    changed = sorted(
        name for name in set(before) | set(after) if before.get(name) != after.get(name)
    )
    if changed:
        pytest.fail(f"tests mutated the runtime corpus: {changed}")
