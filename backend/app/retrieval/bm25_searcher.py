"""Sparse BM25 Searcher for Vietnamese Legal & Medical Corpus.

Features:
1. Legal & Medical Tokenizer: Preserves law articles ('điều 12', 'khoản 1'), medical vision metrics ('10/10', '-3d', '+2d'), and punctuation.
2. In-memory & serialized BM25 index over all semantic chunks.
3. Fast keyword scoring (<15ms).
"""

import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

from rank_bm25 import BM25Okapi

from app.core.paths import BM25_INDEX
from app.retrieval.stable_idf import FrozenIdfIndex, load_snapshot


def stable_idf_enabled() -> bool:
    """Opt-in frozen-IDF scoring (off by default - see KNOWN_TRAPS #97)."""
    return os.getenv("BM25_STABLE_IDF", "").strip().lower() in {"1", "true", "yes", "on"}


class LegalBM25Searcher:
    """Sparse keyword searcher leveraging BM25Okapi tailored for Vietnamese legal text."""

    # Regex token pattern:
    # 1. Negative/Positive optical metrics: -3d, -4.5d, +2d
    # 2. Fractions/Visual acuity: 10/10, 1/10
    # 3. Article/Clause identifiers: điều 12, khoản 2, điểm a
    # 4. Standard Vietnamese word tokens (lowercase alphanumeric)
    TOKEN_PATTERN = re.compile(
        r"(?:[-+]\d+(?:[.,]\d+)?\s*[dD]|"  # Diopter: -3d, +2.5D
        r"\b\d+/\d+\b|"                      # Acuity: 10/10
        r"\b\d+[a-zA-Z]?\b|"                # Sub-clauses: 1a, 2b, 12
        r"\w+)",                            # Standard words
        re.UNICODE
    )

    _shared_loaded: dict[tuple[str, int, int], tuple[list[dict[str, Any]], list[list[str]], BM25Okapi]] = {}

    def __init__(self, index_path: str | Path = BM25_INDEX):
        self.index_path = Path(index_path)
        self.bm25: BM25Okapi | None = None
        self.corpus_chunks: list[dict[str, Any]] = []
        self._tokenized_corpus: list[list[str]] = []
        self._folded_vocab: dict[str, list[str]] | None = None
        #: Frozen-IDF scorer when ``BM25_STABLE_IDF`` is on and a snapshot exists.
        self.frozen_idf: FrozenIdfIndex | None = None

    @classmethod
    def tokenize(cls, text: str) -> list[str]:
        """Normalize Unicode NFC, lowercase, and tokenize preserving legal/medical patterns."""
        if not text:
            return []
        norm_text = unicodedata.normalize("NFC", text).lower()
        # Normalize '- 3d' to '-3d'
        norm_text = re.sub(r"([-+])\s+(\d)", r"\1\2", norm_text)
        return cls.TOKEN_PATTERN.findall(norm_text)

    @staticmethod
    def _fold_token(token: str) -> str:
        decomposed = unicodedata.normalize("NFD", token.replace("đ", "d"))
        return "".join(
            ch for ch in decomposed if unicodedata.category(ch) != "Mn"
        )

    def _expand_unaccented_query(self, tokens: list[str]) -> list[str]:
        """Expand an unaccented query with accented vocab equivalents (P59).

        Accented queries keep the exact historical behaviour (acceptance
        pools unchanged); only a query carrying no diacritics at all (e.g.
        "can thi -4,5 do") is expanded through the folded->original vocab
        map so BM25 can still reach accented corpus tokens.
        """
        if any(self._fold_token(t) != t for t in tokens):
            return tokens
        if self._folded_vocab is None:
            vocab: dict[str, list[str]] = {}
            for doc_tokens in self._tokenized_corpus:
                for tok in doc_tokens:
                    folded = self._fold_token(tok)
                    if folded != tok:
                        vocab.setdefault(folded, [])
                        if tok not in vocab[folded]:
                            vocab[folded].append(tok)
            self._folded_vocab = vocab
        expanded = list(tokens)
        present = set(tokens)
        for tok in tokens:
            for original in self._folded_vocab.get(tok, []):
                if original not in present:
                    expanded.append(original)
                    present.add(original)
        return expanded

    def fit_from_chunks(self, chunks: list[dict[str, Any]]) -> None:
        """Build BM25 index from a list of semantic chunks."""
        self.corpus_chunks = chunks
        self._folded_vocab = None
        tokenized_corpus = []
        for c in chunks:
            # Combine breadcrumb, title, and content for rich keyword matching
            full_text = f"{c.get('breadcrumb', '')} {c.get('title', '')} {c.get('content', '')}"
            tokenized_corpus.append(self.tokenize(full_text))

        self._tokenized_corpus = tokenized_corpus
        self.bm25 = BM25Okapi(tokenized_corpus)
        self.frozen_idf = self._build_frozen_idf(tokenized_corpus)

    def _build_frozen_idf(self, tokenized_corpus: list[list[str]]) -> FrozenIdfIndex | None:
        """Frozen-IDF scorer for the live corpus, or ``None`` when opted out.

        The snapshot supplies IDF/avgdl from the accepted corpus; term frequencies
        and document lengths come from the corpus as it is now, which is exactly
        the intervention under test.
        """
        if not stable_idf_enabled() or not tokenized_corpus:
            return None
        snapshot = load_snapshot()
        if snapshot is None:
            return None
        return FrozenIdfIndex.from_snapshot(snapshot, tokenized_corpus)

    def save(self, path: str = None) -> None:
        """Persist BM25 index atomically with fsync and 0600 permissions."""
        save_path = Path(path) if path else self.index_path
        save_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=save_path.parent,
                prefix=f".{save_path.stem}_",
                suffix=".tmp",
                delete=False,
            ) as tmp_f:
                tmp_path = Path(tmp_f.name)
                json.dump(
                    {"corpus_chunks": self.corpus_chunks, "tokenized_corpus": self._tokenized_corpus},
                    tmp_f,
                    ensure_ascii=False,
                )
                tmp_f.flush()
                os.fsync(tmp_f.fileno())
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, save_path)
        except Exception:
            if tmp_path and tmp_path.exists():
                tmp_path.unlink()
            raise

    def load(self, path: str = None) -> bool:
        """Load BM25 index from safe JSON on disk if exists (shared process-wide per path)."""
        self._folded_vocab = None
        load_path = Path(path) if path else self.index_path
        if not load_path.exists():
            return False
        cache_key = (str(load_path.resolve()), load_path.stat().st_mtime_ns, load_path.stat().st_size)
        cached = LegalBM25Searcher._shared_loaded.get(cache_key)
        if cached is not None:
            self.corpus_chunks, self._tokenized_corpus, self.bm25 = cached
            self.frozen_idf = self._build_frozen_idf(self._tokenized_corpus)
            return True
        try:
            with open(load_path, encoding="utf-8") as f:
                data = json.load(f)
            self.corpus_chunks = data["corpus_chunks"]
            self._tokenized_corpus = data["tokenized_corpus"]
            if not self.corpus_chunks or not self._tokenized_corpus:
                return False
            self.bm25 = BM25Okapi(self._tokenized_corpus)
            self.frozen_idf = self._build_frozen_idf(self._tokenized_corpus)
            LegalBM25Searcher._shared_loaded[cache_key] = (
                self.corpus_chunks, self._tokenized_corpus, self.bm25,
            )
            return True
        except Exception:
            self.corpus_chunks = []
            self._tokenized_corpus = []
            self.bm25 = None
            self.frozen_idf = None
            return False

    def search(self, query: str, top_k: int = 20) -> list[tuple[dict[str, Any], float]]:
        """Search top_k chunks matching query with BM25 score.

        Returns:
            List of (chunk_dict, bm25_score) tuples, sorted descending.
        """
        if not self.bm25 or not self.corpus_chunks:
            return []

        tokens = self._expand_unaccented_query(self.tokenize(query))
        if not tokens:
            return []

        # Frozen-IDF mode keeps document lengths/term frequencies live but pins
        # IDF/avgdl to the accepted corpus, so repairing text no longer drags the
        # ranking of unrelated questions with it (KNOWN_TRAPS #97).
        scores = (
            self.frozen_idf.get_scores(tokens)
            if self.frozen_idf is not None
            else self.bm25.get_scores(tokens)
        )
        # Pair with indices
        scored_pairs = [(i, score) for i, score in enumerate(scores) if score > 0.0]
        # Sort descending
        scored_pairs.sort(key=lambda x: x[1], reverse=True)

        results = []
        for idx, score in scored_pairs[:top_k]:
            results.append((self.corpus_chunks[idx], float(score)))
        return results
