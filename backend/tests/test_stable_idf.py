"""Frozen-IDF BM25 (opt-in) - it must not change behaviour unless asked for.

``BM25_STABLE_IDF`` pins IDF/avgdl to an accepted corpus while document lengths
and term frequencies stay live. The point is that repairing corpus text stops
dragging the ranking of unrelated questions with it (KNOWN_TRAPS #97); the risk is
that the flag leaks into the default path, so both halves are pinned here.
"""
from __future__ import annotations

import json

import pytest
from rank_bm25 import BM25Okapi

from app.retrieval import bm25_searcher as module
from app.retrieval import stable_idf
from app.retrieval.stable_idf import FrozenIdfIndex, load_snapshot, write_snapshot

CHUNKS = [
    {"id": "c1", "content": "Thông tư 105 quy định tiêu chuẩn sức khỏe", "breadcrumb": "TT105"},
    {"id": "c2", "content": "Thông tư 88 quy định phân loại sức khỏe", "breadcrumb": "TT88"},
    {"id": "c3", "content": "huyết áp tâm thu và tâm trương", "breadcrumb": "HDCQY"},
]


def _searcher(monkeypatch, *, enabled: bool, snapshot=None):
    monkeypatch.setenv("BM25_STABLE_IDF", "1" if enabled else "0")
    if snapshot is not None:
        monkeypatch.setattr(module, "load_snapshot", lambda *a, **k: snapshot)
    else:
        monkeypatch.setattr(module, "load_snapshot", lambda *a, **k: None)
    searcher = module.LegalBM25Searcher()
    searcher.fit_from_chunks(CHUNKS)
    return searcher


SNAPSHOT = {"idf": {"thông": 2.0, "tư": 1.0, "quy": 1.5, "định": 1.0, "sức": 1.2, "khỏe": 1.1}, "avgdl": 6.0}


def test_default_path_is_unchanged_when_the_flag_is_off(monkeypatch):
    searcher = _searcher(monkeypatch, enabled=False, snapshot=SNAPSHOT)
    assert searcher.frozen_idf is None
    results = searcher.search("tiêu chuẩn sức khỏe", top_k=3)
    expected = BM25Okapi(searcher._tokenized_corpus).get_scores(
        searcher._expand_unaccented_query(module.LegalBM25Searcher.tokenize("tiêu chuẩn sức khỏe"))
    )
    scored = {chunk["id"]: score for chunk, score in results}
    for chunk_id, score in scored.items():
        index = next(i for i, c in enumerate(searcher.corpus_chunks) if c["id"] == chunk_id)
        assert score == pytest.approx(float(expected[index]), rel=1e-9)


def test_flag_builds_the_frozen_index_from_the_snapshot(monkeypatch):
    searcher = _searcher(monkeypatch, enabled=True, snapshot=SNAPSHOT)
    assert searcher.frozen_idf is not None
    results = searcher.search("tiêu chuẩn sức khỏe", top_k=3)
    assert results, "the frozen path must still return results"
    ids = [chunk["id"] for chunk, _score in results]
    assert "c1" in ids


def test_missing_snapshot_falls_back_to_the_live_model(monkeypatch):
    searcher = _searcher(monkeypatch, enabled=True, snapshot=None)
    assert searcher.frozen_idf is None
    assert searcher.search("sức khỏe", top_k=2)


def test_repair_changes_only_the_repaired_document(monkeypatch):
    searcher = _searcher(monkeypatch, enabled=True, snapshot=SNAPSHOT)
    frozen = searcher.frozen_idf
    terms = ["thông", "tư", "quy", "định"]
    before = frozen.get_scores(terms)
    tokenized = [list(tokens) for tokens in searcher._tokenized_corpus]
    tokenized[0] = ["huyết", "áp", "tâm", "thu"]
    rebuilt = FrozenIdfIndex.from_snapshot(SNAPSHOT, tokenized)
    after = rebuilt.get_scores(terms)
    assert after[0] == 0.0 or before[0] != after[0]
    for index in (1, 2):
        assert after[index] == pytest.approx(before[index], rel=1e-12)
    rescored = frozen.rescore_doc(before, 0, terms)
    assert rescored[0] == pytest.approx(frozen.score_doc(0, terms), rel=1e-12)
    assert rescored[1] == before[1]


def test_snapshot_roundtrip(tmp_path):
    target = tmp_path / "idf.json"
    tokenized = [module.LegalBM25Searcher.tokenize(c["content"]) for c in CHUNKS]
    payload = write_snapshot(tokenized, target)
    assert payload["corpus_chunks"] == len(CHUNKS)
    assert target.is_file()
    loaded = load_snapshot(target)
    assert loaded is not None
    assert loaded["avgdl"] == pytest.approx(payload["avgdl"])
    assert set(loaded["idf"]) == set(payload["idf"])


def test_load_snapshot_rejects_a_malformed_file(tmp_path):
    target = tmp_path / "bad.json"
    target.write_text(json.dumps({"idf": [], "avgdl": "x"}), encoding="utf-8")
    assert load_snapshot(target) is None
    assert load_snapshot(tmp_path / "missing.json") is None


def test_frozen_scores_agree_with_rank_bm25_when_idf_is_the_live_one():
    """The hand-rolled scorer reproduces BM25Okapi given the same IDF."""
    tokenized = [module.LegalBM25Searcher.tokenize(c["content"]) for c in CHUNKS]
    model = BM25Okapi(tokenized)
    snapshot = {
        "idf": {term: float(value) for term, value in model.idf.items()},
        "avgdl": float(model.avgdl),
    }
    frozen = FrozenIdfIndex.from_snapshot(snapshot, tokenized)
    terms = module.LegalBM25Searcher.tokenize("sức khỏe thông tư")
    live = [float(s) for s in model.get_scores(terms)]
    mine = frozen.get_scores(terms)
    for index, (a, b) in enumerate(zip(live, mine)):
        assert a == pytest.approx(b, abs=1e-9), index


def test_snapshot_module_exposes_the_documented_helpers():
    assert stable_idf.K1 == 1.5
    assert stable_idf.B == 0.75
    assert stable_idf.SNAPSHOT_RELPATH.as_posix() == "data/idf_snapshot.json"
