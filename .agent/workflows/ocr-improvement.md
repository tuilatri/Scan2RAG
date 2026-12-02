---
description: OCR quality loop. Measure, classify, fix one layer, re-run gates, log milestone.
---

# /ocr-improvement - OCR Quality Loop

$ARGUMENTS

---

## Purpose

Drive one bounded OCR improvement batch without loosening checks or re-ingesting the corpus on a hunch.

## Behavior

1. **Load skills** — `ocr-quality-loop`, `canonical-source-fidelity`, `acceptance-harness`, plus the matching role card (`ocr-vision-specialist`, `data-pipeline-engineer`, `legal-domain-specialist`, `qa-reviewer`).
2. **Measure** — `scripts/benchmark_ocr_engines.py --live`; read `data/benchmarks/ocr_engine_comparison.json`.
3. **Classify** — preprocessing / recognition / correction / table structure / reference scope. Inspect codepoints and raw text before naming a cause.
4. **Fix one layer** — one scoped change with impact analysis; no expectation, check, or corpus re-ingest as a shortcut.
5. **Re-run** — benchmark, `verify --fast`, doc-truth, `detect_changes()`.
6. **Log** — new `ACCEPTANCE_TIMELINE.md` milestone with `generated_at`, before/after, and fix ID. Stop after the batch.

## Exit criteria

- Protected phrases stay 3/3.
- `score_cell_accuracy` before/after recorded honestly.
- Gates green; no commit unless the owner asks in that turn.
