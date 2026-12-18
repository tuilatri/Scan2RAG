# MODULE_MAP — Scan2RAG

> Source of truth for repo structure. Line counts = total lines (`len(text.splitlines())`); the `test_vlm_rectifier.py` row in TESTING_GUIDE §1 keeps its own explicit non-empty rule.
> doc-truth.mjs parses the table below: `| \`path\` | number |` — keep the format when editing.

## Backend — FastAPI / Python · Ingestion Pipeline (Milestone 1 Complete)

### `backend/app/ingestion/` — Document Ingestion & OCR Processing

| File | Lines | Role |
|---|---:|---|
| `backend/app/ingestion/image_preprocessor.py` | 106 | OpenCV deskew, denoise, adaptive thresholding |
| `backend/app/ingestion/ocr_engine.py` | 83 | PaddleOCR Vietnamese text detection & recognition; pre-imports torch to avoid shm.dll WinError 127 |
| `backend/app/ingestion/pdf_inspector.py` | 98 | PyMuPDF text/scan inspection & page metadata |
| `backend/app/ingestion/pdf_renderer.py` | 36 | PyMuPDF high-DPI page rendering to PNG/bytes |
| `backend/app/ingestion/structure_parser.py` | 181 | Legal hierarchy parser (Chương - Điều - Khoản - Điểm) |
| `backend/app/ingestion/table_extractor.py` | 235 | OCR bounding-box clustering to Markdown table |
| `backend/app/ingestion/text_normalizer.py` | 140 | Unicode NFC normalization & Vietnamese diacritics |
| `backend/app/ingestion/vlm_rectifier.py` | 180 | Multi-modal VLM table rectification with Counter safeguard |
| `backend/app/ingestion/table_structure.py` | 81 | Header-aware score-column parsing + standalone OCR score rows (inspired by SLANet layer) |
| `backend/app/ingestion/vietnamese_corrector.py` | 119 | Deterministic OCR correction with phrase-level passes and curated dictionary (inspired by ProtonX, not the model); v5 adds an end-of-text `_TAIL_RE` rule for truncated `thi hành t`; dictionary v6 (owner P9-03 round-2) only adds data pairs — the code is unchanged; **P16** adds `_DOC_NUMBER_RE`: `s/sô/só` + `<số hiệu N/YYYY>` → `số` (owner 2026-12-10, 92 node/corpus), runs before the numbers are masked so it can see the reference number |
| `backend/app/ingestion/correction_dictionary.json` | 217 | Tracked phrase-level domain pairs + identity locks; context-specific `mc` keys (no global `mc`), v5 (owner-reviewed P9-03/P9-04 phrases), v6 (owner round-2 citation rules: `Sửa đổi, bổ sung mt s Điều ca`, `Si/Sī quan Quân`, `Vit Nam`, `Lut v quân s`, `Nghĩa vu quân s`, `quc`, `tháng11`, …); every new v6 pair satisfies `key.lower() not in value.lower()` |
| `backend/app/ingestion/ocr_pipeline.py` | 60 | Adapter: preprocess → OCR → correct → structure; engine swappable |

### `backend/app/agents/` — LangGraph compare workflow (additive)

| File | Lines | Role |
|---|---:|---|
| `backend/app/agents/__init__.py` | 1 | Package marker for additive agentic workflows |
| `backend/app/agents/state.py` | 23 | `CompareState` TypedDict for the compare graph |
| `backend/app/agents/planner.py` | 110 | Opt-in LLM planner (whitelist + JSON parse + deterministic fallback) |
| `backend/app/agents/verification.py` | 19 | Numeric grounding: reject numbers in answer absent from cited evidence |
| `backend/app/agents/compare_graph.py` | 239 | Graph: plan → retrieve → evidence_check → retry → resolve_versions → synthesize → verify_answer (opt-in checkpointer) |
| `backend/app/agents/chat_graph.py` | 426 | Default-chat LangGraph spine (parity port of cascade gates; on by default, `CHAT_GRAPH=false` falls back to cascade) |

### `backend/app/graph/` — Corpus rule graphs (not LangGraph control flow)

| File | Lines | Role |
|---|---:|---|
| `backend/app/graph/corpus_graph.py` | 117 | Resolve typed rule chains from Qdrant anchors |
| `backend/app/graph/eligibility_graph.py` | 310 | DOCX-sourced rule chain + `decide()`/`decide_multi()` for compound conditions; inclusive BMI/myopia direction for comparator statements, strict thresholds for bare BMI values; version note and evidence |
| `backend/app/graph/condition_parser.py` | 91 | Split compound queries into cận/viễn/loạn/BMI conditions; understands "3 độ", "lớn hơn" direction and bare BMI values in plausible range; never assigns scores |

### `backend/app/guards/` — Deterministic pre-LLM guards

| File | Lines | Role |
|---|---:|---|
| `backend/app/guards/__init__.py` | 1 | Package marker |
| `backend/app/guards/scope_guard.py` | 150 | Out-of-scope detection; hard refusals first (personal assessment, code generation — P26), then in-scope legal/medical hints win over legacy patterns |

### `backend/app/services/` — Grounded QA orchestration

| File | Lines | Role |
|---|---:|---|
| `backend/app/services/qa_service.py` | 1892 | Retrieval → rerank → OCR repair → fidelity gate → signature/synonym row answers → plain-text citations → SSE; eligibility graph default; claim-verification + `fidelity_gate` metadata; answer/stream call sites use `answer_evidence_selector` and `authoritative_answer_selector`; deterministic score (with approved-fact fallback to any document when the queried document has none), section (Mục I topic from full BM25 corpus), row-rule, legal-fact, document-scope (VBHN 88 identity for "căn cứ pháp lý hiện hành"), vision-score, vision-score-addition, max-score, bmi, medical-exam-timing, and honest undecided-rule guards before LLM; page-anchor guard before rerank |
| `backend/app/grounding/claim_verifier.py` | 56 | Extract numeric/document claims from answers and compare with cited chunks |
| `backend/app/grounding/authority_gate.py` | 98 | Tier A/B/C/D gate — refuse without authoritative source, block unsupported score/doc claims |
| `backend/app/grounding/medical_rows.py` | 100 | Synonym-aware canonical score-row lookup (narrow fallback; mất/thiếu 1 bên tinh hoàn = 3 điểm, TT88 p50) |
| `backend/app/grounding/row_index.py` | 166 | Generic Tier A row index: numeric signature + Vietnamese synonym folding + OCR label display; no invented scores |
| `backend/app/grounding/answer_evidence_selector.py` | 215 | Pure cited-evidence selector + document/page guard for answer citations; never invents document/page |
| `backend/app/grounding/authoritative_answer_selector.py` | 1443 | Pure score-fact lookup (diopter regex requires boundary after `d`) + candidate score-row extraction (incl. hypertension grade rows; score read from cells after the condition cell so a leading empty TT column cannot leak the grade digit; pulse ranges contained in a numeric-only row, HA-subsection rows excluded, conflicting scores fail closed) + row-rule, section topic (Mục I vision term from existing tier-A table chunk), legal-fact, document identity (consolidated replacement + current legal basis), document-scope, exempt-registration prose section (Điều 7 Khoản 2 pattern, conflicting labels fail closed), medical-exam timing (unique date range attached as answer_value when present), enlistment health classes (body must cite circular 105/2023), issuance date (place-anchored page-1 line), vision-score-addition (TT105 p23), and health score-table max (TT105/TT88 scope; TT106 form-list excluded) selection + explicit-document restriction for grounded QA; never invents document/page/topic |
| `backend/tests/test_p14_acceptance_sources.py` | 66 | P14 regression: AC-11 approved-fact fallback, AC-28 deterministic legal-basis identity, AC-35 tier-A Mục I topic; uses real canonical store + real BM25 corpus, no model boot |
| `backend/app/grounding/text_format.py` | 44 | Hard plain-text guard: strip Markdown/ellipsis/placeholder citations, preserve numbers and real citations |
| `scripts/acceptance_run.py` | 487 | 55-question harness with sentence-safe decimal tokens, semantic-hit, repaired `done.answer`, claim-verification + fidelity-gate capture, re-baked point expectation |
| `backend/app/llm/prompt_templates.py` | 72 | Strict legal system + grounded prompt builder with concise answer/citation and plain-text constraints |
| `scripts/apply_authority_tiers.py` | 56 | Attach source_tier/verification_status to processed nodes from canonical DOCX facts |
| `scripts/review_unverified_tables.py` | 100 | Build human review queue for 60 tables without canonical facts, with page evidence images |
| `scripts/setup_model_cache.py` | 39 | Download/pin two HF models into project-local untracked `.cache/huggingface` |
| `scripts/freeze_verification_snapshot.py` | 85 | Freeze hash of processed files, Qdrant points and LM models for a verifiable baseline |
| `scripts/audit_text_fidelity.py` | 142 | Full text audit + owner-attestation awareness (`OWNER_VERIFIED` verdict) |
| `scripts/apply_owner_review.py` | 76 | Apply owner manual sign-off to 709 nodes; records reviewer=owner + reviewed_at, never fakes per-row human review |
| `scripts/resolve_table_debt.py` | 76 | Represent merged/empty cells as `—` with number-lock; 53 tables changed, 57 skipped |
| `scripts/fix_invalid_score_cells.py` | 92 | Correct 6 OCR `9→6` cells from page images + canonical DOCX; add 2 owner-reviewed shifted exceptions |
| `scripts/refresh_benchmark_truth.py` | 64 | Mirror OCR/Gemini benchmark artifacts from current corpus truth |
| `scripts/audit_vector_store.py` | 97 | Gates dense score ≥0.70 and hybrid Top-1 relevance (production path) |
| `scripts/audit_index_consistency.py` | 105 | Chunk/BM25/Qdrant consistency with 3 critical-rule anchors accounted |
| `scripts/review_text_lines.py` | 101 | Build human review queue for 646 high-risk text lines; downgrade TT88 auto-Tier A |
| `scripts/check_qdrant.py` | 43 | Point-count gate; updated 7266→7295 after 2026-12-01 re-bake |

### `backend/app/retrieval/` — Vector + BM25 + rerank

| File | Lines | Role |
|---|---:|---|
| `backend/app/retrieval/hybrid_searcher.py` | 240 | Dense Qdrant + sparse BM25 via RRF; `table_chunks_for(document_id)`; carries `source_tier`/`verification_status`, `superseded_by`/`effective_date` |
| `backend/app/retrieval/reranker.py` | 121 | Cross-encoder; boosts score tables, and first-window table on location questions; model loads lazily and is shared process-wide per (name, device) |
| `backend/app/retrieval/qdrant_client.py` | 144 | Remote Qdrant client with local disk DEGRADED fallback |

### `backend/app/canonical/` — Layer-A fact store (pilot)

| File | Lines | Role |
|---|---:|---|
| `backend/app/models/canonical_fact.py` | 49 | Schema with `evidence_image`, `authoritative_source`, `review_needed`, `needs_human` |
| `backend/app/canonical/__init__.py` | 1 | Package marker |
| `backend/app/canonical/store.py` | 31 | Load + invariants: no fake authoritative, no duplicate id |

### `scripts/canonical` — Pilot fact extraction & audit

| File | Lines | Role |
|---|---:|---|
| `scripts/build_canonical_facts.py` | 165 | Scan all 111 tables, render 200 DPI evidence, parse score rows via `table_structure` + 3 guidance rules |
| `scripts/ingest_docx_facts.py` | 199 | Read VietNamOCR DOCX grid, inherit parent labels for short sub-rows, map tables to doc/page with used-context de-dup |
| `scripts/report_canonical_coverage.py` | 68 | Honest coverage report over 111 tables (DOCX facts / OCR facts / uncovered) |
| `scripts/classify_coverage_gaps.py` | 80 | Classify uncovered tables as score / form / list instead of forcing facts |
| `scripts/audit_canonical_facts.py` | 77 | Local gate over both stores: evidence exists, authoritative needs human decision or trusted DOCX source |
| `scripts/review_canonical_fact.py` | 103 | Human review CLI for flagged rows: agent cannot approve; writes review_decisions.json |
| `scripts/sync_canonical_review_decisions.py` | 151 | P11-00D: copy owner-approved decisions (experiment store) into the runtime store; only when id + value match; `--dry-run` by default |
| `scripts/repair_runtime_store_probe.py` | 74 | One-off repair (2026-12-08): restore the runtime canonical store after an unintended probe write; verifies the 929-fact shape distribution |
| `scripts/build_docx_review.py` | 97 | DOCX-first review-by-exception: auto-accept invariant-passing rows, flag the rest |
| `scripts/benchmark_ocr_engines.py` | 354 | Phase-0 OCR benchmark: page-scoped DOCX reference, number-signature fuzzy match, CER/WER, score-cell, number retention |
| `scripts/derive_corrections.py` | 132 | Derive correction proposals from OCR↔DOCX fact pairs; --apply writes tracked dictionary |
| `data_experiments/qwen3.5-2b/scripts/apply_p14_canonical_batch.py` | 229 | P15: replay owner-signed batch sheet (911 fact / 49 ảnh) → runtime canonical store; dry-run mặc định, guard hash phiếu + sign-off + 911 ID, đóng băng 10 field, idempotent (cây thí nghiệm gitignored) |

### `scripts/` — Corpus-layer rebuild & freshness (P13)

| File | Lines | Role |
|---|---:|---|
| `scripts/correct_processed_text.py` | 404 | Apply corrector v6 to `data/processed/*.json`; dry-run default + `--apply`, backup, NFC, atomic write, report JSON; rewrites only node `content`/`title`/`breadcrumb` (never `metadata`, never `raw_content_backup`); **two number locks** — digit-run multiset (a glued number may be separated but never rewritten) **and** ordered signed values (a sign flip or a reordering is rejected even when the digits are identical); node `title` with `metadata.rule_anchor` is never rewritten (anchor keys are machine ids); dry-run and apply write **separate** evidence files |
| `scripts/rebuild_bm25_index.py` | 143 | Rebuild `data/bm25_index.json` from the current corpus; dry-run default + `--apply`, backup, before/after damage-marker delta report |
| `scripts/patch_signature_timestamp.py` | 203 | P16 (owner 2026-12-10): normalise the e-signature timestamp spacing for the **one** approved node (`thông_tư_105_text_1`); the ingestion number lock rejects the glued `202315` → `2023 15` split, so this single edit is done outside the corrector and the digit-run delta is written to the report instead of being hidden; dry-run default + `--apply`, backup, atomic write, node allowlist |
| `scripts/patch_p12_round3_residual.py` | 240 | P12 round-3 (owner 2026-12-11): apply the owner's 22 corrected texts (parsed from the signed sheet in `drafts/p12/`) to runtime processed + experiment processed + `corpus_clean.jsonl`; only the 22 approved node ids, NFC guard, backup + atomic write + digit-run report; closes the Gate-1 residual item |
| `scripts/finetune/validate_qa_pairs.py` | 276 | P18 pilot: read-only validator for owner-approved QA pairs; CLI reads pairs + `corpus_clean.jsonl` (streamed) + the 55 frozen questions and writes an evidence report only; error codes cover missing fields, bad reviewer/date, fake evidence span, answer not in span, acceptance exact/paraphrase leak (Jaccard 0.8), duplicate pairs, train/val group leak and damaged P16 markers |
| `scripts/finetune/qa_pair_template.json` | 18 | P18 pilot: empty 12-field QA pair template (`pairs` array); agent never fills or signs it — the owner does |
| `scripts/finetune/README.md` | 73 | P18/P19/P20/P21/P23 pilot: 4-step MD review flow (receive sheet → tick `[x]` → sign 3 lines → agent exports); generator/converter CLI flags, family options, batch layout (P18 facts + P20 table rows + P21 needs-human facts), pilot fine-tune pointer, error-code list; agent never ticks/signs |
| `scripts/finetune/build_qa_review_md.py` | 452 | P19/P20/P21: builds a Markdown review sheet of candidate QA pairs. `--source facts` (default): from canonical facts (`--include-needs-human` also accepts unreviewed `needs_human` facts, P21); `--source rows`: mines table rows directly from `corpus_clean.jsonl` (tiers 1/2, zero-padded quantity cells always excluded). Shared: Jaccard ≥0.8 leak filter, duplicate (question,answer) drop, exclusion vs already-delivered/approved pairs AND spans, answer-must-be-in-span evidence rule, split inheritance by sha from approved pairs, train/val/held_out by (`fact_family`,`source_sha256`), `--offset`/`--id-base` batch numbering, dry-run + `--apply` + backup, refuses to overwrite a sheet with ticks (unless `--force`) |
| `scripts/finetune/export_review_md_to_pairs.py` | 169 | P19: exports ONLY `[x] approve` rows to the 12-field JSON; enforces sign-off (reviewer/date/evidence, rejects `agent`/placeholder), atomic write + backup, re-runs the P18 validator and prints `<id>: <code>` |
| `scripts/finetune/prepare_sft.py` | 68 | P23 pilot: sealed SFT prep — writes chat-format JSONL from `split == train` pairs only (337), asserts val/held_out never leak into train, seeded shuffle |
| `scripts/finetune/train_lora_pilot.py` | 183 | P23 pilot: QLoRA (NF4 4-bit, r16/α32) manual loop, prompt-masked loss, NaN-skip guards, cosine LR; smoke mode measures peak VRAM; adapter saved locally (never uploaded) |
| `scripts/finetune/eval_pilot.py` | 131 | P23 pilot: baseline-vs-tuned closed-book eval (val/held_out exact-match + acceptance token-containment); heavy ML imports lazy so metrics stay unit-testable |
| `scripts/finetune/merge_and_convert.py` | 89 | P24 integration: merge LoRA adapter into base (bf16) then convert to GGUF bf16 + quantize Q4_K_M via llama.cpp tools (paths are parameters; command builders pure/testable); serves the merged GGUF only — never uploaded |
| `scripts/rebuild_critical_rules.py` | 204 | Re-upsert the 3 guidance rule nodes + anchors; **idempotent** (keeps existing `order` instead of `max(order)+len(new)+1`) so re-running does not churn the corpus hash |
| `scripts/audit_corpus_freshness.py` | 296 | Gate `corpus-freshness`: compares SHA-256 **content** + **12 behaviour fields** (`source_tier`, `verification_status`, `breadcrumb`, `page_numbers`, …) of processed ↔ BM25 ↔ Qdrant payload (3 rule anchors compared separately), plus the 14 owner-approved OCR damage markers across all three layers; reports which store was audited (`qdrant_store`) |
| `scripts/refresh_canonical_conditions.py` | 248 | Refresh the runtime canonical store's `condition` field from the corrected corpus; dry-run default + backup, frozen-field guard, skips owner-approved facts (`authoritative` or `reviewer != agent`), idempotent |
| `scripts/appendix_fidelity_core.py` | 748 | P48: pure appendix-table helpers (no file I/O) — split a markdown text into table **runs** (header + separator + rows, and the runs whose header is directly followed by the rows: TT105 p25 has such a table and a parser that only starts at a separator drops 25 point values from it (26 on the whole page)), select the score column with the **same rule as the ingestion pipeline** (`app.ingestion.table_structure`: scan every table line of the block for the first hint cell — `Điểm`/`Điêm`/`Diêm`/`Dié`/`Diểm` — not only the header row), report the runs whose score column or separator is missing, compare score cells (only real point values; the values are canonicalised before the comparison, so `6.` = `6` and `4 - 5 - 6` = `4-5-6`), block coverage, number delta with the corpus-audit number rule (`4T` ≠ `4`), and the **row-level** comparison (`compare_scored_rows`): the row identity is **(TT, occurrence)** — the TT number alone is not unique — so a score moved to another row, or swapped between two rows of the same TT (`duplicate_tt_ambiguous`), is reported instead of cancelling out |
| `scripts/audit_appendix_fidelity.py` | 790 | P48 gate `appendix-fidelity`: read-only audit of TT105 PDF pages 23-49 — per page the logical-table count (corpus table nodes + fragment groups vs VL table runs; table nodes are joined with a blank line so two tables of one page stay two runs), score-column drift (raw cells vs real point values), **row-level drift** (TT groups missing / mismatched / ambiguous / extra), the runs whose score header or separator could not be recognised, TT88 cross-check (tier A: rows found, name hits, score candidates) with the metric semantics spelled out in `metric_semantics`, and the page status — `ADOPTED` only when **every** score-bearing VL block of the page is carried by an adopted node (`adopted_blocks == scored_blocks`) **and** the drift is empty on both sides; `--strict` fails only on a real regression (approved manifest sha256 mismatch, an adopted page losing ADOPTED, an adopted node whose content changed against the signed baseline `docs/quality/appendix_fidelity_baseline.json` (v3: every measured page listed, adoption invariant per ADOPTED page), a baseline whose page set differs from the measured pages or whose invariant broke, or a baseline whose digest does not match the one pinned in `kit.config.json`); `--write-baseline` regenerates the signed baseline and prints the digest to pin |
| `scripts/patch_p48_node_level_appendix.py` | 762 | P48: adopt PaddleOCR-VL appendix text at **table-block** level from the signed manifest `docs/quality/appendix_table_adoption.json` (one entry per logical table, not one entry per PDF page); dry-run default validates every pending entry against the real corpus and prints what the owner would sign; `--apply` writes runtime/experiment/clean layers as **one transaction**: every layer is staged first, the schema of the three layers is validated (the clean layer keeps `hierarchy_path` as a list), the adopted target must be present in all three layers, then the files are committed — a write failure on any layer restores **every** committed layer from the backup — and the run exits **1** on a refusal, **2** when a manifest entry is still unsigned by the owner; refuses entries whose status is not `approved`, refuses a missing `owner_ruling_ref`, refuses a mismatched `content_sha256`, refuses a `vl_source` that is not the VL reference of the entry's page, refuses a target node that lives on another page or in another document, refuses multi-separator blocks (gate `score-review`), refuses unsupported actions, refuses the protected Mục III evidence (`thông_tư_105_table_p49`, `text_1068`, `text_1069`) for both replace and drop, refuses an entry that drops its own target, keeps the number-lock of `raw_content_backup` unless the entry explicitly resets the rectification flag, and inserts the new node where the replaced fragment was (reading order of the PDF) |

| `scripts/patch_p69_text_nodes.py` | 560 | P69: patch the **content** of single corpus nodes that carry OCR mojibake, using the clean PaddleOCR-VL-1.8 page as the replacement source; dry-run is the default, `--apply` writes; a lot is applied only when the owner signed it in `docs/quality/p69_text_patch_manifest.json` (`status=approved` + `owner_ruling_ref`); every entry asserts `old_content_sha256` in each declared layer (an id that drifted between runtime/experiment/clean is refused), the **number-lock** keeps every number identical, the **marker-lock** refuses a candidate that still carries a mojibake marker, the provenance check requires the new text to be literal in the VL page, only `content` (plus `source_sha256` of the clean layer) is written — id/page/breadcrumb/title/metadata are never touched, table nodes need `--allow-table` and a valid table shape, all layers are written in one transaction with a backup in `data/_backup/p69_<lot>_<stamp>/`, the tool is idempotent and writes the report `data/exports/analysis/p69_patch_<lot>.json`; `--ruling-sheet` renders the owner signing sheet; **P71.2** adds `--batch <document_id>` (applies every **signed** lot of one document, **one transaction + one backup per lot**, stops the batch at the first refused lot, writes `data/exports/analysis/p71_patch_<DOC>_batch<N>.json`) and `--resume` (skips the lots whose content is already applied); a lot with `status=approved` but an empty `owner_ruling_ref` is **refused**, never skipped silently |
| `scripts/build_p69_lot_registry.py` | 270 | P69: read-only scan of the runtime corpus for mojibake nodes (P63 marker set), align each node against its VL-1.8 page with a **token-level** repair (keeps the node length and every number), group the nodes into deterministic lots (document + page cluster + risk class, ≤5 nodes per lot, ≤2 for tables) and write the pending manifest `docs/quality/p69_text_patch_manifest.json`, the owner-facing `lot_registry.md` and the report `data/exports/analysis/p69_lot_registry.json`; the agent never marks a lot as approved |
| `scripts/check_python311_compat.py` | 220 | P70: read-only guard against syntax the CI interpreter (Python 3.11) rejects while the dev machine runs 3.12 — scans `scripts/`, `backend/tests/`, `backend/app/` through the **AST** (3.12 tokenizes an f-string into `FSTRING_*` tokens, so a tokenizer-only scan finds nothing) and reports `fstring-backslash`, `fstring-quote-nesting`, `fstring-nested` (a nested f-string that reuses the outer quote), `pep695-type-alias`, `pep695-type-params` and plain `syntax-error`; a UTF-8 BOM is stripped first (Python accepts it, `ast.parse` does not); exit 0 clean · 1 findings · 2 usage error; writes `data/exports/analysis/python311_compat.json`; gate `python311-compat` |
| `scripts/audit_garble_scope.py` | 400 | P70: read-only measurement of the **real** OCR-garble scope — compares every runtime node with the clean PaddleOCR-VL-1.8 page of the same document/page in four layers (A marker set P63, B1 wrong diacritics, B2 missing diacritics, C merged words / letters outside the Vietnamese alphabet) and grades every finding `confirmed` / `ambiguous` / `unaligned`; two gates keep the numbers honest: a word whose exact spelling occurs in the document vocabulary is a real word (folding otherwise collapses `NAM`/`năm`, `chung`/`chứng`), and a candidate is only `confirmed` when the surrounding words line up (so `CỘNG` is not silently matched with the unrelated `công`); the VL page itself is not perfect, so words on a page that still carries a P63 marker are not used as candidates; writes `docs/quality/p70_garble_scope.json` (tracked summary), `data/exports/analysis/p70_garble_scope.json` (full detail) and `drafts/plans/121726_50_draft/garble_scope.md`; never touches the corpus, the index or the P69 manifest |
| `scripts/build_p71_garble_lots.py` | 571 | P71: turns the **confirmed** garble scope of P70 into **pending** G1 lots — reads the audit export (or rebuilds it in memory), uses only `confidence=confirmed` findings, repairs **token level** (only the confirmed words are replaced; the node keeps its length and structure) and refuses a candidate that fails one of the three locks (number-lock, marker-lock, provenance: the patched text must be a literal fragment of the VL-1.8 page) or that still carries a confirmed finding; tier D (medical point tables) and table nodes are never patched; a layer whose current text differs from the runtime text (the two OCR bakes differ, trap §52) is left alone and reported; writes the pending manifest `docs/quality/p71_garble_patch_manifest.json` (same schema as P69, `status=pending`, owner signs it), the owner-facing `docs/quality/p71_lot_registry.md` and the report `data/exports/analysis/p71_lot_registry.json`; never touches the corpus, the index or an existing manifest |
| `scripts/p71_shadow_retrieval_gate.py` | 396 | P71: **offline shadow gate** for the frozen 78-question acceptance set (owner ruling P71.D2) — replays the production retrieval of every question (hybrid dense top-**60** (`max(top_k*4, 50)`, the real searcher limit — trap §95) + BM25 top-30 → RRF → top-15 → `apply_document_page_guard` → `apply_page_anchor_guard` → `restrict_to_documents` → cross-encoder rerank top-5 → medical-query augmentation) and captures the global dense list, the candidate pool, the final context (id + sha256 of the content + breadcrumb + page) and the **deterministic rule answer** (the service runs with a stub router, so the rule paths are computed exactly and the LLM path is detected instead of called); `compare` flags a question when the rule answer changed (rule-based questions) or the final context changed (LLM questions) — an unchanged context means an unchanged prompt, therefore the acceptance diff must stay empty; the global dense list is captured because a patched chunk that enters it can push a chunk of another document out of the pool; `compare --current <capture.json>` compares two saved captures without replaying the pipeline again; the gate never calls the LLM and never writes the corpus |
| `scripts/p71_rollback_lots.py` | 195 | P71: **surgical rollback** of selected lots — the patch tool writes one *full-file* backup per lot, so restoring such a file would undo every lot applied before it; this script instead restores only the nodes of the selected lots to the content of their own backup, in the corpus layers declared by `expect_in_layers` (runtime, experiment, clean — including the `source_sha256` of the clean record; a node that exists in one layer only is restored in that layer, trap §96); every other patched node stays patched; writes the report `data/exports/analysis/p71_rollback_lots.json`; `--dry-run` reports what would be restored |

## Data & Benchmarks State (Milestone 1)
- `data/raw/`: 5 original legal PDFs (287 pages).
- `data/processed/`: 5 structured JSON corpora, 6.801 nodes, 111 Markdown tables (100% rectified).
- `data/bm25_index.json`: 7.335 chunk (rebuilt 2026-12-09 from the corrector-v6 corpus).
- `data/qdrant_db/`: 7.338 point = 7.335 chunk + 3 guidance rule anchors (re-embedded 2026-12-09, `multilingual-e5-small` on CPU).
- `data/benchmarks/ocr_comparison/`: Benchmark metrics (`qwen3_vl_4b_report.json`, `benchmark_summary.json`).

## Conventions
- Line counts: total lines (`len(Path(f).read_text(encoding="utf-8").splitlines())`)
- Numbers use dot thousands-separators: "5.670" = 5670
