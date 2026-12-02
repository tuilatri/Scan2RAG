# Scan2RAG — Full Project Journey

**Report date:** 2026-12-02  
**Current version:** `0.6.2`  
**Main merge commit:** `ff7a390`  
**Release tag:** `v0.6.2` → `c701c21`

This report is the long-form story of the project. It explains not only what changed, but why each change was chosen and what happened afterward. Metrics appear after the narrative, not instead of it.

---

## 1. The original problem

The project began with Vietnamese legal and military-medical PDFs. These documents are hard for three reasons that became immediately visible.

First, they are scanned. Much of the text had to be extracted with OCR, and OCR on Vietnamese legal tables introduces predictable damage: missing diacritics, shifted score cells, broken table rows, and corrupted medical terms.

Second, legal authority is temporal. TT105 was amended by TT106. VBHN 88 is a consolidated document that must take priority. A naive retrieval system can retrieve an authoritative-looking fragment and still answer with a superseded rule.

Third, military-medical scoring is high-stakes. A score of `2 điểm` versus `3 điểm` can change whether a person passes or refuses national service. The answer must cite the exact table and page.

So the goal was not “make a chatbot.” The goal was to build a system that could say: *this is the answer, this is the source, this is the page, and if I do not have that source, I will say I do not know.*

---

## 2. Day 1 baseline: the system was not yet trustworthy

The first full run established a baseline rather than claiming success.

- Dataset: 50 questions
- Local answer: 42/50
- Cloud answer: 42/50
- Citation doc: 39/45
- Citation page: 17/22
- LangGraph verification: 1/5
- Qdrant: 7263 points

The low page-hit number was important. It showed that even when an answer used the right words, it often cited the wrong page. LangGraph 1/5 meant the reasoning workflow was not reliable yet.

This baseline is documented in `docs/ai-context/ACCEPTANCE_TIMELINE.md` under “Mốc 1”. It is the reference point for every later improvement.

---

## 3. Early fixes: guards, retrieval, and grade correctness

The next changes were small and measurable.

### 3.1 Refusal marker regrade

The first improvement was not better answers. It was better grading. The system had not been giving credit for correct refusals outside scope. The refusal metric was fixed, and the timeline recorded this as a regrade, not as an answer improvement.

This is an early and important precedent: separate metric fixes from model improvements.

### 3.2 Scope guard, table retrieval, and compare evidence

The next run improved sharply.

- Mốc 2: local 43/50, cloud 45/50
- Mốc 3: local 47/50, cloud 47/50
- citation page reached 22/22
- LangGraph reached 5/5

The reason was structural: scope guards prevented out-of-domain answers; table intent improved retrieval for score questions; compare evidence improved verification.

One caution is preserved: the cloud run had 16 local fallbacks. A good cloud score was not a pure cloud score if local fallback had quietly intervened.

### 3.3 High-impact code avoidance

A later attempt to improve statutory version metadata led to an important engineering rule. The obvious edit was inside `build_qa_prompt`. GitNexus impact analysis showed it was HIGH impact. Instead, metadata was attached in a lower-impact method. The outcome was accepted, and the rule became visible:

- Do not edit a broad shared function if a narrower seam exists.
- Record the impact risk before editing.

---

## 4. Building the trustworthy evidence layer

At this stage, the project stopped trusting retrieval alone.

### 4.1 PDF rendering pipeline

Pages were rendered at high DPI to produce inspectable evidence images. This enabled visual review of important medical tables. It also made review reproducible: if a row changed, the reviewer could look at the same page image.

### 4.2 Canonical DOCX facts

The first major evidence change came from recognizing that a DOCX extraction by VietNamOCR was more reliable than OCR from the PDF image for score tables. The DOCX grid preserved table structure better.

The canonical store eventually contained:
- 687 authoritative DOCX facts
- 3 rules
- 0 flagged facts after review-by-exception

This was not accepted blindly. Invariant checks reviewed rows before they could be treated as canonical.

### 4.3 OCR benchmark

The OCR benchmark showed both progress and limits.

| Stage | Score-cell accuracy | Protected phrases |
|---|---:|---:|
| Initial corpus mode | 0.2105 | 3/3 |
| Corrections + dictionary | 0.2857 | 3/3 |
| Page-scoped benchmark | 0.4773 | 3/3 |

The project did not pretend this meant full equivalence. It meant OCR had improved but remained insufficient as sole truth.

That conclusion justified the central architectural choice: **DOCX is canonical, OCR is evidence.**

---

## 5. Phase A: making the baseline reproducible

Phase A created the governance layer:
- roadmap
- skill inventory
- OCR quality loop
- canonical-source-fidelity skill
- acceptance harness
- OCR improvement workflow

This phase mattered because it converted individual fixes into a repeatable process.

The Phase A baseline was:
- Dataset: 52 questions
- Local answer: 48/52
- Cloud answer: 46/52
- Citation doc: 46/47
- Citation page: 24/24
- LangGraph: 5/5

This was documented as Mốc 7 on `main` commit `1187da8`.

---

## 6. Phase B: data fidelity, not just retrieval

Phase B focused on source data quality.

### 6.1 Table classification

All 111 tables were classified rather than forcing every table to look like a score table.

| Type | Count |
|---|---:|
| Score tables | 50 |
| Form/report tables | 34 |
| List/other | 27 |

This mattered because treating a form as a score table creates false precision.

### 6.2 Coverage gaps

Coverage was reported honestly:
- 13 tables with DOCX facts
- 51 tables with OCR facts
- 60 tables with no facts

Phase B did not claim 111/111. It claimed 60 documented gaps.

### 6.3 OCR fact improvement

OCR fact extraction increased from 884 to 929, but these remained OCR evidence only. They did not receive the same authority as DOCX facts.

---

## 7. Phase C: deterministic decision engine

The deterministic engine was introduced to prevent local model hallucination.

### 7.1 Rules

Initial rules:
- hyperopia → excluded
- myopia > 1.5D → excluded
- BMI outside 18.0–29.9 → excluded
- missing data → not decided

The decision engine did not invent answers. If fact data was missing, it returned lack of decision.

### 7.2 Boundary failure and fix

The first version failed on boundary queries. A query such as `BMI dưới 18,0` failed because the code compared the stated value strictly:
- old: `value < 18.0`
- problem: if the query says `18,0`, strict comparison pushed it to undecided
- later fix: inclusive comparison for stated boundary

This failure is important. It shows that edge cases must be encoded, not assumed.

---

## 8. Phase D: intent-aware retrieval

Phase D improved the connection between intent and evidence.

The project added:
- score intent detection
- canonical graph evidence injection for eligibility questions
- fallback graph evidence

It did **not** edit `_prepare_candidates()`. Impact analysis showed it was HIGH risk. The team added a safer, narrower path instead.

Subset results were strong on citations:
- doc 7/7
- page 5/5

But the run still exposed a decimal expectation mismatch: answer `1,5` vs expected `1.5`.

The team later fixed the harness to normalize decimal separators without changing the true answer. That was a metric correction, not a loosening.

---

## 9. Phase E: claim verification

The system added a claim verifier. It checks whether claims in the answer are backed by cited evidence.

This exposed real failures. For example, AC-37 had a claim `12` not present in evidence. The system recorded it as unsupported, rather than hiding it.

The semantic metric was also introduced. This separated:
- token presence
- semantic conclusion

---

## 10. Mốc 8: the honest evaluation shock

This is the most important milestone in the project.

A full 52-question run, repeated three valid times, produced:
- local answer mean: 45.3 (range 45–46)
- cloud answer mean: 46.7 (range 46–47)
- local semantic: ~10/24
- citation doc: 46/47
- citation page: 24/24
- LangGraph: 5/5

The answer tokens looked acceptable. The semantic conclusions did not.

This proved the original evaluation method was misleading. `answer_hit` was much higher than `semantic_hit`. It was not enough for the answer to contain a token; it needed the actual conclusion and citation.

This triggered Phase F.

---

## 11. Phase F: semantic cleanup and regression recovery

### 11.1 First semantic gap fix

The team identified incorrect expected values assigned earlier:
- AC-15 should be `5 điểm`, not `4 điểm`
- AC-16 should be `6 điểm`, not `5 điểm`

Equivalent phrasings were added:
- `bị loại` for exclusion
- `không được tuyển chọn` for non-recruitment
- `trang số 23` for page reference

Result:
- semantic hit 10/24 → 19/24

### 11.2 Second gap fix

The team repaired OCR corruption patterns at runtime:
- `thềElực` → `thị lực`
- `viềE thềE` → `viễn thị`
- `khỏng` → `không`

It also tried injecting canonical facts too aggressively. This caused regression and was reverted. The lesson:
- more evidence does not automatically mean better answers if it distracts the model.

### 11.3 Third gap fix

Four root causes were fixed:
- BMI boundary comparison
- eligibility graph not built by default
- canonical evidence truncated during augmentation
- small model ignoring injected row data

Result:
- subset 24 ×3: answer 24/24, semantic 24/24, doc 24/24

### 11.4 Mốc 9: best pre-re-bake state

- local 49/52
- cloud 48/52
- local semantic 24/24
- cloud semantic 23/24
- citation doc 47/47
- citation page 24/24
- LangGraph 5/5

This looked like the best point. It was not the final state, because a later re-bake changed the corpus.

---

## 12. Phase G: re-bake failure and recovery

### 12.1 Failed re-bake

A full OCR re-bake produced a larger corpus:
- 287 pages
- 6801 nodes
- 111 tables
- BM25 7289 chunks
- Qdrant 7295 points

But it failed audits:
- empty-cell rate 51.3%
- 14 audit errors
- verify stopped at corpus-audit

Full 52 result:
- local 47/52
- cloud 46/52
- doc 46/47
- page 22/24

Decision: reject the re-bake. It made the operating corpus worse.

### 12.2 VLM repair attempt

Qwen3-VL processed tables:
- 42 accepted
- 57 rejected
- 5 rolled back

The rejections and rollbacks were intentional. VLM output that changed numbers was not trusted.

### 12.3 Owner review queue

The project queued 60 tables and 646 text lines:
- 706 review items
- each with page evidence
- no fake human review

The owner later signed off 709 nodes, recorded as owner attestation.

### 12.4 Fidelity gate

The system added authority tiers:
- Tier A: canonical DOCX
- Tier B: official PDF text pending sign-off
- Tier C: OCR candidate
- Tier D: unverified/superseded

Tiering measured:
- A 2563
- B 4059
- C 0
- D 179

The gate refused unsupported answers and downgraded TT88 pending sign-off. Answer metrics dropped, but that drop was intentional. A refusal counted as a miss in the score, but was the correct behavior in production.

### 12.5 Table debt resolved

Empty-cell rate:
- before: 50.2%
- after: 28.5%

This cleared the audit. Full 52 result:
- local 43/52
- cloud 43/52
- semantic 23/24 both
- doc 46/47
- page 22/24

This was a stability milestone, not an accuracy peak.

---

## 13. Post-v0.6.0 engineering: citations and semantics

### 13.1 Citations must show law, not pipeline

The UI originally displayed `VietNamOCR DOCX` as a source-label. The owner correctly rejected this. Citations needed to show:
- `Thông tư 105`
- `Thông tư 88`
- `Văn bản hợp nhất 88/VBHN-BQP`

The fix mapped `document_id` to official names.

### 13.2 Cited-only evidence

The UI showed a long list of nearby chunks. The fix filtered citations to chunks actually used in the answer.

Result:
- prompt constrained to 3 sentences and 2 citations
- UI reduced citation noise
- no more “Bổ sung theo dữ liệu đã trích”

### 13.3 Multi-condition decision fix

A user tested:
> cận thị 3 độ và loạn thị 3 độ và BMI hơn 30

The answer failed because:
- parser saw only first condition
- `3 độ` did not match `3D`
- query lacked eligibility intent trigger

Fix:
- condition parser
- `decide_multi()`
- direction-aware myopia rules
- missing astigmatism fact explicitly declared missing

AC-53 passed with correct behavior and caveat for missing astigmatism fact.

---

## 14. Medical row lookup: synonym generalization

The owner reported a real local failure:
> nếu bị mất 1 bên tinh hoàn thì có đi không?

The system said no information and emitted placeholder citation `[Tên văn bản, Trang X]`.

Root cause:
- `mất` vs `thiếu`
- `một` vs `1`
- OCR label damage
- small local model did not bridge synonyms

Fix:
- generic Tier A row index
- Vietnamese synonym folding
- numeric signature
- placeholder guard

AC-54/55 passed:
- answer cites `thiếu 1 bên tinh hoàn = 3 điểm`
- source is TT88 page 50

The general lesson:
- do not solve one disease by hard-coding one disease.
- build a synonym-aware index over canonical rows.

---

## 15. Release v0.6.1 and v0.6.2

### 15.1 v0.6.1

- synonym row lookup
- plain-text guard
- full 55 ×3 release check
- local answer 46–47
- cloud answer 46–48
- semantic local 25/27
- doc local 41/50
- page local 20/27

### 15.2 v0.6.2

- citation signature matching
- signed numeric signatures
- slash-range parsing fix
- OCR label display cleanup

Full 55 ×3 final:
- local answer 47/55 ×3
- cloud answer 45–46/55
- local semantic 27/27 ×3
- cloud semantic 24–26/27
- local citation doc 42/50 ×3
- local citation page 21/27 ×3
- LangGraph 4–5/5
- placeholder/markdown violations 0/330

---

## 16. Merge to main

After long development on `docs/ocr-roadmap`, the branch was merged:
- merge commit `ff7a390`
- full gates re-run on `main`
- verify --fast 12/12
- doc-truth 1/1
- main pushed to remote

This ended branch divergence and made `v0.6.2` reachable from `main`.

---

## 17. Final interpretation

The project did not achieve a simple outcome such as “accuracy reached 100%.” It achieved a more durable outcome.

The system now:
- uses canonical DOCX truth where available,
- refuses or caveats where evidence is missing,
- cites only the document and page used,
- records failed experiments,
- reports valid runs with range,
- and keeps deterministic decisions separate from LLM generation.

The biggest remaining problem is still evidence coverage and citation accuracy. But the central behavioral risk — hallucinated legal/medical answers — is now under control.