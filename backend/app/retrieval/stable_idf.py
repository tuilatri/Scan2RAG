"""Frozen-IDF BM25 scoring (opt-in, off by default).

Why this exists: repairing corpus text moves the corpus-wide BM25 statistics
(document frequency and therefore IDF), and RRF follows rank - so a text repair
silently re-orders retrieval for questions it has nothing to do with
(KNOWN_TRAPS #97). That is what stopped the X2 sentence-level repair: two 35-node
sub-batches each flipped the frozen acceptance set on a different question.

``scripts/analyze_retrieval_fragility.py`` measured it (read-only): 40 simulated
single-node repairs move 0.40 questions on average and four batches of 35 repairs
move 15.25 questions on average; with IDF/avgdl frozen at the accepted corpus
state - document lengths and term frequencies still updating - both drop to 0.00.

The frozen state is a small artifact (2977 terms, ~60 KB) written by
``scripts/rebuild_bm25_index.py --write-idf-snapshot`` and refreshed only under a
new ruling, because a stale IDF is the price of stability.

Scoring reproduces ``rank_bm25.BM25Okapi`` (k1=1.5, b=0.75) with non-negative IDF;
``backend/tests/test_stable_idf.py`` pins that agreement.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from app.core.paths import ROOT

K1 = 1.5
B = 0.75
SNAPSHOT_RELPATH = Path("data") / "idf_snapshot.json"


def snapshot_path() -> Path:
    return ROOT / SNAPSHOT_RELPATH


def load_snapshot(path: Path | None = None) -> dict[str, Any] | None:
    """Read the frozen snapshot, or ``None`` when it does not exist yet."""
    target = path or snapshot_path()
    if not target.is_file():
        return None
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    idf = payload.get("idf")
    avgdl = payload.get("avgdl")
    if not isinstance(idf, dict) or not isinstance(avgdl, (int, float)):
        return None
    return {"idf": {str(k): float(v) for k, v in idf.items()}, "avgdl": float(avgdl)}


def write_snapshot(tokenized: list[list[str]], path: Path | None = None) -> dict[str, Any]:
    """Freeze IDF/avgdl of the current corpus (callers decide when is acceptable)."""
    from rank_bm25 import BM25Okapi

    model = BM25Okapi(tokenized)
    payload = {
        "version": 1,
        "corpus_chunks": len(tokenized),
        "avgdl": round(float(model.avgdl), 6),
        "k1": K1,
        "b": B,
        "idf": {str(term): round(float(value), 6) for term, value in model.idf.items()},
    }
    target = path or snapshot_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


class FrozenIdfIndex:
    """BM25 with IDF/avgdl frozen; term frequencies and lengths stay live."""

    def __init__(self, idf: dict[str, float], avgdl: float, tokenized: list[list[str]]) -> None:
        self.idf = {term: max(0.0, float(value)) for term, value in idf.items()}
        self.avgdl = float(avgdl) or 1.0
        self.doc_len = [len(tokens) for tokens in tokenized]
        self.doc_counts = [Counter(tokens) for tokens in tokenized]
        self.postings: dict[str, list[int]] = defaultdict(list)
        for index, counts in enumerate(self.doc_counts):
            for term in counts:
                self.postings[term].append(index)

    @classmethod
    def from_snapshot(cls, snapshot: dict[str, Any], tokenized: list[list[str]]) -> FrozenIdfIndex:
        return cls(snapshot["idf"], snapshot["avgdl"], tokenized)

    def _norm(self, index: int) -> float:
        return K1 * (1.0 - B + B * self.doc_len[index] / self.avgdl)

    def score_doc(self, index: int, terms: list[str]) -> float:
        counts = self.doc_counts[index]
        norm = self._norm(index)
        total = 0.0
        for term in terms:
            tf = counts.get(term, 0)
            if not tf:
                continue
            idf = self.idf.get(term)
            if not idf:
                continue
            total += idf * (tf * (K1 + 1.0)) / (tf + norm)
        return total

    def get_scores(self, tokens: list[str]) -> list[float]:
        terms = [t for t in dict.fromkeys(tokens)]
        out = [0.0] * len(self.doc_counts)
        for term in terms:
            idf = self.idf.get(term)
            if not idf:
                continue
            for index in self.postings.get(term, ()):
                tf = self.doc_counts[index].get(term, 0)
                if tf:
                    out[index] += idf * (tf * (K1 + 1.0)) / (tf + self._norm(index))
        return out

    def rescore_doc(self, scores: list[float], index: int, terms: list[str]) -> list[float]:
        """Copy of ``scores`` with one repaired document's score replaced."""
        out = list(scores)
        out[index] = self.score_doc(index, terms)
        return out


__all__ = [
    "B",
    "K1",
    "FrozenIdfIndex",
    "load_snapshot",
    "snapshot_path",
    "write_snapshot",
]
