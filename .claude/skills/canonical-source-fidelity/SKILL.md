# Canonical Source Fidelity

Use before any fact enters the graph or drives an answer.

## Source precedence

1. VietNamOCR DOCX cell grid (`drafts/outsource/ocr-result.docx` via `scripts/ingest_docx_facts.py`).
2. PDF text layer when the document has one (`Hướng dẫn Cục quân y`).
3. Rendered PDF page image — evidence only, not a primary review surface.
4. Live OCR output — lowest trust; must cross-check against 1–3.

## Rules

- `build_docx_review.py` auto-accepts invariant-passing rows with `authoritative_source:"vietnamocr_docx"`. Do **not** claim `reviewer:human` for those.
- Flagged rows go to `data/exports/review/canonical/review_queue_docx.json`; a human resolves them with `review_canonical_fact.py`.
- `authoritative:true` requires either a human decision or the trusted DOCX source plus passing invariants.
- Every fact needs `evidence_image`; the image is a tie-breaker, not the default thing to read.
- Never hand-type a correction by copying OCR garbage ( traps 23/24 in `KNOWN_TRAPS.md`).

## Verify

`backend/.venv/Scripts/python.exe scripts/audit_canonical_facts.py` must print PASS. Then `verify --fast` and doc-truth.
