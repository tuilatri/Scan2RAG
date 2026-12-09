# MODULE_MAP — Scan2RAG

> Source of truth for repo structure. Line counts = non-empty (TESTING_GUIDE §1 convention).
> doc-truth.mjs parses the table below: `| \`path\` | number |` — keep the format when editing.

## Backend — FastAPI / Python · Ingestion Pipeline (Milestone 1 Complete)

### `backend/app/ingestion/` — Document Ingestion & OCR Processing

| File | Lines | Role |
|---|---:|---|
| `backend/app/ingestion/image_preprocessor.py` | 85 | OpenCV deskew, denoise, adaptive thresholding |
| `backend/app/ingestion/ocr_engine.py` | 66 | PaddleOCR Vietnamese text detection & recognition; pre-imports torch to avoid shm.dll WinError 127 |
| `backend/app/ingestion/pdf_inspector.py` | 79 | PyMuPDF text/scan inspection & page metadata |
| `backend/app/ingestion/pdf_renderer.py` | 29 | PyMuPDF high-DPI page rendering to PNG/bytes |
| `backend/app/ingestion/structure_parser.py` | 164 | Legal hierarchy parser (Chương - Điều - Khoản - Điểm) |
| `backend/app/ingestion/table_extractor.py` | 185 | OCR bounding-box clustering to Markdown table |
| `backend/app/ingestion/text_normalizer.py` | 128 | Unicode NFC normalization & Vietnamese diacritics |
| `backend/app/ingestion/vlm_rectifier.py` | 149 | Multi-modal VLM table rectification with Counter safeguard |
| `backend/app/ingestion/table_structure.py` | 69 | Header-aware score-column parsing + standalone OCR score rows (inspired by SLANet layer) |
| `backend/app/ingestion/vietnamese_corrector.py` | 95 | Deterministic OCR correction with phrase-level passes and curated dictionary (inspired by ProtonX, not the model); v5 adds an end-of-text `_TAIL_RE` rule for truncated `thi hành t`; dictionary v6 (owner P9-03 round-2) only adds data pairs — the code is unchanged |
| `backend/app/ingestion/correction_dictionary.json` | 217 | Tracked phrase-level domain pairs + identity locks; context-specific `mc` keys (no global `mc`), v5 (owner-reviewed P9-03/P9-04 phrases), v6 (owner round-2 citation rules: `Sửa đổi, bổ sung mt s Điều ca`, `Si/Sī quan Quân`, `Vit Nam`, `Lut v quân s`, `Nghĩa vu quân s`, `quc`, `tháng11`, …); every new v6 pair satisfies `key.lower() not in value.lower()` |
| `backend/app/ingestion/ocr_pipeline.py` | 45 | Adapter: preprocess → OCR → correct → structure; engine swappable |

### `backend/app/agents/` — LangGraph compare workflow (additive)

| File | Lines | Role |
|---|---:|---|
| `backend/app/agents/__init__.py` | 1 | Package marker for additive agentic workflows |
| `backend/app/agents/state.py` | 20 | `CompareState` TypedDict for the compare graph |
| `backend/app/agents/planner.py` | 98 | Opt-in LLM planner (whitelist + JSON parse + deterministic fallback) |
| `backend/app/agents/verification.py` | 12 | Numeric grounding: reject numbers in answer absent from cited evidence |
| `backend/app/agents/compare_graph.py` | 211 | Graph: plan → retrieve → evidence_check → retry → resolve_versions → synthesize → verify_answer (opt-in checkpointer) |

### `backend/app/graph/` — Corpus rule graphs (not LangGraph control flow)

| File | Lines | Role |
|---|---:|---|
| `backend/app/graph/corpus_graph.py` | 116 | Resolve typed rule chains from Qdrant anchors |
| `backend/app/graph/eligibility_graph.py` | 268 | DOCX-sourced rule chain + `decide()`/`decide_multi()` for compound conditions; inclusive BMI/myopia direction; version note and evidence |
| `backend/app/graph/condition_parser.py` | 63 | Split compound queries into cận/viễn/loạn/BMI conditions; understands "3 độ" and "lớn hơn" direction; never assigns scores |

### `backend/app/guards/` — Deterministic pre-LLM guards

| File | Lines | Role |
|---|---:|---|
| `backend/app/guards/__init__.py` | 1 | Package marker |
| `backend/app/guards/scope_guard.py` | 74 | Out-of-scope detection; in-scope legal/medical hints win |

### `backend/app/services/` — Grounded QA orchestration

| File | Lines | Role |
|---|---:|---|
| `backend/app/services/qa_service.py` | 1642 | Retrieval → rerank → OCR repair → fidelity gate → signature/synonym row answers → plain-text citations → SSE; eligibility graph default; claim-verification + `fidelity_gate` metadata; answer/stream call sites use `answer_evidence_selector` and `authoritative_answer_selector`; deterministic score (with approved-fact fallback to any document when the queried document has none), section (Mục I topic from full BM25 corpus), row-rule, legal-fact, document-scope (VBHN 88 identity for "căn cứ pháp lý hiện hành"), vision-score, vision-score-addition, max-score, bmi, medical-exam-timing, and honest undecided-rule guards before LLM; page-anchor guard before rerank |
| `backend/app/grounding/claim_verifier.py` | 45 | Extract numeric/document claims from answers and compare with cited chunks |
| `backend/app/grounding/authority_gate.py` | 79 | Tier A/B/C/D gate — refuse without authoritative source, block unsupported score/doc claims |
| `backend/app/grounding/medical_rows.py` | 89 | Synonym-aware canonical score-row lookup (narrow fallback; mất/thiếu 1 bên tinh hoàn = 3 điểm, TT88 p50) |
| `backend/app/grounding/row_index.py` | 136 | Generic Tier A row index: numeric signature + Vietnamese synonym folding + OCR label display; no invented scores |
| `backend/app/grounding/answer_evidence_selector.py` | 139 | Pure cited-evidence selector + document/page guard for answer citations; never invents document/page |
| `backend/app/grounding/authoritative_answer_selector.py` | 1148 | Pure score-fact lookup (diopter regex requires boundary after `d`) + candidate score-row extraction + row-rule, section topic (Mục I vision term from existing tier-A table chunk), legal-fact, document identity (consolidated replacement + current legal basis), document-scope, vision-score-addition (TT105 p23), and health score-table max (TT105/TT88 scope; TT106 form-list excluded) selection + explicit-document restriction for grounded QA; never invents document/page/topic |
| `backend/tests/test_p14_acceptance_sources.py` | 66 | P14 regression: AC-11 approved-fact fallback, AC-28 deterministic legal-basis identity, AC-35 tier-A Mục I topic; uses real canonical store + real BM25 corpus, no model boot |
| `backend/app/grounding/text_format.py` | 36 | Hard plain-text guard: strip Markdown/ellipsis/placeholder citations, preserve numbers and real citations |
| `scripts/acceptance_run.py` | 430 | 55-question harness with sentence-safe decimal tokens, semantic-hit, repaired `done.answer`, claim-verification + fidelity-gate capture, re-baked point expectation |
| `backend/app/llm/prompt_templates.py` | 55 | Strict legal system + grounded prompt builder with concise answer/citation and plain-text constraints |
| `scripts/apply_authority_tiers.py` | 48 | Attach source_tier/verification_status to processed nodes from canonical DOCX facts |
| `scripts/review_unverified_tables.py` | 86 | Build human review queue for 60 tables without canonical facts, with page evidence images |
| `scripts/setup_model_cache.py` | 28 | Download/pin two HF models into project-local untracked `.cache/huggingface` |
| `scripts/freeze_verification_snapshot.py` | 72 | Freeze hash of processed files, Qdrant points and LM models for a verifiable baseline |
| `scripts/audit_text_fidelity.py` | 125 | Full text audit + owner-attestation awareness (`OWNER_VERIFIED` verdict) |
| `scripts/apply_owner_review.py` | 66 | Apply owner manual sign-off to 709 nodes; records reviewer=owner + reviewed_at, never fakes per-row human review |
| `scripts/resolve_table_debt.py` | 64 | Represent merged/empty cells as `—` with number-lock; 53 tables changed, 57 skipped |
| `scripts/fix_invalid_score_cells.py` | 83 | Correct 6 OCR `9→6` cells from page images + canonical DOCX; add 2 owner-reviewed shifted exceptions |
| `scripts/refresh_benchmark_truth.py` | 53 | Mirror OCR/Gemini benchmark artifacts from current corpus truth |
| `scripts/audit_vector_store.py` | 77 | Gates dense score ≥0.70 and hybrid Top-1 relevance (production path) |
| `scripts/audit_index_consistency.py` | 86 | Chunk/BM25/Qdrant consistency with 3 critical-rule anchors accounted |
| `scripts/review_text_lines.py` | 90 | Build human review queue for 646 high-risk text lines; downgrade TT88 auto-Tier A |
| `scripts/check_qdrant.py` | 32 | Point-count gate; updated 7266→7295 after 2026-12-01 re-bake |

### `backend/app/retrieval/` — Vector + BM25 + rerank

| File | Lines | Role |
|---|---:|---|
| `backend/app/retrieval/hybrid_searcher.py` | 216 | Dense Qdrant + sparse BM25 via RRF; `table_chunks_for(document_id)`; carries `source_tier`/`verification_status`, `superseded_by`/`effective_date` |
| `backend/app/retrieval/reranker.py` | 92 | Cross-encoder; boosts score tables, and first-window table on location questions |
| `backend/app/retrieval/qdrant_client.py` | 125 | Remote Qdrant client with local disk DEGRADED fallback |

### `backend/app/canonical/` — Layer-A fact store (pilot)

| File | Lines | Role |
|---|---:|---|
| `backend/app/models/canonical_fact.py` | 41 | Schema with `evidence_image`, `authoritative_source`, `review_needed`, `needs_human` |
| `backend/app/canonical/__init__.py` | 1 | Package marker |
| `backend/app/canonical/store.py` | 24 | Load + invariants: no fake authoritative, no duplicate id |

### `scripts/canonical` — Pilot fact extraction & audit

| File | Lines | Role |
|---|---:|---|
| `scripts/build_canonical_facts.py` | 141 | Scan all 111 tables, render 200 DPI evidence, parse score rows via `table_structure` + 3 guidance rules |
| `scripts/ingest_docx_facts.py` | 172 | Read VietNamOCR DOCX grid, inherit parent labels for short sub-rows, map tables to doc/page with used-context de-dup |
| `scripts/report_canonical_coverage.py` | 55 | Honest coverage report over 111 tables (DOCX facts / OCR facts / uncovered) |
| `scripts/classify_coverage_gaps.py` | 65 | Classify uncovered tables as score / form / list instead of forcing facts |
| `scripts/audit_canonical_facts.py` | 63 | Local gate over both stores: evidence exists, authoritative needs human decision or trusted DOCX source |
| `scripts/review_canonical_fact.py` | 79 | Human review CLI for flagged rows: agent cannot approve; writes review_decisions.json |
| `scripts/sync_canonical_review_decisions.py` | 125 | P11-00D: copy owner-approved decisions (experiment store) into the runtime store; only when id + value match; `--dry-run` by default |
| `scripts/repair_runtime_store_probe.py` | 58 | One-off repair (2026-12-08): restore the runtime canonical store after an unintended probe write; verifies the 929-fact shape distribution |
| `scripts/build_docx_review.py` | 83 | DOCX-first review-by-exception: auto-accept invariant-passing rows, flag the rest |
| `scripts/benchmark_ocr_engines.py` | 309 | Phase-0 OCR benchmark: page-scoped DOCX reference, number-signature fuzzy match, CER/WER, score-cell, number retention |
| `scripts/derive_corrections.py` | 109 | Derive correction proposals from OCR↔DOCX fact pairs; --apply writes tracked dictionary |
| `data_experiments/qwen3.5-2b/scripts/apply_p14_canonical_batch.py` | 229 | P15: replay owner-signed batch sheet (911 fact / 49 ảnh) → runtime canonical store; dry-run mặc định, guard hash phiếu + sign-off + 911 ID, đóng băng 10 field, idempotent (cây thí nghiệm gitignored) |

### `scripts/` — Corpus-layer rebuild & freshness (P13)

| File | Lines | Role |
|---|---:|---|
| `scripts/correct_processed_text.py` | 351 | Apply corrector v6 to `data/processed/*.json`; dry-run default + `--apply`, backup, NFC, atomic write, report JSON; rewrites only node `content`/`title`/`breadcrumb` (never `metadata`, never `raw_content_backup`); **two number locks** — digit-run multiset (a glued number may be separated but never rewritten) **and** ordered signed values (a sign flip or a reordering is rejected even when the digits are identical); node `title` with `metadata.rule_anchor` is never rewritten (anchor keys are machine ids); dry-run and apply write **separate** evidence files |
| `scripts/rebuild_bm25_index.py` | 118 | Rebuild `data/bm25_index.json` from the current corpus; dry-run default + `--apply`, backup, before/after damage-marker delta report |
| `scripts/rebuild_critical_rules.py` | 182 | Re-upsert the 3 guidance rule nodes + anchors; **idempotent** (keeps existing `order` instead of `max(order)+len(new)+1`) so re-running does not churn the corpus hash |
| `scripts/audit_corpus_freshness.py` | 256 | Gate `corpus-freshness`: compares SHA-256 **content** + **12 behaviour fields** (`source_tier`, `verification_status`, `breadcrumb`, `page_numbers`, …) of processed ↔ BM25 ↔ Qdrant payload (3 rule anchors compared separately), plus the 14 owner-approved OCR damage markers across all three layers; reports which store was audited (`qdrant_store`) |
| `scripts/refresh_canonical_conditions.py` | 213 | Refresh the runtime canonical store's `condition` field from the corrected corpus; dry-run default + backup, frozen-field guard, skips owner-approved facts (`authoritative` or `reviewer != agent`), idempotent |

## Data & Benchmarks State (Milestone 1)
- `data/raw/`: 5 original legal PDFs (287 pages).
- `data/processed/`: 5 structured JSON corpora, 6.801 nodes, 111 Markdown tables (100% rectified).
- `data/bm25_index.json`: 7.335 chunk (rebuilt 2026-12-09 from the corrector-v6 corpus).
- `data/qdrant_db/`: 7.338 point = 7.335 chunk + 3 guidance rule anchors (re-embedded 2026-12-09, `multilingual-e5-small` on CPU).
- `data/benchmarks/ocr_comparison/`: Benchmark metrics (`qwen3_vl_4b_report.json`, `benchmark_summary.json`).

## Conventions
- Line counts: non-empty lines (`git ls-files` + count non-empty lines)
- Numbers use dot thousands-separators: "5.670" = 5670
