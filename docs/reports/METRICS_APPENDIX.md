# Scan2RAG — Metrics Appendix with Narrative Interpretation

**Report date:** 2026-12-02  
**Source discipline:** every number below is copied from `docs/ai-context/ACCEPTANCE_TIMELINE.md` or measured reports under `data/exports/`. Raw reports are gitignored but referenced for verification.

This appendix exists because numbers alone can lie. The narrative explains what each metric does and does not mean.

---

## 1. How to read the metrics

### `answer_hit`

Measures whether the expected token or substring appears.

Weakness:
- it can pass simply because a number like `4` appears in a document reference or unrelated range.
- it does not prove semantic correctness.

### `semantic_hit`

Measures whether the expected conclusion or equivalent phrasing appears.

Why it matters:
- this metric exposed that `answer_hit` was inflated.
- it did not loosen expectations; it added a stricter measure.

### `citation_doc_hit`

Measures whether the expected legal document was cited.

Weakness:
- an answer can be correct and still cite a nearby superseded or informational document.

### `citation_page_hit`

Measures whether the expected page was cited.

Why it matters:
- legal users need exact page provenance.
- wrong pages are frequently more dangerous than wrong tokens.

### Plain-text violations

Measures Markdown/placeholder leakage.

Why it matters:
- output style failures break trust even when the content is correct.

---

## 2. Dataset-size caution

Question count changed over time.

| Stage | Questions |
|---|---:|
| Baseline | 50 |
| Truth/graph expansion | 52 |
| v0.6.x final | 55 |

Therefore:
- do not compare 42/50 directly to 47/55 without converting to percentage or dataset normalization.
- the report keeps absolute counts because the questions themselves also became harder.

---

## 3. Early measured evolution

### Mốc 1

- Local answer: 42/50
- Cloud answer: 42/50
- Citation doc: 39/45
- Citation page: 17/22
- LangGraph verification: 1/5

Interpretation:
- retrieval existed,
- citation and verification did not.

### Mốc 2

- Local answer: 43/50
- Cloud answer: 45/50
- Citation doc: 44/45
- Citation page: 19/22
- LangGraph: 4/5

Interpretation:
- gain came from grading correctness, not model improvement.

### Mốc 3

- Local answer: 47/50
- Cloud answer: 47/50
- Citation page: 22/22
- LangGraph: 5/5

Interpretation:
- evidence quality improved answer quality.

### Mốc 4

Selective verification only, not full run.
Result showed TT105→TT106 version metadata could be surfaced correctly.

### Mốc 5

- Local answer: 44/50
- Cloud answer: 47/50
- Citation page: 22/22

Interpretation:
- drop from Mốc 3 was model variance, not code regression.

### Mốc 6

- Dataset: 52
- Local answer: 47/52
- Cloud answer: 45/52
- Citation doc: 46/47
- Citation page: 24/24
- LangGraph: 5/5

Interpretation:
- adding language model graph and decision chain did not break page citations.

---

## 4. Phase A baseline

### Mốc 7

- Local answer: 48/52
- Cloud answer: 46/52
- Citation doc: 46/47
- Citation page: 24/24
- LangGraph: 5/5

Interpretation:
- this was the first reproducible full baseline.

---

## 5. Honest evaluation turning point

### Mốc 8

Valid runs:
- Local answer mean 45.3 (range 45–46)
- Cloud answer mean 46.7 (range 46–47)
- Local semantic ~10/24
- Cloud semantic ~9–10/24
- Citation doc 46/47
- Citation page 24/24
- LangGraph 5/5

Interpretation:
- `answer_hit` was high relative to `semantic_hit`.
- this triggered semantic evaluation redesign.

---

## 6. Semantic improvement trajectory

### Phase F Gap 1

- semantic: 10/24 → 19/24

Interpretation:
- many failures came from bad expected values and missing equivalent phrasings.

### Phase F Gap 2

- semantic: 19/24
- injection regressions reverted

Interpretation:
- more context was not better.

### Phase F Gap 3

- subset 24 ×3: answer 24/24, semantic 23→24→24/24
- doc 23→24→24/24

Interpretation:
- deterministic path fixed missing-fact and citation-cut failures.

### Mốc 9

- Local: 49/52
- Cloud: 48/52
- Local semantic: 24/24
- Cloud semantic: 23/24
- Citation doc: 47/47
- Citation page: 24/24
- LangGraph: 5/5

Interpretation:
- best pre-re-bake quality.

---

## 7. Re-bake and fidelity effects

### Mốc 10

- Corpus: 287 pages, 6801 nodes, 111 tables
- Empty-cell: 51.3%
- Audit errors: 14
- Local: 47/52
- Cloud: 46/52

Interpretation:
- larger corpus made quality worse.

### Mốc 11

- Full 52 local/cloud 46/52
- Citation doc 44/47
- Citation page 21/24

Interpretation:
- dropped due to intentional fail-closed refusal.

### Mốc 12

- Full 52 local mean 45.3 (44–46)
- Cloud mean 45.0 (44–46)
- Semantic local 23/24
- Semantic cloud 21–22/24

Interpretation:
- repeated measurement proved variance was real.

### Mốc 13

- Full 52 local 44/52
- Cloud 45/52
- Citation doc 45/47
- LangGraph 5/5

Interpretation:
- owner sign-off improved trust, not raw score.

### Mốc 14

- Empty-cell: 28.5%
- Qdrant: 7338 points
- Full 52 local/cloud 43/52
- Semantic 23/24
- Citation doc 46/47
- Citation page 22/24

Interpretation:
- gates green but score dropped because refusals still counted as misses.

---

## 8. v0.6.x final measurements

### Mốc 15 — v0.6.1 release check

- Full 55 ×3
- Local: 46–47
- Cloud: 46–48
- Semantic: 25/27
- Doc local: 41/50
- Page local: 20/27
- Plain-text: 3/330 violations before guard

Interpretation:
- release quality was acceptable structurally, but citation coverage was insufficient.

### Mốc 16 — v0.6.2 final re-measure

- Full 55 ×3
- Local: 47/55 ×3
- Cloud: 45–46/55
- Local semantic: 27/27 ×3
- Cloud semantic: 24–26/27
- Local doc: 42/50 ×3
- Cloud doc: 41–44/50
- Local page: 21/27 ×3
- Cloud page: 19–21/27
- LangGraph: 4–5/5
- Plain-text: 0/330

Interpretation:
- citation accuracy improved,
- semantic local improved,
- cloud still variable.

---

## 9. Corpus/index current facts

| Item | Value |
|---|---:|
| PDFs | 5 |
| Pages | 287 |
| Nodes | 6801 |
| Tables | 111 |
| Text nodes | 6690 |
| Canonical DOCX facts | 687 |
| OCR facts | 929 |
| BM25 chunks | 7335 |
| Qdrant points | 7338 |
| Authority tiers | A 2563, B 4059, C 0, D 179 |
| Review queue closed by owner | 709 nodes |
| Empty-cell rate | 28.5% |
| Tests | 235 |
| Gates | 12/12 |

---

## 10. Tags/releases

| Tag | Release | Meaning |
|---|---|---|
| v0.5.0 | v0.5.0 | full extraction/review workflow |
| v0.6.0 | v0.6.0 | deterministic grounded answers + harden fidelity |
| v0.6.1 | v0.6.1 | synonym row lookup + plain-text guard |
| v0.6.2 | v0.6.2 | citation signature + semantic row lookup |

Final main:
- merge `ff7a390`
- release tag `v0.6.2` → `c701c21`

---

## 11. Metric cautions

1. Dataset size changed from 50 to 52 to 55.
2. Local results require LM Studio loaded; otherwise fallback may contaminate.
3. Cloud results vary by provider and retry policy.
4. Semantic misses are stricter than token misses.
5. A refusal is production-correct but metric-negative.
6. Runtime OCR repair is not full source re-adjudication.

The correct way to read final state:
- not “47/55 correct”
- but “47/55 fully answer-hit under measured conditions, 27/27 semantic semantic-hit, 42/50 correct citation doc, with 0 plain-text violations.”