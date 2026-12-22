"""READ-ONLY measurement: how much does one text repair move the retrieval?

The X2 sentence-level repair had to stop because two 35-node sub-batches each
flipped the frozen acceptance set on a *different* question (offset 70-105 broke
AC-60's citations, offset 105-140 turned AC-39's refusal marker on). The cause is
structural, not a bad patch: changing a token moves the corpus-wide BM25
statistics (IDF/DF), and RRF follows rank (KNOWN_TRAPS #97).

This script measures that fragility instead of arguing about it. Nothing on disk
is written except the report: the corpus, the BM25 index, Qdrant and the
manifest are only read.

Method
------
1. Load the BM25 index and simulate ONE node repair at a time, using the
   garbled-token -> clean-candidate pairs the audit already produced.
2. For every simulated repair, re-rank the frozen questions and count how many
   change their BM25 top-K (default 30 = the production BM25 depth before RRF).
3. Repeat with **IDF/avgdl frozen** at the accepted corpus state while document
   lengths and term frequencies still update - the intervention under test.

Speed notes: the frozen-IDF scores are precomputed once through an inverted
index, and a single-document repair only changes that one document's score, so a
trial is O(queries) instead of O(queries x corpus). The manual scorer is checked
against ``rank_bm25`` before it is trusted (``--skip-self-check`` to disable).

Usage:
    python scripts/analyze_retrieval_fragility.py
        --audit data/exports/analysis/p71_x2_scope_detail.json
        --out data/exports/analysis/retrieval_fragility.json
        [--samples 40] [--top-k 30] [--seed 20261222] [--no-frozen-idf]
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from rank_bm25 import BM25Okapi  # noqa: E402

from app.retrieval.bm25_searcher import LegalBM25Searcher  # noqa: E402

BM25_INDEX = ROOT / "data" / "bm25_index.json"
NODE_CHUNK_MAP = ROOT / "data" / "exports" / "analysis" / "p71_node_chunk_map.json"
QUESTIONS = ROOT / "scripts" / "acceptance_questions.json"
K1 = 1.5
B = 0.75


class Searcher:
    """Minimal holder: a BM25 model plus the searcher's query expansion."""

    def __init__(self, chunks: list[dict[str, Any]], tokenized: list[list[str]], model: BM25Okapi) -> None:
        self.searcher = LegalBM25Searcher()
        self.searcher.corpus_chunks = chunks
        self.searcher._tokenized_corpus = tokenized
        self.model = model

    def expand(self, query: str) -> list[str]:
        return self.searcher._expand_unaccented_query(LegalBM25Searcher.tokenize(query))


def rank_from_scores(scores: list[float], chunks: list[dict[str, Any]], top_k: int) -> list[str]:
    pairs = [(i, s) for i, s in enumerate(scores) if s > 0.0]
    pairs.sort(key=lambda item: item[1], reverse=True)
    return [str(chunks[i].get("id")) for i, _ in pairs[:top_k]]


def rank(holder: Searcher, chunks: list[dict[str, Any]], query: str, top_k: int) -> list[str]:
    tokens = holder.expand(query)
    if not tokens:
        return []
    return rank_from_scores(holder.model.get_scores(tokens), chunks, top_k)


class FrozenIdf:
    """BM25 with IDF/avgdl frozen; supports single-document updates."""

    def __init__(self, baseline_model: BM25Okapi, tokenized: list[list[str]]) -> None:
        self.idf: dict[str, float] = {
            term: max(0.0, float(value)) for term, value in baseline_model.idf.items()
        }
        self.avgdl = float(baseline_model.avgdl) or 1.0
        self.doc_len = [len(tokens) for tokens in tokenized]
        self.doc_counts: list[Counter] = [Counter(tokens) for tokens in tokenized]
        self.postings: dict[str, list[int]] = defaultdict(list)
        for index, counts in enumerate(self.doc_counts):
            for term in counts:
                self.postings[term].append(index)

    def _norm(self, index: int) -> float:
        return K1 * (1.0 - B + B * self.doc_len[index] / self.avgdl)

    def score_doc(self, index: int, terms: list[str], counts: Counter | None = None) -> float:
        doc_counts = counts if counts is not None else self.doc_counts[index]
        norm = self._norm(index)
        total = 0.0
        for term in terms:
            tf = doc_counts.get(term, 0)
            if not tf:
                continue
            idf = self.idf.get(term)
            if not idf:
                continue
            total += idf * (tf * (K1 + 1.0)) / (tf + norm)
        return total

    def scores(self, tokenized: list[list[str]], terms: list[str]) -> list[float]:
        """Full score vector through the inverted index (postings only)."""
        out = [0.0] * len(tokenized)
        for term in terms:
            idf = self.idf.get(term)
            if not idf:
                continue
            for index in self.postings.get(term, ()):
                tf = self.doc_counts[index].get(term, 0)
                if tf:
                    out[index] += idf * (tf * (K1 + 1.0)) / (tf + self._norm(index))
        return out


def self_check(holder: Searcher, tokenized: list[list[str]], queries: list[tuple[str, str]]) -> dict[str, Any]:
    """The frozen scorer must reproduce rank_bm25 before its numbers are trusted."""
    baseline = holder.model
    frozen = FrozenIdf(baseline, tokenized)
    overlap: list[float] = []
    for _qid, query in queries[:12]:
        tokens = holder.expand(query)
        if not tokens:
            continue
        ref_scores = baseline.get_scores(tokens)
        mine = frozen.scores(tokenized, tokens)
        ref = sorted((i for i, s in enumerate(ref_scores) if s > 0.0), key=lambda i: ref_scores[i], reverse=True)[:30]
        got = sorted((i for i, s in enumerate(mine) if s > 0.0), key=lambda i: mine[i], reverse=True)[:30]
        a, b = set(ref), set(got)
        overlap.append(len(a & b) / max(1, min(len(a), len(b))))
    return {
        "queries_checked": len(overlap),
        "mean_top30_overlap": round(sum(overlap) / len(overlap), 4) if overlap else None,
        "min_top30_overlap": round(min(overlap), 4) if overlap else None,
    }


def repair_tokens(tokens: list[str], findings: list[dict[str, Any]]) -> list[str] | None:
    """Apply the audit's garbled -> clean pairs to one chunk's tokens."""
    replacements: dict[str, str] = {}
    for finding in findings:
        token = str(finding.get("token") or "")
        candidates = [str(c) for c in (finding.get("candidates") or [])]
        if token and candidates:
            replacements[token.lower()] = candidates[0].lower()
    if not replacements:
        return None
    out = [replacements.get(token.lower(), token) for token in tokens]
    return out if out != tokens else None


def summarise(values: list[int]) -> dict[str, Any]:
    if not values:
        return {}
    ordered = sorted(values)
    return {
        "repairs": len(values),
        "mean_questions_touched": round(sum(values) / len(values), 3),
        "median": ordered[len(ordered) // 2],
        "p90": ordered[int(len(ordered) * 0.9) - 1] if len(ordered) > 1 else ordered[0],
        "max": ordered[-1],
        "repairs_touching_any": sum(1 for v in values if v > 0),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--samples", type=int, default=40, help="simulated node repairs")
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1,
        help=(
            "repairs applied together per trial: 1 measures single-node fragility, "
            "70/254 reproduces the batch sizes that actually flipped questions"
        ),
    )
    parser.add_argument("--top-k", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261222)
    parser.add_argument("--no-frozen-idf", action="store_true")
    parser.add_argument("--skip-self-check", action="store_true")
    args = parser.parse_args(argv)

    data = json.loads(BM25_INDEX.read_text(encoding="utf-8"))
    chunks: list[dict[str, Any]] = data["corpus_chunks"]
    tokenized: list[list[str]] = data["tokenized_corpus"]
    payload = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    items = payload["questions"] if isinstance(payload, dict) else payload
    questions = [(str(item["id"]), str(item["query"])) for item in items]

    node_map = json.loads(NODE_CHUNK_MAP.read_text(encoding="utf-8"))["map"]
    audit = json.loads(args.audit.read_text(encoding="utf-8"))
    by_id = {str(r.get("node_id")): r for r in audit.get("records") or []}
    chunk_index = {str(c.get("id")): i for i, c in enumerate(chunks)}

    started = time.time()
    holder = Searcher(chunks, tokenized, BM25Okapi(tokenized))
    baseline_scores = [holder.model.get_scores(holder.expand(query)) for _qid, query in questions]
    baseline_rank = [rank_from_scores(scores, chunks, args.top_k) for scores in baseline_scores]

    check = None if args.skip_self_check else self_check(holder, tokenized, questions)
    frozen = None if args.no_frozen_idf else FrozenIdf(holder.model, tokenized)
    frozen_terms: list[list[str]] = []
    frozen_base_scores: list[list[float]] = []
    frozen_rank: list[list[str]] = []
    if frozen is not None:
        frozen_terms = [list(dict.fromkeys(holder.expand(query))) for _qid, query in questions]
        frozen_base_scores = [frozen.scores(tokenized, terms) for terms in frozen_terms]
        frozen_rank = [
            rank_from_scores(scores, chunks, args.top_k) for scores in frozen_base_scores
        ]

    candidates: list[tuple[str, int, list[dict[str, Any]]]] = []
    for node_id, record in by_id.items():
        findings = record.get("findings") or []
        chunk_id = node_map.get(node_id)
        if not chunk_id:
            continue
        index = chunk_index.get(str(chunk_id))
        if index is None:
            continue
        repaired = repair_tokens(tokenized[index], findings)
        if repaired is None:
            continue
        candidates.append((node_id, index, findings, repaired))

    rng = random.Random(args.seed)
    if args.samples and len(candidates) > args.samples:
        candidates = rng.sample(candidates, args.samples)

    step = max(1, args.batch_size)
    groups = [candidates[i : i + step] for i in range(0, len(candidates), step)]
    rows: list[dict[str, Any]] = []
    for position, group in enumerate(groups, start=1):
        trial = [list(t) for t in tokenized]
        changed: list[int] = []
        for node_id, index, findings, repaired in group:
            trial[index] = repaired
            changed.append(index)
        trial_holder = Searcher(chunks, trial, BM25Okapi(trial))
        touched_base: list[str] = []
        top1_base = 0
        touched_frozen: list[str] = []
        top1_frozen = 0
        for q_position, (qid, _query) in enumerate(questions):
            now = rank_from_scores(trial_holder.model.get_scores(trial_holder.expand(_query)), chunks, args.top_k)
            before = baseline_rank[q_position]
            if now != before:
                touched_base.append(qid)
                top1_base += now[:1] != before[:1]
            if frozen is not None:
                # IDF/avgdl are frozen, so only the repaired documents' scores move.
                terms = frozen_terms[q_position]
                scores = list(frozen_base_scores[q_position])
                for index in changed:
                    scores[index] = frozen.score_doc(index, terms)
                now_f = rank_from_scores(scores, chunks, args.top_k)
                before_f = frozen_rank[q_position]
                if now_f != before_f:
                    touched_frozen.append(qid)
                    top1_frozen += now_f[:1] != before_f[:1]
        rows.append(
            {
                "batch": position,
                "size": len(group),
                "node_ids": [node_id for node_id, _i, _f, _r in group],
                "findings": sum(len(f) for _n, _i, f, _r in group),
                "questions_touched": len(touched_base),
                "top1_changed": top1_base,
                "touched_ids": touched_base,
                **(
                    {
                        "frozen_questions_touched": len(touched_frozen),
                        "frozen_top1_changed": top1_frozen,
                        "frozen_touched_ids": touched_frozen,
                    }
                    if frozen is not None
                    else {}
                ),
            }
        )
        if position % 5 == 0 or position == len(groups):
            print(
                f"  {position}/{len(groups)} batches of {len(group)} simulated",
                file=sys.stderr,
                flush=True,
            )

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "top_k": args.top_k,
        "corpus_chunks": len(chunks),
        "questions": len(questions),
        "simulable_repairs": len(candidates),
        "self_check_frozen_vs_rank_bm25": check,
        "current_bm25": summarise([row["questions_touched"] for row in rows]),
        "frozen_idf_bm25": (
            summarise([row["frozen_questions_touched"] for row in rows]) if frozen is not None else None
        ),
        "elapsed_seconds": round(time.time() - started, 1),
        "rows": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "simulable_repairs": report["simulable_repairs"],
                "self_check": check,
                "current_bm25": report["current_bm25"],
                "frozen_idf_bm25": report["frozen_idf_bm25"],
                "elapsed_seconds": report["elapsed_seconds"],
                "out": str(args.out),
            },
            ensure_ascii=True,
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
