# Scan2RAG — Experiment, Failure, and Course-Correction Ledger

**Report date:** 2026-12-02  
**Purpose:** preserve the engineering decisions and failures, not just final numbers.

This ledger explains what was attempted, what happened, and why the project changed course. It is written for a reader who was not present during development.

---

## 1. Baseline evaluation was not trusted from day one

The first measured run was treated as a diagnostic, not a success. It showed low citation page accuracy and unreliable LangGraph verification. This established the project's measurement culture: produce numbers early, then explain causes.

Learning:
- A demo with 42/50 answer tokens was not good enough if page citations were wrong.
- Verification must measure citations, not only answer text.

---

## 2. Refusal grading was fixed separately from answers

The first improvement was a grading fix, not a model improvement. Refusal markers were added to the metric.

Why this matters:
- if the model cannot tell whether an improvement is a grading artifact, all later claims become suspect.
- the timeline recorded `regraded_at` separately.

Learning:
- separate metric corrections from behavior changes.

---

## 3. Scope guard, table retrieval, and compare evidence improved results structurally

After adding:
- domain scope guard
- table intent retrieval
- compare-evidence workflow

The system reached 47/50 on both local and cloud and 22/22 on citation pages.

Why it worked:
- retrieval produced better evidence.
- refusal prevented off-domain noise.
- verification forced citation alignment.

Learning:
- answer quality tracks evidence quality.

---

## 4. Editing high-impact prompt code was rejected

The team wanted to change version metadata inside `build_qa_prompt`.

GitNexus impact analysis showed:
- HIGH impact
- multiple affected processes

The team did not edit it. Instead, a lower-impact method attached metadata.

Why this matters:
- broad prompt changes can break unrelated paths.
- impact analysis prevented unnecessary risk.

Learning:
- choose the smallest safe seam.

---

## 5. PDF-only canonical extraction was not trusted

The first canonical store used PDF-derived facts.

Problems:
- many OCR-corrupted rows
- weak evidence for score cells

Result:
- 1163 raw facts became 884 after header-aware filtering.

Why it changed:
- OCR-only truth was too risky for medical scoring.

Decision:
- use DOCX as canonical truth
- use OCR as evidence, not authority

---

## 6. Live OCR improvement plateaued rather than equalizing DOCX

The OCR benchmark improved:
- score-cell accuracy 0.2105 → 0.2857 → 0.4773
- protected phrases 3/3

But even the improved OCR did not reach DOCX-level reliability.

Why this mattered:
- if the system kept treating OCR as final truth, score errors would eventually reach users.

Decision:
- DOCX-first became the architecture.

---

## 7. Boundary decision logic failed and then improved

The first deterministic engine used strict inequalities.

Failure:
- `BMI dưới 18,0` failed because strict compare treated the stated boundary incorrectly.

Fix:
- inclusive comparison at boundary.

Why this matters:
- users commonly state the boundary value itself.
- legal/medical boundaries are precisely where small errors cause large consequences.

---

## 8. Retrieval injection was tried twice and rejected twice

Two attempts to improve answers by adding more canonical context failed.

Attempt 1: inject canonical evidence into all score questions.
Result: semantic regression.

Attempt 2: inject document names into prompt for citation display.
Result: refusal rate increased.

Decision:
- revert both.

Learning:
- more context is not automatically better.
- if evidence injection causes noise or refusal, the routing is wrong.

---

## 9. `answer_hit` was proven misleading

The project initially trusted expected tokens.

Mốc 8 exposed:
- answer tokens ~acceptable
- semantic conclusions ~10/24

This was a measurement failure, not just a model failure. The system had been rewarded for containing tokens, not correct conclusions.

Fix:
- semantic expectations
- equivalent variants
- accepted phrases grounded in corpus
- separated `semantic_hit` from `answer_hit`

Learning:
- never let one metric hide correctness.

---

## 10. Re-bake was rejected despite larger corpus

A full OCR re-bake produced more nodes and more tables.

Result:
- empty-cell 51.3%
- 14 audit errors
- verify stopped

Decision:
- do not release.
- do not treat size as quality.

Why this matters:
- a larger corpus can be worse if structure is broken.
- gates existed and caught it.

---

## 11. VLM table correction was partially accepted and partially rejected

VLM Qwen3-VL processed tables.

Result:
- 42 accepted
- 57 rejected
- 5 rolled back due to number changes

Decision:
- use VLM only where numeric invariants held.
- rollback any table that changed numbers.

Why this matters:
- medical score cells are too sensitive for unverified VLM output.
- the rollback rule was stricter than the accuracy gain.

---

## 12. Owner review replaced fake automation

The project refused to mark machine review as human review.

Before:
- `reviewer=agent`
- evidence=raw backup
- no human sign-off

After:
- 60 tables + 646 text lines queued
- 709 nodes attested by owner
- verdict `OWNER_VERIFIED`
- no per-row fake human review

Why this matters:
- a false certification is more dangerous than a missing certification.

---

## 13. Citation display initially showed pipeline labels

Citations initially displayed `VietNamOCR DOCX`.

Problem:
- this is a pipeline label, not legal authority.

Fix:
- official statutory names
- document/page filtered to cited chunks

Result:
- citations show `Thông tư 105`, `Thông tư 88`, etc.

Why this matters:
- legal users need văn bản and page, not tool names.

---

## 14. Multi-condition queries exposed parser limits

Owner query:
> cận thị 3 độ và loạn thị 3 độ và BMI hơn 30

Failure:
- only first condition recognized
- `3 độ` not parsed as `3D`
- no eligibility intent

Fix:
- condition parser
- `decide_multi()`
- direction-aware myopia
- explicit missing fact handling for astigmatism

AC-53 passed.

Why this matters:
- legal/medical questions can be compound.
- parsing each condition separately prevents false single-rule answers.

---

## 15. Medical synonym lookup replaced hardcoded symptom

Owner query:
> nếu bị mất 1 bên tinh hoàn

Failure:
- answer said no information
- placeholder citation leaked

Root cause:
- `mất` vs `thiếu`
- `một` vs `1`
- OCR label damage
- small local model did not bridge synonyms

Fix:
- Tier A row index
- Vietnamese synonym folding
- numeric signature matching
- placeholder guard

Result:
- AC-54/55 pass
- correct citation TT88 page 50

Why this matters:
- hardcoding one phrase solves one symptom, not the disease.

---

## 16. Numeric signature bugs were fixed after ambiguous matching

Two citation failures exposed signature bugs.

Failure 1:
- `+3D` matched `-3D`
- cause: sign dropped

Fix:
- signed numeric signature.

Failure 2:
- `13/10-15/10` was read as `-15/10`
- cause: slash-range misread as negative sign

Fix:
- preserve plus/minus for diopters
- treat hyphen in slash-range as separator.

Why this matters:
- small parser errors caused wrong citations and wrong scores.

---

## 17. Plain-text violations were found in released check

v0.6.1 full-run scan found 3 violations out of 330 answers.

Problem:
- local model still emitted Markdown/placeholder citations.

Fix:
- hard post-generation plain-text formatter
- placeholder replacement
- stricter prompt constraints

Final:
- 0/330 violations in v0.6.2 check.

Why this matters:
- prompt constraints alone did not guarantee output shape.
- a post-generation guard was needed.

---

## 18. Version UI bug: hardcoded stale string

The web UI showed `v0.5.0` even after version bumps.

Root cause:
- frontend badge hardcoded.

Fix:
- update badge to `v0.6.2`.

Learning:
- package version and UI version can diverge.
- version consistency should be checked locally, not assumed.

---

## 19. Final course correction

The project changed from:
- maximizing visible answer scores
to:
- proving evidence quality, measuring semantic correctness, and refusing when authority is missing.

This course correction is the central success. The final metrics are secondary to the system behavior it produced.