# Scan2RAG — Full Technical Appendix

**Report date:** 2026-12-02  
**Current version:** `0.6.2`  
**Main merge commit:** `ff7a390`  
**Release tag:** `v0.6.2` → `c701c21`

This appendix explains how the system actually works. It combines narrative explanation with precise tables and commands. Use it after reading the journey or ledger.

---

## 1. Why the architecture is shaped this way

The system has three independent evidence layers:
- legal text
- canonical medical score facts
- runtime answers

Those layers must not be merged prematurely. Merging them early caused most of the failures in this project. The current architecture keeps them separate:
- legal documents are retrieved and cited,
- canonical facts are authoritative when available,
- LLM generation is treated as an untrusted candidate until verification passes.

The result is a system that may answer less often, but answers with clear provenance.

---

## 2. Runtime topology

```text
User
 ↓
Frontend (React)
 ↓
Backend API (FastAPI)
 ↓
Hybrid Retrieval
 ├─ Dense: Qdrant
 └─ Sparse: BM25
 ↓
Reranker
 ↓
Deterministic Decision / Canonical Row Evidence
 ↓
LLM Router
 ├─ Local: LM Studio
 └─ Cloud: Groq / OpenRouter / Gemini
 ↓
Fidelity Gate
 ↓
Plain-Text Guard
 ↓
Cited Answer
```

Required services:
- backend: `localhost:8000`
- frontend: `localhost:5173`
- Qdrant: `localhost:6333`
- LM Studio: `localhost:1234`

Backend does not start Docker/Qdrant itself. It checks health at startup because startup should fail fast when the vector DB is unavailable.

---

## 3. Ingestion pipeline

```text
PDF
 → PyMuPDF page render
 → PaddleOCR or text extraction
 → preprocessing
 → table extraction
 → legal structure parsing
 → Vietnamese correction
 → processed JSON corpus
 → canonical DOCX fact import
 → BM25 index
 → embeddings
 → Qdrant upsert
 → acceptance/eval harness
```

Current corpus:
- 5 PDFs
- 287 pages
- 6801 nodes
- 111 tables
- 6690 text nodes

This size is not treated as success by itself. Structure quality is measured separately.

---

## 4. Evidence authority model

The most important architectural concept is authority tiering.

| Tier | Meaning | Source type | Answer allowed |
|---|---|---|---|
| A | Canonical DOCX / VBHN / rebuilt rule | DOCX/consolidated | Yes |
| B | Official PDF text pending sign-off | official PDF text | Yes with caveat |
| C | OCR candidate | PaddleOCR output | No, evidence only |
| D | Unverified/superseded | unverified or old | Refuse/caveat |

Measured:
- A: 2563
- B: 4059
- C: 0
- D: 179

Why it works:
- OCR can remain in the corpus without being mistaken for legal authority.
- model answers do not get to silently promote Tier C to Tier A.

---

## 5. Retrieval architecture

### 5.1 Hybrid retrieval

Dense vectors handle semantic similarity.
BM25 handles exact legal/medical terms.
Rerank selects final evidence.
Canonical graph evidence is injected for eligibility and score questions.

### 5.2 Intent routing

| Intent | Path |
|---|---|
| eligibility | deterministic decision evidence |
| score/table | canonical row/table evidence |
| generic legal | hybrid search |
| out-of-scope | scope refusal |

This routing prevents medical score hallucinations because score questions are answered from canonical score rows when available.

### 5.3 Citation selection

Citations are not the raw top-k chunks. They are filtered to chunks actually cited in the final answer.

Rules:
- maximum 3 citations
- document/page must be referenced in answer
- fallback to authoritative chunk if model fails to cite cleanly

---

## 6. Deterministic decision engine

`EligibilityGraph` implements:
- hyperopia → excluded
- myopia > 1.5D → excluded
- myopia with explicit “lớn hơn 1.5” → excluded
- BMI outside 18.0–29.9 boundaries, inclusive at stated boundary → excluded
- astigmatism → decided only if canonical fact exists
- missing data → not decided

Important design property:
- the engine never produces a medical score that lacks a canonical source.

---

## 7. LLM routing and fallback

Local-first routing is intentional.
Local answers use LM Studio Qwen 2.5 1.5B.
Cloud answers use provider-complexity routing.
Cloud failure falls back to local/offline deterministic paths.

Evaluation policy:
- local results require LM Studio actually loaded.
- if provider falls back, fallback must be reported, not hidden.
- local and cloud metrics must be read with `provider` in mind.

---

## 8. Post-generation guards

Three guards run after generation:
1. OCR/mojibake repair
2. plain-text formatter
3. citation-only selector

Plain-text formatter removes:
- Markdown emphasis
- headings and bullets
- markdown table separators
- placeholder citation strings
- excessive ellipses

Why:
- small local models often emit Markdown even when told not to.
- post-processing is stronger than prompt instruction alone.

---

## 9. Commands

### 9.1 Gates

```powershell
node scripts\verify.mjs --fast
node scripts\verify.mjs --only doc-truth
node scripts\verify.mjs
```

### 9.2 Tests

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

### 9.3 Full acceptance repeats

```powershell
backend\.venv\Scripts\python.exe scripts\acceptance_run.py --mode all --out data\exports\post_citation_fix\run1.json
backend\.venv\Scripts\python.exe scripts\acceptance_run.py --mode all --out data\exports\post_citation_fix\run2.json
backend\.venv\Scripts\python.exe scripts\acceptance_run.py --mode all --out data\exports\post_citation_fix\run3.json
```

Acceptance discipline:
- run three times
- record mean and range
- never use one run as proof

### 9.4 Index management

```powershell
backend\.venv\Scripts\python.exe scripts\rebuild_bm25_index.py
backend\.venv\Scripts\python.exe scripts\ingest_chunks_to_qdrant.py
backend\.venv\Scripts\python.exe scripts\rebuild_critical_rules.py
backend\.venv\Scripts\python.exe scripts\check_qdrant.py
```

### 9.5 Data quality scripts

```powershell
backend\.venv\Scripts\python.exe scripts\apply_authority_tiers.py
backend\.venv\Scripts\python.exe scripts\review_unverified_tables.py
backend\.venv\Scripts\python.exe scripts\resolve_table_debt.py
backend\.venv\Scripts\python.exe scripts\fix_invalid_score_cells.py
backend\.venv\Scripts\python.exe scripts\audit_processed_data.py
backend\.venv\Scripts\python.exe scripts\audit_score_review.py
```

---

## 10. Models and policies

| Model | Purpose | Policy |
|---|---|---|
| `intfloat/multilingual-e5-small` | embeddings | CPU by default |
| `BAAI/bge-reranker-base` | rerank | CPU by default |
| `qwen2.5-1.5b-instruct` | local answers | LM Studio |
| `qwen/qwen3-vl-4b` | VLM table repair | evidence only; numeric invariants required |
| Groq/OpenRouter/Gemini | cloud answers | routed fallback |
| VietNamOCR 3.3.1 | DOCX source | canonical fact source attribution |

Local model cache policy:
- project-local cache in `.cache/huggingface`
- gitignored
- setup script pins model revisions

---

## 11. Skill inventory used

The project uses a documented skill set.

| Need | Skill |
|---|---|
| OCR quality loop | `.claude/skills/ocr-quality-loop` |
| canonical source/provenance | `.claude/skills/canonical-source-fidelity` |
| acceptance methodology | `.claude/skills/acceptance-harness` |
| legal structure/efficacy | `.claude/skills/document-intelligence` |
| report/document templates | `.claude/skills/documentation-templates` |
| research-driven docs | `.claude/skills/research` |
| planning | `.claude/skills/writing-plans` |
| agent-facing docs | `.claude/skills/writing-for-agents` |

Key files:
- `docs/ROADMAP.md`
- `docs/ai-context/ACCEPTANCE_TIMELINE.md`
- `docs/ai-context/KNOWN_TRAPS.md`
- `.agent/workflows/ocr-improvement.md`

---

## 12. Risk register

| Risk | Status | Mitigation |
|---|---|---|
| hallucinated medical score | mitigated | canonical facts + deterministic path + refusal |
| OCR corruption | mitigated | deterministic dictionary + runtime repair |
| medical table row shift | mitigated | header-aware parse + canonical compare |
| citation mismatch | partially open | numeric signature + official names + cited-only selector |
| legal supersession confusion | mitigated | version notes + authority tiers |
| cloud variance | controlled | 3 runs + provider reporting |
| fake human review | prevented | explicit reviewer policy |
| stale UI version | fixed once | local consistency check |
| high-impact code edits | controlled | GitNexus impact analysis |

---

## 13. Current state summary

| Item | Value |
|---|---:|
| Version | 0.6.2 |
| Main commit | ff7a390 |
| Release tag | v0.6.2 → c701c21 |
| Qdrant points | 7338 |
| BM25 chunks | 7335 |
| Canonical DOCX facts | 687 |
| OCR facts | 929 |
| Backend tests | 235 |
| Full gates | 12/12 |
| Full 55 local answer | 47/55 |
| Full 55 local semantic | 27/27 |
| Local citation doc | 42/50 |
| Local citation page | 21/27 |
| Plain-text violations | 0/330 |

The engineering conclusion is straightforward:
- the system is stable,
- its gates are green,
- and its remaining failures are explicit and documented rather than hidden.