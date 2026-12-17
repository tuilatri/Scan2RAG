# FEATURE_MAP — Scan2RAG behavior map for verification

This map defines what an agent must prove when changing OCR, retrieval, canonical facts, eligibility logic, citations, or answer generation.

It is intentionally behavior-facing. Passing lint, compilation, or a broad unit test is not sufficient for feature-facing changes.

---

## 1. Document authority

Required invariant:

- `VBHN 88` is preferred for consolidated lookup.
- `TT 105` is known to be amended by `TT 106`.
- Original and amending documents remain retrievable for cross-document explanation.
- When authority is missing, the answer must fail closed and state what evidence was checked and what is missing.

Verification signals:

- `document_id` appears in citations
- amendment note is present when explaining supersession
- no legal answer is produced from unsupported prose

---

## 2. Answer citation invariants

A valid grounded answer must expose:

- document
- article/clause when applicable
- breadcrumb `document > chapter > section > article > clause > point`
- PDF page number
- fail-closed refusal when evidence is insufficient

Rejected patterns:

- citation page missing while a medical/legal value is asserted
- `scope_guard` or deterministic answer bypassing evidence where evidence is required
- plaintext output where structured table is expected

---

## 3. Medical eligibility invariants

Current high-risk rules:

- `BMI` boundaries:
- `BMI < 18.0` → not eligible for induction under Hướng dẫn Cục quân y guidance
- `BMI > 29.9` → not eligible for induction under Hướng dẫn Cục quân y guidance
- `18.0 ≤ BMI ≤ 29.9` does not by itself prove eligibility; other health conditions still apply

Refractive error rules:

- Cận thị `> 1.5D` → not eligible for induction
- Viễn thị at all covered severities → not eligible for induction
- Cận thị, viễn thị, and BMI are special standard rows; they are not used as score deductions for health classification the same way other vision rows are

Score examples that must remain traceable:

- Cận thị `-3D đến dưới -4D` must retrieve the correct table row and score from the authoritative source
- Cận thị `-4D đến dưới -5D` must retrieve the correct table row and score from the authoritative source

The feature map does not hardcode the point values; the verifier checks retrieval/citation evidence. The domain unit test checks boundary helpers separately.

P14 addition: when the queried document's OCR table is rejected (`vlm_rejected`,
tier D) but an **authoritative fact** for the same condition exists in another
document, the answer MUST come from that approved fact and cite **its** real
document/page (AC-11 → Thông tư 105 p23). This is not a relaxation of
fail-closed: refusing is still required when no authoritative source matches.
A diopter value must not be read from words beginning with "d" (`được`, `điểm`,
`dưới`) — regex requires a boundary after `d`.

Mục I of the health-standard appendix is answered deterministically from the
tier-A table term `thị lực` (Thông tư 105 p23); the topic is read from the
chunk and never invented, and the citation must be stable across reranking.

---

## 4. Corpus/index invariants

A valid rebuild must satisfy:

- processed corpus exists under the declared root
- BM25 index chunk count matches the chunking output or reports a concrete known delta
- Qdrant collection includes the expected corpus points or reports a concrete known delta
- critical rules exist after rebuild
- no stale points beyond the current corpus size are silently accepted

The verifier treats missing artifacts as `MISSING ARTIFACT`, not as PASS.

---

## 5. Acceptance/experiment invariants

Every local comparison run must declare:

- experiment root / corpus root
- model or provider
- mode
- run count
- `generated_at`
- raw metric denominator

Every experiment report must distinguish:

- local hit
- semantic hit
- citation doc hit
- citation page hit
- refusal marker
- secondary cloud usage
- local fallback usage

---

## 6. Fail-closed required states

The system must not silently “answer around” missing authoritative evidence.

Fail closed when:

- no relevant chunk retrieved
- document authority conflict unresolved
- canonical fact missing
- medical score cannot be matched to a source row
- citation evidence absent

---

## 7. Comparison layer invariants (VL-1.8 panel, P68)

A secondary transcription source may be shown for human cross-checking, but it must remain **outside** the answering path.

Required invariants:

- the comparison endpoint is read-only and never contributes candidates to retrieval or the answer prompt
- the comparison panel is opt-in (toggle off by default) and states that it does not replace the original citation
- the answer, its citations and the frozen 78-question metrics are byte-identical with the comparison layer present
- missing comparison content degrades to “no comparison available”, never to an answer change

Rejected patterns:

- injecting comparison text into the prompt without a full acceptance run (P67 measured 4/28 answers changed and one wrong inference when the evidence flag was on)
- rendering raw OCR markup as HTML in the browser

---

## 8. Verification entry point

Run:

```powershell
backend\.venv\Scripts\python.exe scripts\evaluation\verify_domain_behavior.py
```

The script reports PASS / FAIL / MISSING ARTIFACT with concrete counts and paths. It never modifies source data.