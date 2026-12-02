# Scan2RAG — Technical and Academic Report

**Report date:** 2026-12-02  
**Version:** `0.6.2`  
**Main merge commit:** `ff7a390`  
**Release tag:** `v0.6.2` → `c701c21`

This report explains the project in academic terms: problem, method, system, evidence, results, limitations, and reproducible measurement. It is a companion to the longer journey and ledger.

---

## Abstract

Scan2RAG is a grounded Vietnamese legal and military-medical question-answering system. Its primary technical challenge was not retrieval relevance alone, but evidence authority in a corpus where OCR and legal supersession can both produce wrong answers.

The project progressed from a token-based RAG demo to a citation-controlled system. The key design changes were:
- DOCX-based canonical facts,
- authority-tiered evidence,
- deterministic eligibility decisions,
- intent-aware retrieval,
- full-run repeated evaluation.

By version `v0.6.2`, the system reaches local answer 47/55, local semantic 27/27, local citation doc 42/50, local citation page 21/27, and 0/330 plain-text violations over three measured full runs.

---

## 1. Introduction

Vietnamese legal/medical health documents contain:
- scanned pages,
- annotated legal instruments,
- time-sensitive rules,
- structured medical score tables.

Two properties make the problem hard:
- legal validity changes across document versions,
- medical classification boundaries are exact and consequential.

Therefore a retrieval system that is only “semantically similar” is insufficient. The system must retrieve, decide, cite, and refuse.

---

## 2. Research questions

1. Can canonical DOCX facts be used safely as authority without human-per-row review?
2. Can deterministic decision logic replace LLM medical rule generation?
3. Can token-based evaluation be replaced with semantic evaluation?
4. Can OCR text remain useful without becoming unauthorized authority?
5. Can local and cloud models both operate with fail-closed behavior?

---

## 3. System method

### 3.1 Evidence layering

The system keeps evidence layers separate:
- legal documents
- canonical DOCX facts
- OCR candidates
- runtime model answers

Each layer has a role. Only canonical layers can determine final eligibility or score claims.

### 3.2 Deterministic decision

`EligibilityGraph` decides rules only when canonical facts permit:
- hyperopia → excluded
- myopia > 1.5D or explicit > 1.5D → excluded
- BMI outside 18.0–29.9 with inclusive boundary → excluded
- astigmatism → only if canonical fact exists
- missing data → undecided

### 3.3 Retrieval

Hybrid retrieval combines:
- Qdrant dense vectors
- BM25 sparse search
- cross-encoder rerank
- canonical graph evidence

Intent routing sends:
- eligibility questions to deterministic evidence
- score questions to score rows
- generic legal questions to hybrid retrieval

### 3.4 Fail-closed generation

LLM output is generated, then verified:
- numeric claims are checked against evidence
- citations are filtered to real document/page usage
- unsupported answers are refused or caveated
- plain-text artifacts are removed

---

## 4. Experiments and measurement

Dataset history:
- 50 questions initially
- expanded to 52
- expanded to 55 with edge cases

Metrics:
- `answer_hit`
- `semantic_hit`
- `citation_doc_hit`
- `citation_page_hit`
- `refusal_marker`
- plain-text violations

Measurement rules:
- three full runs
- mean and range recorded
- invalid environment runs excluded
- expectation changes recorded with reasons

---

## 5. Results

### 5.1 Early baseline

- Local answer: 42/50
- Cloud answer: 42/50
- Citation page: 17/22
- LangGraph verification: 1/5

### 5.2 Pre-re-bake improvement

- Local answer: 49/52
- Cloud answer: 48/52
- Local semantic: 24/24
- Cloud semantic: 23/24
- Citation doc: 47/47
- Citation page: 24/24

### 5.3 Post-re-bake stability

After re-bake and fidelity gate:
- Local answer: 47/55 repeated
- Cloud answer: 45–46/55
- Local semantic: 27/27 repeated
- Cloud semantic: 24–26/27
- Local citation doc: 42/50 repeated
- Local citation page: 21/27 repeated
- Plain-text violations: 0/330

---

## 6. Lessons learned

### 6.1 Token metrics are insufficient

The most important empirical finding was that `answer_hit` overstated correctness. A token could appear while the semantic conclusion was wrong or the evidence was not cited.

### 6.2 More context can hurt

Two evidence-injection attempts caused regressions. They were reverted.

### 6.3 OCR needs authority tiers

OCR can support evidence retrieval without being treated as legal truth.

### 6.4 Human review must be real

Machine-generated reviews were explicitly rejected. Owner attestation was recorded with timestamp and scope.

### 6.5 Repeated runs matter

Cloud variance was significant. Single runs were not accepted as proof.

---

## 7. Limitations

1. Citation doc and page coverage remain incomplete.
2. Cloud variability affects answer stability.
3. Astigmatism `≥ 1D` lacks an authoritative canonical fact.
4. OCR repair is runtime, not full re-adjudication.
5. A small local model still depends on deterministic canonical paths for exact score rows.

---

## 8. Reproducibility

To reproduce the final quality claim:

```powershell
node scripts\verify.mjs --fast
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
backend\.venv\Scripts\python.exe scripts\acceptance_run.py --mode all --out data\exports\post_citation_fix\run1.json
backend\.venv\Scripts\python.exe scripts\acceptance_run.py --mode all --out data\exports\post_citation_fix\run2.json
backend\.venv\Scripts\python.exe scripts\acceptance_run.py --mode all --out data\exports\post_citation_fix\run3.json
```

The environment must include:
- Qdrant with 7338 points
- LM Studio with `qwen2.5-1.5b-instruct` loaded
- provider routing configured

---

## 9. Conclusion

Scan2RAG is no longer a simple semantic retrieval demo. It is an evidence-controlled answer system with explicit refusal behavior. Its measured gain is less important than its behavior: when evidence is missing, the system says so, cites what it uses, and preserves the failure log.