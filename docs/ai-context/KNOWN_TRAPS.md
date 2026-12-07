# KNOWN_TRAPS — Scan2RAG

> Pitfalls already hit — record them so they never repeat. Format: ## N. trap name + explanation + fix.

## 1. 4GB VRAM Out Of Memory (OOM) trap
- **Symptom**: CUDA out of memory error when running OCR, Embeddings, and Local LLM simultaneously.
- **Root cause**: RTX 3050 Ti has only 4GB VRAM. PaddleOCR + BGE-M3 + LLM loaded in memory exceeds capacity.
- **Fix**: Phase execution: run Ingestion (OCR + Embedding) offline; free memory before starting Serving (LM Studio LLM). In LM Studio, restrict local model to Qwen2.5 1.5B/3B quantized Q4_K_M with partial GPU offloading.

## 2. Medical Classification Table structure break in OCR
- **Symptom**: Line-by-line OCR scrambles row-column association in Annexes (Thông tư 105 health criteria tables).
- **Root cause**: Multi-column table layout not preserved by naive horizontal OCR scanning.
- **Fix**: Use layout parsing (Docling / Table Transformer) to convert tables into Markdown/HTML tables before chunking, and utilize human-in-the-loop validation for crucial medical tables. Sau remediation 1B: `scripts/fix_medical_table_columns.py` dời ô điểm sang cột `Điểm` và khôi phục số từ `raw_content_backup` — auditor `shifted_score_cells` giảm **355 → 24**; 24 ca có nhiều điểm trong cùng hàng được ghi `data/exports/score_collision_report.json` để review. Sau 1B-review: 24 quyết định nằm ở `docs/quality/score_collision_decisions.json` (có `reason/reviewer/timestamp`); auditor đếm `reviewed_exceptions=24` và `passed=true` — **ngoại lệ có tên, không nới ngưỡng**. Gate `score-review` trong `kit.config.json` ngăn verify xanh giả.

## 3. Statutory Supersession / Temporal Collision
- **Symptom**: LLM cites obsolete regulations from TT 105 instead of amended rules from TT 106.
- **Root cause**: Naive similarity search retrieves both documents without version context.
- **Fix**: Primary search targets Consolidated Document (VBHN 88); tag chunks with `is_superseded` and `effective_date` metadata.
- **Cập nhật 2026-11-26**: compare graph có node `resolve_versions` — gắn ngày hiệu lực từ `SemanticLegalChunker.OFFICIAL_EFFECTIVE_DATES` (corpus `effective_date` hiện `None` cho mọi node), ghi chú TT105 bị TT106 thay thế và ưu tiên VBHN 88. Chưa sửa corpus/retrieval toàn cục. ⚠️ `document_endpoints.py:31` ghi TT88 = `2023-12-31`, khác chunker (`2024-12-24`) — chưa đối chiếu trong đợt này.

## 4. Toy Test vs Real Corpus Safeguard Trap
- **Symptom**: Safeguard pass 100% in unit tests but lets 7/13 tables lose numbers in production corpus.
- **Root cause**: Mock test used a toy 4-number list `["1", "2", "3", "4"]`. Dropping 1 number is a 25% drop (caught by 10% tolerance). But in real TT 105 tables with 48 numbers, dropping 1-4 numbers is <= 8.3% drop (silently bypassed).
- **Fix**: Zero tolerance number invariant with `collections.Counter(orig) == Counter(rect)` (0% drop, 0% added). Unit tests MUST include realistic fixtures with >=40 numbers, diopters, `%`, and military grades (`1T-6T`).

## 5. Silent Metadata Contract Drift
- **Symptom**: Audit script reports "0 safeguard breaches" even when data has errors, or fails to detect rectified tables.
- **Root cause**: Free-form dictionary keys (`dict.get("key")`) drifted between generator (`vlm_rectified`) and auditor (`rectified_by`), causing silent bypass.
- **Fix**: Enforce Pydantic schema (`TableMetadata`) with typed models and mandatory `corpus-audit` gate inside `kit.config.json`. Sau 1C: BM25 JSON rebuild dùng `LegalChunk.model_dump()` (16 field) và gate `index-consistency` so sánh chunker/BM25/Qdrant (7.259/7.259/7.259), point id `1..N`, 0 breadcrumb `> DOCUMENT`, `superseded_by`/`effective_date` đầy đủ — contract drift bị khóa bằng gate, không phải bằng convention.

## 6. Self-Reported Zero Trap in Auditors
- **Symptom**: `ocr_vision_auditor` báo `shifted_score_cells: 0, score: 100.0, passed: true` dù corpus có hàng trăm ô điểm nằm sai cột; `audit_processed_data.py` bỏ qua number-lock cho bảng HITL nên `thông_tư_105_table_p24` / `thông_tư_88_table_p30` đổi `9 → 5` vẫn in "0 safeguard breaches".
- **Root cause**: Counter khởi tạo rồi không bao giờ tăng; nhánh `hitl_rectified` bị tách khỏi phép đối soát `Counter(orig) == Counter(rect)`; header OCR lỗi (`Diểm` thay vì `Điểm`) làm detector bỏ sót cả bảng.
- **Fix**: Đếm `shifted_score_cells` từ dữ liệu thực (loại cột `STT`, xử lý header mờ), trừ điểm và giữ `passed=false`; áp `check_number_lock(raw_backup, content)` cho mọi bảng đã rectify, kể cả HITL. Không bao giờ nới ngưỡng để gate xanh.
- **Caveat sau 1B-review**: ảnh scan `data/exports/review/thông_tư_88_p30.png` xác nhận dòng "+ Nếu ở 2 bên mắt" có điểm **6** (không phải `9` của backup lẫn `5` của script hardcode). Giá trị đã được re-baseline ở cả `content` và `raw_content_backup` kèm `score_review_*` audit trail → `invalid_score_cells=0`, number-lock vẫn PASS. Không tự đổi số khi chưa có ảnh scan.

## 7. Fail-Open Auth & Internal Error Leak
- **Symptom**: `verify_api_key` trả về sớm khi env key rỗng; 5/8 endpoint business không có dependency auth; exception handler trả `str(e)` cho client; không có rate limit → public API đốt token cloud / tải PDF 57 MB.
- **Root cause**: dev convenience mode được dùng làm mặc định production; CORS từng cho phép `*` kèm credentials; lỗi được serialize trực tiếp từ exception.
- **Fix**: fail-closed (`ENVIRONMENT=production` luôn yêu cầu key; dev override phải `ALLOW_UNAUTHENTICATED_DEV=true`), auth cho mọi route trừ `/health`, `verify_api_key_query` cho iframe PDF, rate limit middleware theo IP, redact lỗi + `logger.exception`. Gate `security-audit` kiểm tra ma trận 8 route, CORS explicit, middleware và fail-closed — không xanh giả (đã sửa lỗi traversal `_IncludedRouter`).

## 8. Benchmark Artifact Tự Nhận PASS
- **Symptom**: `qwen3_vl_4b_report.json` ghi 59/111 và model đơn trong khi corpus có 111/111 (59 Qwen + 52 Gemini); `gemini_auditor_report.json` nhận "1:1 Direct Ground-Truth Cross-Check" dù không script nào sinh; RAGAS ghi `"status":"PASS"` trước assert và tự cộng điểm cho `out_of_scope`; M3 `overall_passed` bỏ qua `citations_under_1s=false`.
- **Root cause**: artifact được viết tay/kế thừa schema cũ; script ghi file trước khi assert; auto-hit làm metric phình; thiếu gate đối chiếu artifact↔corpus↔code.
- **Fix**: script sinh report từ corpus (`check_number_lock`, đếm theo `rectified_model`), Gemini report chỉ nói numeric audit, RAGAS assert trước write + `refusal_hit`, migration giữ measurement cũ nhưng đánh dấu `schema_version:2/migrated_from_legacy`, M3 `overall_passed` tính cả citations latency. Gate `benchmark-truth` check schema/status/metric/count/claim — có negative test chống xanh giả.

## 9. Acceptance Metric Lệch Wording Từ Chối
- **Symptom**: Cloud AC-46/50 báo MISS dù answer đã từ chối ("không chứa...", "không quy định..."); sau khi thêm rule 5 vào prompt, AC-47/48/49 lại MISS vì model dùng câu "nằm ngoài phạm vi...". `doc_hit` từng dùng `all()` nên hiểu allowlist là bắt buộc mọi doc.
- **Root cause**: `REFUSAL_MARKERS` là danh sách cụm cố định, không theo kịp wording của system prompt; phép so sánh allowlist sai thành `all`.
- **Fix**: marker gồm `không chứa`, `không quy định`, `ngoài phạm vi`,...; `doc_hit` dùng `any()`; khi đổi câu từ chối trong prompt phải đổi marker + re-grade report cũ (`regraded_at`). Không dùng marker để cho qua câu có số liệu thật.

## 10. LangGraph Verifier Coi Số Trang Là Hallucination
- **Symptom**: 4/5 câu compare verify FAIL, `unsupported_numbers` gồm `16/18/50/72/74` — toàn số trang trong citation.
- **Root cause**: `evidence_text` chỉ gồm `content` của chunk, thiếu `page_number`/`breadcrumb` mà LLM thực sự thấy trong prompt.
- **Fix**: `verify_answer` đưa metadata chunk vào `evidence_text`; regression test `test_citation_page_number_is_not_flagged_as_unsupported`. Số `6` còn lại của AC-41 là unsupported thật → giữ FAIL, không ép passed.

## 11. Cross-Encoder Đẩy Bảng Điểm Ra Khỏi Top-K
- **Symptom**: `citation_page_hit` 17/22; AC-11/20 có đúng chunk bảng (`is_table=True`, trang 23/29) ở top-15 nhưng bị đẩy khỏi top-5.
- **Root cause**: cross-encoder chấm prose cao hơn bảng đã linearize, dù bảng là nguồn điểm số authority.
- **Fix**: `rerank` cộng `+2.0` cho chunk `is_table` có "điểm" khi query chứa `bảng`/`phụ lục`/`điểm`; subset page 3/8 → 5/8, full 17/22 → 19/22. AC-25/35 vẫn miss vì chunk đúng không nằm top-15 → defer, **không nới expectation trang**.

## 12. Rule Prompt Không Chặn Được Local Model Nhỏ
- **Symptom**: Dù `STRICT_LEGAL_SYSTEM_PROMPT` rule 5 liệt kê rõ "đặt vé máy bay, chỉ số IQ", Qwen2.5-1.5B vẫn bịa quy trình đặt vé và công thức IQ gán cho TT88 (AC-48/49).
- **Root cause**: Model 1.5B không tuân system prompt dài; không có guard deterministic trước khi gọi LLM.
- **Fix**: Giữ rule (cloud tuân và trả đúng câu từ chối), ghi defer cho local; đề xuất guard deterministic hoặc nâng local model. Không đổi expectation để che lỗi.
- **Cập nhật mốc 3**: đã có `app/guards/scope_guard.py` — chặn trước retrieval, trả SSE `scope_guard` (~5–17ms), 5/5 câu ngoài phạm vi; in-scope không bị chặn nhờ `IN_SCOPE_HINTS` ưu tiên.

## 13. detect_documents Đệm Văn Bản Gây Lọc Nhầm
- **Symptom**: Khi hỏi "Bảng phụ lục ... của VBHN 88?", table fallback lấy cả chunk của TT105 rồi lọc ra trang 23 → sai document.
- **Root cause**: `detect_documents()` thêm `FALLBACK_DOCS = (TT105, TT106)` để đủ 2 văn bản; không phải token có trong câu hỏi.
- **Fix**: Khi cần filter theo văn bản, dùng trực tiếp `DOCUMENT_TOKENS` khớp với query, không dùng detect_documents đã đệm.

## 14. Compare Graph Thiếu Chunk Bảng → Verifier Flag Số Thật
- **Symptom**: AC-41 `unsupported_numbers={'6'}` dù answer chỉ nói thang điểm 1–6; evidence toàn chunk prose.
- **Root cause**: `retrieve_for()` lấy 15 chunk rồi rerank, chunk bảng bị đẩy; `verify_answer` chỉ thấy chunk đó nên coi `6` là hallucination.
- **Fix**: `retrieve_for()` nối `table_chunks_for(document_id)` khi sub_query có `bảng/điểm/cận thị/thị lực` → AC-41 verified, LangGraph 5/5. Không ép `passed=true`.

## 15. Bảng Nhiều Trang — Model Chọn Trang Tiếp Theo
- **Symptom**: AC-25 sau khi có đúng chunk vẫn trả "trang 34" dù bảng bắt đầu ở trang 29.
- **Root cause**: Bảng phụ lục trải 29–34+; reranker đưa nhiều `_w1` của các trang tiếp theo vào top-5, model chọn sai.
- **Fix**: Với câu hỏi "trang nào", lọc candidates về **trang nhỏ nhất của đúng văn bản** trước khi rerank → AC-25 trả 29. Không nới expectation cho mọi trang.

## 16. Payload `superseded_by` Rỗng — Chat Nhầm Văn Bản Cũ
- **Symptom**: AC-29 hỏi "TT105 còn hiện hành hay đã bị sửa đổi?" → cả local lẫn cloud trả "TT105 là văn bản hiện hành", bỏ qua TT106.
- **Root cause**: `effective_date` có trong payload Qdrant nhưng `superseded_by=None` cho mọi chunk; compare graph có map tĩnh, prompt chat thì chỉ nhận nội dung chunk.
- **Fix**: `hybrid_searcher` chuyển `superseded_by`/`effective_date` vào chunk; `qa_service._append_version_notes()` nối block hiệu lực sau `build_qa_prompt` (giữ nguyên function dùng chung có impact HIGH) với map tĩnh `TT105 → TT106`. Không sửa expectation; AC-29 pass cả 2 mode.

## 17. Milestone 1 "Pass" Là Tự Nhất Quán, Không Phải Đúng Ảnh Scan
- **Symptom**: Audit báo 111/111 tables, 0 number-lock breach, score 100.0; nhưng 2 câu hỏi thực tế bị từ chối dù corpus có rule.
- **Root cause**: `111/111` là flag `vlm_rectified` tự gán khi number-lock qua; Gemini report tự nhận "numeric only, no visual comparison"; 24 ô điểm lệch cột được "review" bởi `reviewer=agent`, 19/24 dùng `raw_backup_match`, và re-baseline `9→6` sửa cả backup → number-lock tự chứng. Rule trọng yếu bị tách thành 2–3 fragment/page (hướng dẫn `text_48/49`, `text_142/143/144`).
- **Fix**: `scripts/rebuild_critical_rules.py` trích trọn rule từ PDF text layer, upsert 3 point có `rule_anchor`; mọi fact phải có `evidence_source`, `needs_human`. Không tin flag VLM làm bằng chứng y khoa.

## 18. Không Có Graph Dữ Liệu — Chỉ Có LangGraph Control-Flow
- **Symptom**: Có rule + bảng điểm + rule loại 1–3 trong corpus nhưng LLM vẫn từ chối; `/query/compare` có verify còn chat thì không.
- **Root cause**: `LegalChunk` không giữ `node_id`/`parent_id`; payload Qdrant không có parent; retrieval chỉ filter `document_id/is_superseded/is_table`; LangGraph graph là control-flow và chỉ chạy ở `/query/compare` — chat đi `/query/stream → GroundedQAService`.
- **Fix**: `backend/app/graph/corpus_graph.py` + `scripts/legal_rule_edges.json` resolve typed chain (rule → exception → score row → eligibility) vào đúng chat path; `claim_verifier` check required claims. **Không sửa `chunk_document` (CRITICAL) hay `_has_table_intent` (HIGH)** — thêm method mới thay thế.

## 19. Backup Tự Chứng Không Phải Bằng Chứng Ảnh
- **Symptom**: `score_collision_decisions.json` có 24 entry nhưng `reviewer:"agent"`, 19/24 `evidence:"raw_backup_match"`; re-baseline `9→6` sửa cả `raw_content_backup` → number-lock PASS dù không đối chiếu scan.
- **Root cause**: Gate chỉ so `content` với `raw_content_backup` (cùng nguồn tự gán), không so với ảnh PDF gốc.
- **Fix**: Layer A (`scripts/build_canonical_facts.py`) render ảnh 200 DPI làm `evidence_image`; `CanonicalFact` có `needs_human:true`, `authoritative:false` mặc định; `audit_canonical_facts.py` FAIL nếu thiếu ảnh hoặc authoritative khi chưa có người duyệt. Pilot 30 fact + 3 rule, **không có fact nào authoritative**.

## 20. Agent Tự Duyệt Là Giả
- **Symptom**: Muốn "có người duyệt" nhưng script sinh fact lại tự gán `reviewer:"agent"`, `authoritative:true` — tức tự chứng.
- **Root cause**: Không có phân biệt giữa người tạo artifact và người phê duyệt; gate cũ chỉ check evidence file tồn tại.
- **Fix**: `review_canonical_fact.py` từ chối `reviewer == "agent"` khi `--approved`, bắt `--evidence-checked`, ghi `review_decisions.json`; `audit_canonical_facts.py` fail mọi authoritative thiếu decision hợp lệ. A2: 1.166 entry, 0 authoritative.

## 21. Parser Lấy Số TT Làm Điểm
- **Symptom**: Fact `_001`, `_008`, `_012`, `_016` ở TT105 p23 lấy giá trị `1/2/3/4` từ cột `TT` của dòng tiêu đề, tạo ra "Thị lực = 1", "Viễn thị = 3", "Loạn thị = 4".
- **Root cause**: Parser cũ lấy **ô số đầu tiên trong dòng**, không đọc header `Điểm`.
- **Fix**: `table_structure.py` tìm cột có header `Điểm/Diểm/Dim`, bỏ dòng có ô điểm rỗng. Số fact giảm 1163→884, bảng có điểm 88→48 — ít hơn nhưng sạch hơn. DOCX importer dùng cùng nguyên tắc.

## 22. Placeholder Số Va Chạm & Bảng Giống Hệt Map Nhầm
- **Symptom**: Corrector biến `105/2023` thành `__NUM__NUM__...`; importer map bảng viễn thị của TT88 vào TT105 p23 vì hai bảng giống hệt.
- **Root cause**: Token `__NUM1__` là tiền tố của `__NUM10__`; `find_table_context` lấy canonical fact đầu tiên khớp, không loại context đã dùng.
- **Fix**: Dùng `__SCAN2RAG_NUMBER_{n}_END__` + restore ngược; `find_table_context` nhận `used_contexts` và cộng điểm theo `(doc,page)`. Pre-import `torch` trước `paddleocr` để tránh `shm.dll WinError 127`.

## 23. Từ điển sửa lỗi bị gõ nhiễu chính output OCR
- **Symptom**: `correction_dictionary.json` ban đầu chứa `thềElực`, `viềE thềE`, `mức đềE` — chính là lỗi PaddleOCR cần sửa; benchmark protected vẫn 0/3.
- **Root cause**: Viết dictionary bằng cách copy preview OCR thay vì gõ giá trị đúng; `correct()` cũng lookup key hoa/thường nên `Bnh tt` không khớp `bnh tt`.
- **Fix**: Viết lại dictionary UTF-8 sạch, `_LOOKUP` lowercase, fallback `extract_score_rows_from_text` cho điểm đứng dòng riêng. Score-cell tăng 0→22/77; protected vẫn là gap do PaddleOCR băm dấu.

## 24. OCR "mục đ" Không Phải "mức đ"
- **Symptom**: Rule "viễn thị các mức độ" không phục hồi dù đã có cặp `mức đ → mức độ`.
- **Root cause**: PaddleOCR gõ **mục** (`u+1EE5`), không phải **mức** (`u+1EE9`); soi bằng codepoint mới thấy. Ngoài ra phrase có số (`loại 1, loại 2`) bị mask số trước khi sửa.
- **Fix**: Thêm `mục đ → mức độ`, chạy toàn bộ dictionary ở phrase pass trước khi mask số, thêm identity pair để không áp lặp (`độộộ`). Protected phrase đạt **3/3**.

## 25. Benchmark Đếm Cả Dòng Ngoài Trang
- **Symptom**: `score_cell_accuracy` báo 0.2857 dù phần lớn reference fact không hề nằm trên trang OCR mẫu (DOCX exporter nối bảng đa trang).
- **Root cause**: Benchmark lấy mọi DOCX fact theo `(doc,page)` của context exporter, không kiểm tra fact đó có thật sự thuộc trang PDF đang đo.
- **Fix**: `reference_for_page()` dùng canonical corpus chỉ làm page map để lọc reference; `match_reference_row` thêm number-signature guard. Reference 77→44, accuracy 0.2857→0.4773. Không nới expectation/check.

## 26. Review Bằng Ảnh PDF Là Sai Chỗ
- **Symptom**: `review_queue.md` bắt người so dòng trong ảnh render cả trang từ `data/raw`, dù DOCX VietNamOCR đã có lưới ô dễ đọc hơn.
- **Root cause**: Nhầm "evidence image" thành "review surface"; image chỉ nên là bằng chứng khi có tranh chấp.
- **Fix**: `build_docx_review.py` review-by-exception trên **DOCX cell grid**: Sau inherit parent label: **687/687 auto-accept, 0 flagged** qua invariant với `authoritative_source:"vietnamocr_docx"`. Không gán `reviewer:human` cho dòng tự nhận.

## 27. Dấu Thập Phân Làm Sai Metric
- **Symptom**: AC-23 trả đúng "cận thị lớn hơn 1,5 diop" nhưng `answer_hit=False` vì expectation ghi `"1.5"`.
- **Root cause**: Corpus/answer tiếng Việt dùng dấu phẩy; expectation corpus gốc dùng dấu chấm; `token_present` so chuỗi chính xác.
- **Fix**: Phase E chuẩn hóa `,` ↔ `.` trong `token_present` của harness; expectation giữ nguyên `"1.5"`, answer `"1,5"` giờ khớp. Không đổi corpus, không nới ngưỡng.

## 28. Nhiễu OCR "ềE" / "khỏng" Ăn Sang Câu Trả Lời
- **Symptom**: AC-06/07 answer hiện `"ThềElực"` thay vì `"Thị lực"`, AC-38 hiện `"khỏng đạt"` thay vì `"không đạt"`; `semantic_hit` trượt dù ý đúng.
- **Root cause**: Chunk corpus đã bị corrupt ở khâu OCR/corrector, prompt đưa nhiễu vào LLM; model copy nguyên nhiễu.
- **Fix**: Bổ sung cụm vào `correction_dictionary.json` + `_sanitize_chunks`/`_repair_answer` (chạy runtime, ký số không đụng; `done.answer` là bản đã sửa). Không thêm biến thể metric cho chuỗi corrupt. Lưu ý: chỉ sửa runtime — re-review/re-ingest vẫn là nợ riêng.
- **Đã thử nhưng loại**: inject canonical cho mọi score intent và inject tên văn bản vào prompt đều làm refusal tăng 2→5/24, semantic tụt → đã revert.

## 29. Ranh Giới BMI & Graph Không Được Build
- **Symptom**: `"BMI trên 29,9"` / `"dưới 18,0"` luôn trả `decided=False`; citation thiếu `hướng_dẫn_cục_quân_y` dù rule có trong corpus.
- **Root cause**: (a) regex bắt chính số ranh giới rồi so `> 29,9` / `< 18,0` → sai; (b) `GroundedQAService.__init__` gán `eligibility_graph = eligibility_graph` nên mặc định `None`, `_graph_candidates` nhảy qua mọi nhánh canonical; (c) augment cắt `[:top_k_rerank]` làm rớt chunk decision.
- **Fix**: so `>=29,9` / `<=18,0`; build graph mặc định; giữ chunk `decision-*`/`Canonical DOCX fact` trước khi cắt. Có fact canonical thì trả deterministic answer kèm citation thay vì để model nhỏ tự bịa.

## 30. Docker Container Trỏ Sai Repo Root
- **Symptom**: backend chạy được bằng uvicorn host nhưng trong Docker báo `No such file or directory: '/scripts/legal_rule_edges.json'` hoặc `BM25 ... ZeroDivisionError`.
- **Root cause**: `Path(__file__).resolve().parents[3]` từ `/app/app/core/paths.py` trả `/`, nên repo root bị tính sai; image cũng chỉ copy `app/` nên thiếu `scripts/`.
- **Fix**: path resolver tập trung trong `app/core/paths.py`, chấp nhận `SCAN2RAG_ROOT`, host repo, và `/app`; Dockerfile build context root repo + copy `scripts/`.

## 31. PaddleOCR Import Order Gây `shm.dll` WinError 127
- **Symptom**: `import paddle` xảy ra trước `torch` trong host venv có thể lỗi khi load OCR engine; lệnh ingestion dừng trước khi OCR chạy.
- **Root cause**: thứ tự import không ổn định trên Windows khi `torch` chưa nạp trước PaddleOCR/Paddle.
- **Fix**: `backend/app/ingestion/ocr_engine.py` phải import `torch` trước `paddle`; giữ nguyên comment/known-trap reference để không regression.
- **Enforcement**: gate `domain-behavior` cho corpus artifact; regression import nằm trong pipeline ingestion tests khi chạy backend test đầy đủ.

## 32. Ranh Giới Domain Cần Có Unit + Gate Enforcement
- **Symptom**: Boundary BMI (`<18,0` / `>29,9`) và tật khúc xạ có thể bị đổi nhẹ trong code/QA mà không bị phát hiện.
- **Root cause**: Boundary từng chỉ được diễn giải trong prose/acceptance, không có helper deterministic riêng.
- **Fix**: `scripts/evaluation/verify_domain_behavior.py` kiểm tra `classify_bmi`, `myopia_disqualifying`, `hyperopia_disqualifying`; `backend/tests/test_domain_behavior_verifier.py` khóa boundary; `kit.config.json` có gate `domain-behavior`.
- **Enforcement**: `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_domain_behavior_verifier.py -q` và `node scripts/verify.mjs --only domain-behavior`.

## 33. Rule Ngắn "mc" Phá Thuật Ngữ Y Khoa
- **Symptom**: Global `mc` → `mục` biến `giác mc` → `giác mục` (giác mạc), `niêm mc` → `niêm mục` (niêm mạc), `mc bnh` → `mục bệnh` (mắc bệnh), `bút mc` → `bút mục` (bút mực), `mc qun` → `mục quần` (mặc quần), `mc đ` → `mục độ` (mức độ) trong build clean corpus.
- **Root cause**: `mc` là mảnh OCR 2 ký tự có ít nhất 6 cách mở rộng hợp lệ (`mục`, `mức`, `mắc`, `mạc`, `mực`, `mặc`); một key toàn cục không thể phân biệt. Rule ngắn an toàn cho nhãn điểm (`mc 1.1`) nhưng phá văn bản y khoa.
- **Fix**: Bỏ key toàn cục `mc`; dùng key theo ngữ cảnh (`mc đ`→`mức độ`, `mc bnh`→`mắc bệnh`, `giác mc`→`giác mạc`, `niêm mc`→`niêm mạc`, `bút mc`→`bút mực`, `mc qun`→`mặc quần`, `mc 1.`/`mc 2.` chỉ cho nhãn điểm). Thêm known artifacts vào `build_clean_corpus.py` (`giác mục`, `niêm mục`, `mục tật`, ...) + 113 test corrector.
- **Residual**: `mc 137`, `mc 10 - 15`, `mc 1 qun` là ngữ cảnh có chữ số/đa nghĩa — không tự sửa, ghi memo.
- **Enforcement**: `backend/tests/test_vietnamese_corrector.py` (113 cases) + `build_clean_corpus.py` artifact scan (`artifact_scan.clean=true`).

