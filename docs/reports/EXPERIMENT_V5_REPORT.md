# Experiment v5 Report — Parity + Citation Evidence Selector

**Generated:** 2026-12-05
**Branch:** `fix/experiment-v4-parity`
**Plan:** `drafts/plans/120526_05_draft`
**Scope:** `data_experiments/qwen3.5-2b/` + additive code in `backend/app/grounding/answer_evidence_selector.py`

## Objective

Test whether corpus/index parity and an additive citation-evidence selector move
grounded acceptance above experiment v4, before any fine-tuning decision.

## What changed

| Layer | Change | Gate |
|---|---|---|
| Corpus/index | Re-normalized experiment corpus; rebuilt BM25 and Qdrant; re-upserted 3 critical rule anchors | `INDEX CONSISTENCY PASS` |
| QA retrieval | Added pure document/page guard before rerank in `answer_query` and `stream_answer_query` | `ruff + pytest green` |
| QA citations | Added pure cited-evidence selector with VBHN/TT alias folding | `ruff + pytest green` |
| Canonical | Ran honest coverage + canonical audit; no OCR fact promoted | `RESULT: PASS` |

No answer keys, expectations, thresholds, or original `data/` changed.

## Measured result — v5 local acceptance 3×2

| Model | Runs | answer_hit | semantic_hit | citation_doc_hit | citation_page_hit |
|---|---|---:|---:|---:|---:|
| qwen3.5-2b | 3 | 45 / 45 / 45 (median 45) | 21 / 21 / 21 (median 21) | 34 / 34 / 34 (median 34) | 15 / 15 / 15 (median 15) |
| qwen2.5-1.5b | 3 | 45 / 45 / 45 (median 45) | 21 / 21 / 21 (median 21) | 34 / 34 / 34 (median 34) | 15 / 15 / 15 (median 15) |
| baseline `v0.6.2` | 1 | 47 | 27 | 42 | 21 |

Artifact:

- `data_experiments/qwen3.5-2b/data/exports/acceptance_variance_summary_v5.json`

## Failure sets are identical across models

All six v5 runs have the same failing IDs:

```text
answer_hit fails:
AC-03, AC-04, AC-05, AC-13, AC-17, AC-20, AC-32, AC-35, AC-44, AC-52

citation_page_hit fails:
AC-02, AC-03, AC-04, AC-05, AC-12, AC-15, AC-16,
AC-17, AC-18, AC-19, AC-20, AC-35

semantic_hit fails:
AC-01, AC-02, AC-12, AC-15, AC-16, AC-40
```

Model swap is therefore **not** the differentiating variable.

## What improved

Not a metric-level improvement. Specific behavioral evidence:

- `AC-52` now cites `Hướng dẫn Cục quân y p1`, which is the expected critical rule page.
- Citation selection now honors VBHN/TT aliases in tests, which fixes a class of citation-mapping failures even though this run's still-failing ACs are dominated by wrong document/page answers.

## Root cause after v5

The remaining gap to `v0.6.2` is still concentrated in:

1. **Answer text choosing the wrong document/page**
   - AC-12: retrieval had TT88 p29, model answered TT105 p23 with score `3` instead of `5`.
   - AC-20: model answered TT88 p74 instead of TT105 p23.
   - AC-35: model answered TT88 p30 instead of TT105 p23 / TT88 p29.
2. **Canonical authority coverage**
   - 54/111 experiment tables still have no canonical fact rows.
   - OCR facts stay `needs_human=true` and non-authoritative.
3. **Dataset wording/expectation coupling**
   - Several queries and expectations contain the same recurring OCR mojibake (`thềE`, `viềE thềE`, `sềE`).
   - This makes some answer tokens exact-match fragile even when the semantic answer is correct.

## Decision

```text
DO NOT fine-tune qwen2.5-1.5b or qwen3.5-2b after v5.
```

Fine-tuning would target the wrong layer. The next high-value work is deterministic
document/page evidence selection and owner-reviewed canonical coverage, not model
capacity.

## Gate evidence

- Backend: `ruff check app/` PASS; `pytest tests/ -q` PASS.
- Experiment: `audit_index_consistency.py` PASS.
- Canonical: `audit_canonical_facts.py` PASS.
- Dataset: `--verify-dataset` reports 54/55, with the pre-existing `AC-14` dataset token issue.
</content>
</invoke>