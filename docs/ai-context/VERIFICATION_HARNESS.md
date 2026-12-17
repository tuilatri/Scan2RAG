# VERIFICATION_HARNESS — Scan2RAG proving behavior

This document defines the minimum verification standard for agent work that changes behavior. It adapts the “verification first” pattern learned from Lauren Tan / pstack, without importing Cursor-only tooling.

---

## 1. Core rule

Before an agent reports done, it must show evidence from a real artifact or a real command.

Acceptable evidence:

- acceptance JSON summary
- corpus audit output
- retrieval/citation report
- notebook execution output with `generated_at`
- specific pytest output with counts
- rendered table/chart evidence for user-facing claims

Not acceptable as sole proof:

- “the code compiles”
- “the unit tests pass” when the change affects a domain behavior not covered by the test
- “the model says it is correct”
- “the output looks likely”

---

## 2. Required verification levels

| Change type | Minimum verification |
|---|---|
| OCR / ingestion / preprocessing | OCR audit + corpus audit + affected acceptance IDs |
| VLM / table rectification | VLM report + remediation count + affected acceptance IDs |
| chunking / structure | index consistency + corpus freshness + chunk audit + citation checks |
| hybrid retrieval / reranking | retrieval audit + acceptance local run + citation doc/page |
| corpus text / index rebuild | corpus freshness + index consistency + vector audit + acceptance 3-run |
| canonical facts / eligibility | domain verifier + tests + acceptance local run |
| deterministic answer selector (new trigger/fallback) | 3-run acceptance with identical per-question metrics + citation doc/page evidence for the affected AC IDs + `detect_changes` |
| experiment/model comparison | acceptance 3-run or explicit variance-safe statement |
| read-only comparison layer (VL-1.8 panel) | endpoint probe (200 / 404 / traversal) + frontend test + acceptance 2-run with 0 metric/provider/citation diff vs the pre-change baseline |
| read-only measurement of the corpus (audit / scope report) | the audit itself must be deterministic (two runs → identical), read-only (corpus bytes unchanged) and spot-checked by hand on a random sample before the number is shown to the owner; no acceptance run is needed because nothing in the corpus, the index or the retrieval changes |
| docs/report-only | doc-truth + metric evidence checker |

### 2.1 Corpus-layer freshness gate (`corpus-freshness`)

`audit_index_consistency` chỉ so **count + id + required field** nên không nhìn thấy index cũ hơn corpus. Gate `corpus-freshness` (`scripts/audit_corpus_freshness.py`) so **nội dung + 12 field quyết định hành vi** của ba lớp:

1. `data/processed/*.json` (chunk hóa lại bằng `SemanticLegalChunker`)
2. `data/bm25_index.json` (chunk của index từ động)
3. payload Qdrant (3 rule anchor được tách riêng vì payload mang *node* text, không phải chunk copy)

Field được so: `content`, `breadcrumb`, `document_id`, `document_name`, `is_table`, `page_numbers`, `is_superseded`, `is_consolidated`, `source_tier`, `verification_status`, `superseded_by`, `effective_date`.
**Chuẩn hoá phải giống hệt ingest script**: `source_tier` mặc định `"B"`, `verification_status` mặc định `"pending_signoff"`, `is_consolidated` đọc từ `metadata` (chunk) ↔ top-level (payload) — lệch chuẩn hoá sẽ báo drift giả.

Fail khi: tập `chunk_id` lệch, nội dung chunk lệch SHA-256, **bất kỳ field nào trong 12 field lệch** (`bm25_field_drift` / `qdrant_field_drift`), anchor trỏ chunk không tồn tại, hoặc còn sót lớp hỏng OCR owner đã duyệt (P11/P12).

Giới hạn đã biết (ghi rõ, không giấu): gate so **payload text**, không re-embed để chứng minh vector khớp text (việc đó do gate `vector-audit` đảm nhiệm); gate audit store mà `LegalVectorStore` resolve được (remote nếu còn sống, nếu không thì local disk) và báo rõ trong summary qua `qdrant_store`.

**CI**: gate cần artifact gitignore (`data/processed/`, `data/bm25_index.json`, `data/qdrant_db`) → CI skip `corpus-freshness` (tổng **10** gate bị skip, **5** gate chạy). Thêm gate mới mà quên `--skip` trong `.github/workflows/ci.yml` → CI đỏ (trap §51).

Rule bất biến cho mọi lần rebuild: **thứ tự bắt buộc** là

```
ingest → fix_medical_table_columns → rebuild_critical_rules → correct_processed_text
       → rebuild_bm25_index → ingest_chunks_to_qdrant → rebuild_critical_rules (upsert anchor)
```

Sai thứ tự (ví dụ rebuild index rồi mới chạy `rebuild_critical_rules`) sẽ tạo drift nội dung và gate sẽ đỏ.

Thứ tự này chỉ đồng bộ **3 lớp trên cùng một bake OCR**. Runtime corpus (`data/processed/`, bake 12/01–12/03) và corpus thí nghiệm (`data_experiments/.../data/processed/`, bake 12/05) là **hai bake khác nhau** — 2794/6790 node chung lệch text nguồn (trap §52). Mọi tuyên bố "corpus = output owner duyệt" phải nói rõ bake nào.

---

## 3. Deterministic domain verifier

The project-specific deterministic verifier lives at:

- `scripts/evaluation/verify_domain_behavior.py`

It checks:

- local artifacts exist
- BMI boundary helper behavior
- refractive-distance boundary helper behavior
- acceptance artifacts include required metric fields
- acceptance exports do not contain fabricated missing values
- report claim metadata links exist when checked by a later scope

Run from repo root:

```powershell
backend\.venv\Scripts\python.exe scripts\evaluation\verify_domain_behavior.py
```

The script must exit non-zero on FAIL. It prints `MISSING ARTIFACT` when local data is unavailable and must not convert that into PASS.

---

## 4. Evidence bundle for larger changes

For a feature/fix that spans multiple files or components, the final report must include:

- changed files
- commands run
- exit code
- key output lines
- affected acceptance IDs
- artifact paths
- `generated_at` for any newly generated report
- whether old metrics changed and why

---

## 5. Skill integration

Repo-local skill:

- `.claude/skills/scan2rag-domain-verifier/SKILL.md`

The agent should load that skill when the task touches:

- OCR/VLM/table extraction
- retrieval/citation quality
- canonical facts/eligibility
- experiment model/evaluation

---

## 6. Hardware guardrail

For 4GB VRAM machines:

- Do not run OCR/VLM retraining/ingestion concurrently with local LLM serving when unnecessary.
- Do not co-load multiple large local models unless the model list has been verified to fit.
- Prefer sequential model phases and record which model was loaded during a run.

The verifier does not enforce hardware state, but generated comparison reports must record model phase when model behavior is involved.

---

## 7. Do not

- Do not edit answer keys to pass a metric.
- Do not create a “verification” script that always exits 0.
- Do not claim PASS when an artifact is missing.
- Do not weaken thresholds to make a milestone look green.