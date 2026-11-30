# OCR Quality Loop

Use when improving Scan2RAG's OCR/table extraction. Never loosen a check to make a number look better.

## Loop

1. **Measure**: `backend/.venv/Scripts/python.exe scripts/benchmark_ocr_engines.py --live`. Read `data/benchmarks/ocr_engine_comparison.json` — `score_cell_accuracy`, `number_retention`, protected phrases.
2. **Classify**: failure belongs to one layer — preprocessing, recognition, correction, table structure, or reference scope. Use codepoints/raw text, not a guess (`mục` U+1EE5 vs `mức` U+1EE9 actually happened).
3. **One scoped fix** by matching role card: `ocr-vision-specialist` (recognition/preprocess), `data-pipeline-engineer` (structure), `legal-domain-specialist` (rule phrases), `qa-reviewer` (metrics).
4. **Re-run** the benchmark plus `node scripts/verify.mjs --fast` and `node scripts/verify.mjs --only doc-truth`.
5. **Log** a new milestone in `docs/ai-context/ACCEPTANCE_TIMELINE.md` with `generated_at`, before/after, and the exact fix. Stop after the batch.

## Hard rules

- Protected phrase check stays exact; add source-backed correction pairs, not a looser matcher.
- Reference must be page-scoped via `reference_for_page()`.
- Identity pairs prevent repeated replacement (`độộộ`).
- No corpus re-ingest until benchmark thresholds are sustained.
