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

## 34. Breadcrumb "Bảng Phụ Lục Tiêu Chuẩn Sức Khỏe" Không Đủ Nhận Diện Bảng Điểm
- **Symptom**: Câu hỏi "Mức điểm tối đa trong bảng phụ lục tiêu chuẩn sức khỏe là bao nhiêu?" chọn `thông_tư_106` trang 8 thay vì `thông_tư_105` trang 23; citation doc/page sai dù nội dung là danh sách biểu mẫu (`Mẫu 1..9`), không phải bảng điểm.
- **Root cause**: `_is_score_table` chỉ kiểm tra breadcrumb có `bảng phụ lục tiêu chuẩn sức khỏe`; TT106 p8 có breadcrumb đó nhưng nội dung là bảng danh mục phiếu. `_max_score_in_chunk` đọc `Mẫu 6` thành điểm 6, nên selector max toàn bộ tài liệu chọn TT106 p8 (trang nhỏ nhất).
- **Fix**: `select_max_score_evidence` giới hạn tài liệu bảng điểm sức khỏe `{thông_tư_105, thông_tư_88}` trước khi lấy max; không hardcode trang; thêm test TT106 p8 bị loại.
- **Enforcement**: `backend/tests/test_authoritative_answer_selector.py` (TT106 form-list + full-corpus probe); `493 passed`; acceptance v16 kiểm tra citation TT105 p23.

## 35. Rule Phrase Ngắn Làm Vòng Lặp Sửa Chồng Nhau (P11-02)
- **Symptom**: Sửa `nh siêu âm` → `ảnh siêu âm` nhưng output thành `ảnhảnhảnhảnh nh siêu âm`; `y ban` → `Ủy ban` biến thành `ỦyỦyỦyỦyỦyỦy ban`.
- **Root cause**: `correct()` lặp 3 pass; nếu **key** là substring của **value** thì mỗi pass lại match chính chữ vừa sửa (`ảnh siêu âm` chứa `nh siêu âm`; `Ủy ban` chứa `y ban`). Mọi key phải **không** nằm trong value của nó.
- **Fix**: neo key bằng tiền tố không nằm trong value (`in nh siêu âm` → `in ảnh siêu âm`, `do Ch tch y ban` → `do Chủ tịch Ủy ban`); bỏ key `y ban` trần. Với `thi hành t` (thiếu dấu ở cuối chuỗi) dùng regex riêng `_TAIL_RE` neo `$` thay vì key từ điển.
- **Enforcement**: `backend/tests/test_vietnamese_corrector_p9_owner.py` có test idempotency (`correct(correct(x)) == correct(x)`) cho cả 20 mẫu owner + 15 negative case.

## 36. Bảng Vật Tư Y Tế Bị Nhập Nhầm Làm Điểm Sức Khỏe (P11-04)
- **Symptom**: `medical_scores.json` chứa 19 fact `value=1.0..6.0` ở trang p59/p65 (TT105 p59, TT88 p65) — thực ra là **bảng vật tư**: `Cồn 70`, `Bông hút`, `Găng tay cao su`, `Pin đèn`, `Dung dịch sát khuẩn`, `Xà phòng giặt`, `Giấy đo/ghi/in`. Số 1–6 là **số thứ tự vật tư**, không phải điểm.
- **Root cause**: extractor bảng điểm quét mọi bảng có cột "Điểm"; bảng vật tư có cột số thứ tự nên bị ghi thành score fact. Đây là loại fact sai **ngữ nghĩa**, không phải OCR sai — không sửa được bằng corrector.
- **Fix**: owner P9-04 + P11-00A (2026-12-08) → tách **toàn bộ 19** fact p59/p65 khỏi `medical_scores.json` sang `medical_consumables.json` (`authoritative=false`, `needs_human=false`, `metadata.reclassified_from="medical_scores"`); text đã sửa (OCR) vẫn nằm trong general clean corpus. Không xoá fact, không auto-promote.
- **Enforcement**: `data_experiments/qwen3.5-2b/scripts/reclassify_medical_consumables.py` + `audit_canonical_facts.py` PASS; `check_canonical_sync_candidates.py` xác nhận 18 fact p23/p29 có id + value khớp giữa store thí nghiệm và store runtime.

## 37. Store Canonical Thí Nghiệm ≠ Store Canonical Runtime (P11-04)
- **Symptom**: `data_experiments/qwen3.5-2b/data/canonical/medical_scores.json` có **1030** fact, còn `data/canonical/medical_scores.json` (runtime) chỉ có **929**; 19 fact p59/p65 chỉ có ở store thí nghiệm; condition của cùng một fact p23/p29 ở hai store lệch nhau (store thí nghiệm còn OCR hỏng `Cn thi tù`, store runtime đã sửa `Cận thị từ`).
- **Root cause**: store runtime được sinh ở thời điểm khác (snapshot 2026-11-29) và không được đồng bộ hoá với store thí nghiệm; mỗi store có bộ `review_decisions.json` riêng.
- **Fix**: quyết định P9-04 được ghi ở store **thí nghiệm**; đồng bộ runtime là bước riêng (`scripts/sync_canonical_review_decisions.py`) chỉ copy decision đã `--approved` + `--evidence-checked` + reviewer người thật, và chỉ khi **id + value khớp** giữa hai store. Condition của store runtime **không** bị ghi đè (đã là text owner đã sửa).
- **Enforcement**: `check_canonical_sync_candidates.py` (18/18 id + value khớp) + `check_canonical_condition_parity.py` (báo độ chênh case, không chặn) + `scripts/audit_canonical_facts.py` PASS. Sync đã chạy thật 2026-12-08: `sync_canonical_review_decisions.py --apply` → `approved_for_sync=18 skipped=0` → `applied=18`; runtime audit PASS (1616 fact · needs_human 914 · authoritative 705); condition runtime **không** bị ghi đè (12/18 same, 6/18 p23_007–012 giữ bản owner-corrected).

## 38. Agent Không Được Ký Duyệt Canonical Fact (P11-04)
- **Symptom**: `review_canonical_fact.py` từ chối `--approved` khi `reviewer="agent"` hoặc thiếu `--evidence-checked`; không có đường `--reject` nên fact sai vẫn nằm trong store và bị đếm là medical score.
- **Root cause**: CLI cũ chỉ có `--approved`; `apply_decision` trả `False` khi fact không tồn tại trong store → không ghi được quyết định "reject/reclassify".
- **Fix**: thêm `--reject` + `--store {scores,consumables}`; `--approved`/`--reject` loại trừ lẫn nhau; `--reject` giữ `authoritative=false`. Batch owner: `P9_CANONICAL_REVIEW_COMMANDS.ps1` (18 approve + 2 reject, `-Reviewer <tên người>`, `-DryRun` để xem trước). Agent **không** chạy batch approve.
- **Luồng md (khuyến nghị cho owner)**: `P9_CANONICAL_REVIEW.md` có khối **Owner sign-off** (Reviewer / Date / Evidence checked) + cột Status tick `[x] approved`; script `apply_p9_canonical_review_md.py` chỉ áp dụng dòng đã tick và **từ chối chạy** nếu Reviewer rỗng / là `agent` / còn là placeholder `[...]`, Date sai `YYYY-MM-DD`, hoặc `Evidence checked` khác `yes`. Dry-run mặc định, `--apply` mới ghi. Agent không bao giờ tự tick ô.
- **Enforcement**: `data_experiments/qwen3.5-2b/scripts/test_review_cli_sandbox.py` (chạy trên cây tạm mirror layout `scripts/` + `data/canonical/`, 5 assertion: approve / reject / agent-bị-từ-chối / approve+reject-bị-từ-chối / decision file; store thật hash trước–sau không đổi) + `test_review_md_sandbox.py` (placeholder bị từ-chối · agent bị từ-chối · evidence=no bị từ-chối · 18 fact approved được ghi vào bản copy tạm).
- **Đã dùng thật (2026-12-08)**: owner điền sign-off (`Hà Minh Trí` / `2026-12-08` / `Evidence checked: yes`) và tick 18 dòng `[x] approved`; agent chỉ **thực thi** quyết định đã tick → `apply_p9_canonical_review_md.py` (dry-run → `--apply`) = `applied=18`, reviewer `Hà Minh Trí`, `evidence_checked=true`. Agent không tự tick ô, không tự ký; dòng `Provenance:` trong md ghi rõ quyết định bắt nguồn từ packet P9-04 + xác nhận của owner trong chat.

## 39. Review CLI Ghi Ngay Vào Store + Console cp932 Làm Vỡ Batch (P11-04)
- **Symptom**: (a) một lệnh CLI "thử cho vui" với fact id có thật trong store runtime đã **ghi đè** `reviewer` + `metadata.review_note/reviewed_at` và tạo file `data/canonical/review_decisions.json`; (b) trên máy owner (console `cp932`) lệnh approve in fact id tiếng Việt → `UnicodeEncodeError: 'cp932' codec can't encode character '\xf4'` **sau khi đã ghi store**, exit code ≠ 0 → batch `.ps1` abort giữa chừng; (c) PowerShell gọi file trong thư mục hiện tại mà thiếu tiền tố `.\` → `CommandNotFoundException` (và `cd data\exports` từ `data_experiments` sai cấp thư mục).
- **Root cause**: CLI không có dry-run — mọi lần `apply_decision` thành công đều ghi store + decisions file; `print()` mặc định dùng encoding của console nên ký tự tiếng Việt làm sập tiến trình **sau** bước ghi; PowerShell không nạp command từ thư mục hiện tại (`.`) trừ khi có tiền tố `.\`.
- **Fix**: (1) `sys.stdout/stderr.reconfigure(encoding="utf-8", errors="replace")` trong cả 3 CLI; batch `.ps1` set `[Console]::OutputEncoding = UTF8` + `PYTHONUTF8=1` + `PYTHONIOENCODING=utf-8`; (2) mọi thao tác dò lỗi phải chạy trong cây sandbox (`scripts/test_review_cli_sandbox.py`, `scripts/test_review_md_sandbox.py`), không chạm store thật; (3) store runtime đã được sửa lại: `scripts/repair_runtime_store_probe.py` → 929/929 fact cùng shape `('agent', True, False, {})`, `review_decisions.json` xoá, `audit_canonical_facts.py` PASS (1616 fact, needs_human 932, authoritative 687); (4) hướng dẫn owner dùng **luồng md** (`P9_CANONICAL_REVIEW.md` + `apply_p9_canonical_review_md.py`) hoặc gọi `.ps1` với tiền tố `.\` và `cd` đúng cấp thư mục; (5) `sync_canonical_review_decisions.py` nhận `--dry-run` tường minh (dry-run là mặc định) để lệnh ghi trong tài liệu không báo `unrecognized arguments`.
- **Enforcement**: `test_review_cli_sandbox.py` + `test_review_md_sandbox.py` (PASS, real stores untouched) + `scripts/repair_runtime_store_probe.py` (shape distribution 929/929 đồng nhất). Dry-run trên md thật khi sign-off chưa điền trả exit=1 với lý do cụ thể (`Reviewer still looks like a placeholder` / `Evidence checked must be 'yes'`) → owner biết chính xác dòng nào còn thiếu.

## 40. Câu Viện Dẫn Bị Cắt Qua Node — Target Owner Và Node Không Trùng Nhau (P12)
- **Symptom**: owner tick `NEEDS CORRECTION` cho các node như `thông_tư_68_text_14` (`…11 Lut v quân s, quc`), `thông_tư_105_text_14`, `thông_tư_106_text_16`; target của owner là **cả câu** (`… quốc phòng ngày 27 tháng 6 năm 2025;`) trong khi node chỉ chứa **phần đầu** câu (`… quc`). Không có rule nào làm cho node chứa trọn target → test golden đỏ mãi.
- **Root cause**: OCR tách node theo dòng/layout, nên một câu viện dẫn pháp lý nằm trên **nhiều node**; `build_clean_corpus.py` sửa **từng node** và không gộp node.
- **Fix**: owner P12-00B (2026-12-09) — **không** sửa segmentation (sửa segmentation đụng chunking/BM25/embedding/citation → phải đo lại acceptance). Thay vào đó: (1) rule chỉ sửa các cụm hỏng **có trong node**; (2) node đuôi (`68_text_15`, `105_text_15`, `106_text_17`, `106_text_18`) cũng được sửa OCR để câu đọc liền mạch khi ghép; (3) fixture golden ghi `expected_after` = **phần thuộc node** + `owner_target` = câu đầy đủ của owner.
- **Enforcement**: `backend/tests/test_vietnamese_corrector_p9_owner_round2.py` (13 case: 6 correction + 4 tail + 3 regression) + `data_experiments/qwen3.5-2b/scripts/verify_p12_corpus_round2.py` (in nội dung node sau rebuild + đếm residual).

## 41. Số Lệch Với Nguồn — Trang Gốc Có Cả Hai Mệnh Đề (P12)
- **Symptom**: dòng 18 của owner: OCR đọc `ngày 28 tháng 11 năm 2024`, owner ghi target `ngày 27 tháng 11 năm 2014` → trông như "OCR sai số", nhưng sửa số là vi phạm `number_lock`.
- **Root cause**: **trang 1 TT106 chứa cả hai mệnh đề** (`… ngày 27 tháng 11 năm 2014;` và `… ngày 28 tháng 11 năm 2024;`) vì TT106 sửa đổi TT105 (2008, 2014, 2024). Node `106_text_16` thuộc mệnh đề **2024**; owner đọc dòng chứa cả hai và lấy mệnh đề 2014. → Đây là **lỗi cắt node**, không phải lỗi số.
- **Fix**: owner P12-00C (2026-12-09) — giữ nguyên số OCR (`28 tháng 11 năm 2024`), **không** có rule nào chứa số, `number_lock` giữ 0 diff; golden fixture dùng văn bản đúng nguồn cho node đó. Bằng chứng: render trang 1 TT105/TT106/TT68 từ PDF nguồn (`data_experiments/qwen3.5-2b/data/exports/review/canonical/page1_tt*.png`).
- **Enforcement**: `build_clean_corpus.py` gate `number_lock.diff_count == 0`; `verify_p12_corpus_round2.py` in nội dung node để owner đối chiếu.

## 42. Guard Hai Tầng Cho Từ Điển Sửa Lỗi (P12)
- **Symptom**: trap §35 nói "mọi key không được nằm trong value của nó" — nhưng dictionary v5 **đã có** `mức đ` → `mức độ` (key là substring của value). Áp luật §35 cho **cả** dictionary sẽ fail ngay lập tức; bỏ luật thì mất chống chặn lặp.
- **Root cause**: key ⊂ value chỉ **nguy hiểm** khi value chứa key mà value đó **lại được sửa tiếp** (P11-02: `nh siêu âm` → `ảnh siêu âm` → `ảnhảnhảnh…`). Key ⊂ value với value ổn định (`mức đ` → `mức độ`) là vô hại.
- **Fix**: guard hai tầng — (a) **anti-cascade toàn dictionary**: `correct(value) == value` cho mọi cặp; (b) **strict cho cặp mới của v6**: `key.lower() not in value.lower()` (cấm luôn cặp chỉ khác hoa/thường, vì đó là cặp không sửa được gì nhưng vẫn là "key nằm trong value").
- **Enforcement**: `backend/tests/test_vietnamese_corrector_p9_owner_round2.py` → `test_every_dictionary_value_is_stable_under_correct` (toàn dictionary) + `test_v6_key_is_not_a_substring_of_its_own_value` (cặp v6) + `test_owner_round2_correction_is_idempotent` (13 case).

## 43. Rebuild Corpus Không Đẩy Text Mới Vào Canonical Store (P12)
- **Symptom**: 6 fact `thông_tư_105_p23_score_007..012` ở store thí nghiệm có `condition` **còn OCR thô** (`- Cn thi tù - 3D đên duói - 4D`, `- Vin thi tù + 1,5D đên dui + 3D`, `- cận thị tù - 5D tr lên`) trong khi chúng mang `authoritative=true`, `needs_human=false`, `reviewer="Hà Minh Trí"` → fact **đã được owner duyệt** lại chứa text chưa sửa; `audit_canonical_facts.py` vẫn PASS vì nó chỉ kiểm cờ/evidence chứ không kiểm chất lượng text.
- **Root cause**: hai lớp dữ liệu đọc cùng `data/processed` nhưng **không tự đồng bộ** khi corrector đổi — `build_clean_corpus.py` chỉ ghi `data/finetune/corpus_clean.jsonl`, còn canonical store do `build_canonical_facts.py` sinh lúc 2026-12-08 (trước corrector v6). Sau P12 rebuild, corpus đã đúng nhưng store vẫn cũ.
- **Fix**: owner P12-00G/H (2026-12-09) — refresh **đúng 6 fact** `thông_tư_105_p23_score_007..012` bằng `correct()` v6, **chỉ ghi field `condition`**, không đụng `value`/`authoritative`/`needs_human`/`reviewer`/`metadata`/`raw_row`, và **không** đụng store runtime (đã mang bản owner-corrected). Văn bản đích = output corrector (khớp từng dòng corpus đã rebuild) → parity 2 store chỉ lệch hoa/thường, đúng hành vi advisory của trap §37.
- **Enforcement**: `data_experiments/qwen3.5-2b/scripts/refresh_canonical_conditions_v6.py` — dry-run mặc định, backup trước khi ghi, guard idempotent (`correct(correct(x)) == correct(x)`) + cấm marker OCR hỏng + đóng băng field ngoài `condition`. Bằng chứng lần chạy thật: byte-diff store vs backup = **đúng 6 dòng `condition`** trong 19.330 dòng; 6/6 condition khớp dòng corpus (`in_corpus=True`); `audit_canonical_facts.py` PASS (1698 fact · needs_human 996 · authoritative 705 — **không đổi**, không fact nào bị promote); `check_canonical_condition_parity.py` → `ok=13 diff=5` (chỉ lệch case).

## 44. File Review Mẫu Bị Rebuild Ghi Đè — Owner Append Vào File Sinh Ra (P12)
- **Symptom**: owner append khối review (vd P9-04 canonical review result) vào `P9_CLEAN_CORPUS_SAMPLES.md`; lần rebuild sau **ghi đè** file → mất review; tệ hơn, `extract_p9_owner_corrections_round2.py` ghi lại fixture **tracked** với `sample_sha256_at_archive` lấy từ file live → fixture đổi bất thường (`62650a71…8cde` → `e7cc9f39…e461`) dù nội dung case không đổi.
- **Root cause**: `build_clean_corpus.py` sinh lại `P9_CLEAN_CORPUS_SAMPLES.md` từ đầu mỗi lần chạy (`OUT_SAMPLES.write_text(...)`) → file là **output**, không phải nơi lưu review lâu dài. Mọi script parse file này cũng phải chịu việc owner dán nội dung lạ vào.
- **Fix**: review của owner phải nằm ở **file riêng có hash** (`P9_CLEAN_CORPUS_SAMPLES_OWNER_REVIEWED_ROUND2_20261208.md`) hoặc ở log bền vững (`P9_CANONICAL_REVIEW.md`); script `move_p9_04_block_to_review_log.py` chuyển khối append (giữ **nguyên văn**, không diễn giải lại) sang log rồi khôi phục file sample về đúng 20 dòng generator; archive ghi **một lần** và không bao giờ ghi đè.
- **Enforcement**: `data_experiments/qwen3.5-2b/scripts/move_p9_04_block_to_review_log.py` (dry-run mặc định, backup 2 file, copy nguyên văn khối owner, verify sample còn 20 dòng / 20 `- [ ] OK` / 0 tick); sau khi khôi phục, file sample **byte-identical** với output generator (verify bằng cách chạy generator với output trỏ sang thư mục tạm rồi so trừ dòng `Generated:`); archive round-2 SHA256 `9de5548c…016d` + 2 fixture tracked (`39700418…`, `CD743382…`) **không đổi**.

## 45. Test Ghi Vào Corpus Production — Metric Không Tái Lập Được (P13)
- **Symptom**: `backend/tests/test_ocr_endpoints.py::test_rectify_ocr_table_success` gọi **API thật** `POST /api/v1/ocr/tables/thông_tư_88_table_p29/rectify` với `PROCESSED_DIR` thật → mỗi lần `pytest` ghi đè `data/processed/thông_tư_88.json` (mtime 2026-12-09 14:07:20 = đúng lúc test chạy) và **đóng dấu `hitl_approved: true`** cho một bảng mà **con người chưa từng duyệt**. Hệ quả đo được: `verify_dataset()` hôm đó = 55/55 vì side-effect của test, trong khi **38/38 file evidence v10→v18** đều fail AC-14 → cùng một câu hỏi, hai kết quả khác nhau tuỳ thứ tự chạy.
- **Root cause**: endpoint `rectify_ocr_table` dùng module-level `PROCESSED_DIR`; test monkeypatch **không** được → đường ghi xuống production. Test cũng là nơi duy nhất tạo ra "HITL approval" giả, làm sai lệch trạng thái xác minh của bảng tier D.
- **Fix**: (a) test copy file corpus thật vào `tmp_path/processed/` rồi `monkeypatch.setattr(ocr_endpoints, "PROCESSED_DIR", ...)` — đọc-và-ghi cùng trỏ tmp; (b) `backend/tests/conftest.py` có fixture session autouse hash SHA-256 mọi `data/processed/*.json` lúc start và teardown, lệch bất kỳ file nào → `pytest.fail` **fail cả session**, nên gate `backend-tests` tự đỏ nếu còn test ghi production.
- **Enforcement**: `backend/tests/test_ocr_endpoints.py` (tmp_path + monkeypatch) · `backend/tests/conftest.py::runtime_corpus_must_stay_immutable` · bằng chứng P13: `pytest backend/tests -q` → **536 passed** và hash `data/processed/*.json` trước/sau **không đổi** (5 file identical).

## 46. Index Cũ Hơn Corpus — `index-consistency` Nhìn Không Thấy (P13)
- **Symptom**: `data/bm25_index.json` (7335 chunk, build 2026-12-03 13:40) và `data/qdrant_db` (7338 point, 13:45) chứa text **v4-era** trong khi corpus experiment đã sạch v6 từ 2026-12-08 → **toàn bộ công sức chất lượng dữ liệu P9→P12 không lọt vào câu trả lời nào**. Gate `index-consistency` vẫn **PASS** vì nó chỉ so count + id + required field, **không** so nội dung. Marker đo trong index đang phục vụ: 56 chunk `Sửa đổi, bổ sung mt s Điều ca`, 10 `Vit Nam`, 1 `Si quan Quân`.
- **Root cause**: hai lớp lưu trữ độc lập, mỗi lớp có timestamp riêng; không có gate nào đối chiếu **text**. Thêm nữa `rebuild_critical_rules.py` **ghi lại 3 node rule trong `data/processed`** — chạy sai thứ tự (sau khi build index) là tạo drift ngay.
- **Fix**: (a) gate mới `corpus-freshness` (`scripts/audit_corpus_freshness.py`) so SHA-256 nội dung chunk giữa processed ↔ BM25 ↔ Qdrant payload, tách 3 rule anchor riêng (payload mang *node* text, không phải chunk copy), và fail nếu còn lớp hỏng OCR owner đã duyệt; (b) `scripts/rebuild_bm25_index.py` và `scripts/correct_processed_text.py` có dry-run mặc định + backup + báo cáo marker trước/sau; (c) **thứ tự bắt buộc** ghi trong `VERIFICATION_HARNESS.md` §2.1.
- **Enforcement**: gate `corpus-freshness` PASS (processed 7335 = bm25 7335 = qdrant chunk_ids 7335, `bm25_stale_chunks: 0`, `qdrant_stale_chunks: 0`, `rule_anchors: 3`, 14 marker = 0 ở cả 3 lớp).

## 47. Script Không Idempotent Làm Corpus Churn Mỗi Lần Chạy (P13)
- **Symptom**: `scripts/rebuild_critical_rules.py` tăng `order` của 3 rule node **+3 mỗi lần chạy** (`order = max(order) + len(new_nodes) + 1` trong khi node cũ đã nằm trong `nodes`) → hash file đổi mỗi lần, và nếu chạy **sau** khi build index thì 3 chunk `hướng_dẫn_cục_quân_y_chunk_0222..0224` lệch nội dung → gate `corpus-freshness` đỏ. Đồng thời corrector v6 **mangle anchor máy**: title `ELIGIBILITY_LOAI_1_2_3` → `ELIGIBILITY_loại_1_2_3`, phá vỡ quan hệ 1:1 giữa `title` và `metadata.rule_anchor`.
- **Root cause**: script tính `order` từ trạng thái **sau** khi đã append node cùng lần trước, và corrector áp cho mọi field text kể cả field mang ý nghĩa **định danh máy**.
- **Fix**: (a) `rebuild_critical_rules.py` giữ `order` cũ nếu node đã tồn tại → idempotent; (b) `correct_processed_text.py` **bỏ qua field `title`** của node có `metadata.rule_anchor` (title là khoá định danh, phải khớp byte-for-byte với anchor).
- **Enforcement**: `test_rule_anchor_title_is_never_rewritten` (`backend/tests/test_correct_processed_text.py`) + bằng chứng P13: chạy `rebuild_critical_rules.py` hai lần → hash `data/processed/hướng_dẫn_cục_quân_y.json` **không đổi**; `correct_processed_text.py --dry-run` → **0 field** đổi trên cả 5 file.

## 48. Mojibake Console cp932 Làm Tưởng Dữ Liệu Hỏng (P13)
- **Symptom**: đọc file evidence/JSON trên console Windows (`cp932`) ra `bềEsung`, `loạn thềE`, `sềE105`, `Mt só`… → tưởng corpus/evidence đã hỏng encoding, dừng cả pipeline để "sửa lại" dữ liệu đang **đúng**.
- **Root cause**: PowerShell/console của owner dùng codepage `cp932` (Shift-JIS); file trên đĩa vẫn là **UTF-8** nguyên vẹn. Đọc file không mã hoá (`Get-Content` mặc định) + `print()` ra console `cp932` là đủ để sinh mojibake; `utf-8` decode rồi `unicode_escape` lại ra **đúng**.
- **Fix**: (a) khi cần evidence dạng chữ, chạy `PYTHONIOENCODING=utf-8` hoặc in `text.encode("unicode_escape").decode("ascii")`; (b) **không** sửa file dữ liệu chỉ vì console hiển thị lỗi; (c) mọi script P13 dùng `sys.stdout.reconfigure(encoding="utf-8")`.
- **Enforcement**: đo trên **38/38** file evidence v10→v18: `mojibake 'ềE' count = 0` → evidence sạch UTF-8. Rule text `"được sửa đổi, bổ sung"` cũng được xác nhận sạch bằng `unicode_escape` (hiển thị `bềEsung` chỉ là hiện tượng console). Trap liên quan §39 (cp932 làm vỡ batch CLI).

## 49. Sửa Text Làm Bảng Tier-D Dễ Trúng Truy Vấn Hơn — Gate Từ Chối Trả Lời (P13)
- **Symptom**: acceptance v19 (3/3 run giống hệt) = `52/55 · 25/27 · 47/50 · 25/27`, **thấp hơn** v18 (`54/55 · 27/27 · 49/50 · 26/27`): thêm AC-11 (mất cả 4 metric) và AC-28 (mất 3 metric). Nguyên nhân **không** phải dữ liệu hỏng mà là dữ liệu hỏng **đã được nói thẳng**: bảng `thông_tư_88_table_p29` mang `source_tier=D`, `vlm_rejected=true` (safeguard: mất 19 số, tự bịa số `666`), `verification_status=unverified_missing_canonical` → **không** được dùng làm nguồn duy nhất. Sau khi corrector sửa `cận thị tù` → `cận thị từ`, bảng đó **khớp truy vấn chính xác hơn** → top-5 rerank gồm 5 window tier D → `fidelity_gate` trả `no_authoritative_source` (usable 0/5). Ở v18, index cũ để lọt top-5 có chunk tier A → gate xanh và LLM trả điểm từ bảng tier D (tức là **trả số chưa kiểm chứng như sự thật**).
- **Root cause**: expectation của acceptance (AC-11: cite `thông_tư_88` p29, token `4`) mâu thuẫn với trạng thái xác minh của chính corpus; metric cũ đo được bằng artifact lệch trạng thái, metric mới đo được bằng artifact nhất quán.
- **Fix**: **không** nới threshold, **không** sửa `scripts/acceptance_questions.json`. AC-11 là quyết định của owner: (i) HITL thật cho bảng TT88 p29 → tier A → trả lời được; hoặc (ii) đổi expectation sang từ chối có căn cứ. AC-28 là **khoảng trống sản phẩm**: query "căn cứ pháp lý hiện hành … là văn bản nào?" không kích hoạt `select_document_identity_evidence` (cần token `hợp nhất`/`VBHN`) nên rơi vào LLM path và LLM chọn nhầm TT105 → gate bắt `unsupported_high_stakes_claim`.
- **Enforcement**: bằng chứng P13 (3 run giống hệt): `acceptance_local_qwen35_v19.json` / `_run2` / `_run3` — failure set = {AC-11, AC-14, AC-28, AC-35}; 51/55 câu còn lại **không đổi** so với v18. Báo cáo: `docs/ai-context/ACCEPTANCE_TIMELINE.md` (mốc P13).

## 50. Gate Index Chỉ So Text — Tier/Breadcrumb Drift Lọt Qua (P13-10, QA độc lập)
- **Symptom**: gate `corpus-freshness` (P13) so **SHA-256 content** của chunk giữa processed ↔ BM25 ↔ Qdrant payload và báo PASS, nhưng QA độc lập chỉ ra: nếu `metadata.source_tier` / `breadcrumb` / `page_numbers` đổi trong corpus mà index không đổi, gate **vẫn xanh** — trong khi `fidelity_gate` đọc `source_tier` **từ payload Qdrant** → tầng quyền lực trong index âm thầm khác với corpus.
- **Root cause**: so sánh chỉ ở mức *nội dung chunk*; các field quyết định hành vi (tier, verification status, breadcrumb, page) nằm ngoài text chunk.
- **Fix**: `scripts/audit_corpus_freshness.py` so thêm **12 field** (`content`, `breadcrumb`, `document_id`, `document_name`, `is_table`, `page_numbers`, `is_superseded`, `is_consolidated`, `source_tier`, `verification_status`, `superseded_by`, `effective_date`) và báo `bm25_field_drift` / `qdrant_field_drift`. **Bẫy khi chuẩn hoá**: ingest script điền payload bằng `c.metadata.get("source_tier", "B")` và `"pending_signoff"`, còn `is_consolidated` nằm ở **top-level của chunk** (default `False`) nhưng ở **metadata** trong payload → phải đọc **cùng một nguồn** và **cùng default**, nếu không sẽ báo drift giả (đã xảy ra lần đầu: `is_consolidated` + `source_tier` trên 3 chunk rule).
- **Enforcement**: `bm25_field_drift: {}` · `qdrant_field_drift: {}` trong gate `corpus-freshness` PASS (2026-12-09). Giới hạn còn lại (đã ghi trong docstring của script): gate so **payload text**, không re-embed để kiểm vector → việc đó do gate `vector-audit` đảm nhiệm.

## 51. Thêm Gate Mới Mà Không Thêm `--skip` Ở CI → CI Đỏ (P13-10, QA độc lập)
- **Symptom**: thêm gate `corpus-freshness` vào `kit.config.json` → local PASS, nhưng CI (checkout sạch, không có `data/processed`, `data/bm25_index.json`, `data/qdrant_db` — đều gitignore) chạy `verify.mjs` không skip gate này → preflight "thiếu artifact" → **CI đỏ trước khi merge**, dù code hoàn toàn đúng.
- **Root cause**: danh sách gate trong `kit.config.json` và danh sách `--skip` trong `.github/workflows/ci.yml` là **hai danh sách độc lập**; không có kiểm tra nào buộc chúng khớp.
- **Fix**: `.github/workflows/ci.yml` thêm `--skip corpus-freshness` và sửa comment (`All 14 still run locally`) → CI skip **9** gate, chạy **5** gate code-only.
- **Enforcement**: `docs/ai-context/TESTING_GUIDE.md` §1 ghi rõ **9 gate bị skip trên CI** (kể cả `corpus-freshness`) vì cần artifact gitignore. Bài học chung: **mỗi gate mới phải kèm quyết định "chạy ở CI hay không"**.

## 52. Runtime Corpus ≠ Corpus Thí Nghiệm: Hai OCR Bake Khác Nhau (P13-10, đo được)
- **Symptom**: áp corrector v6 lên runtime corpus, so với output v6 owner đã duyệt (P12 rebuild trên corpus thí nghiệm) → chỉ **970/1172** field byte-identical, **202** field khác; ví dụ runtime `"… sinh quân s trước khi …"` còn thí nghiệm `"… sinh quản sĩ phục vụ trước khi …"` → rule key không bắt được.
- **Root cause**: **hai bake OCR khác nhau**: `data/processed/` (runtime, 12/01–12/03, riêng TT88 bị test sửa 12/09 14:07) vs `data_experiments/qwen3.5-2b/data/processed/` (12/05, re-bake Phase G). Đo: trong 6790 node chung, **2794 node khác text nguồn**; TT106 lệch 8 node chỉ-có-thí-nghiệm + 41 node chỉ-có-runtime, TT88 lệch 28 + 40. Owner đã duyệt mẫu trên **corpus thí nghiệm**, còn app phục vụ **corpus runtime**.
- **Fix**: **không** tự quyết — đây là quyết định của owner: (i) giữ runtime bake (P13 đã đóng lớp dữ liệu cho bake này: corpus ↔ BM25 ↔ Qdrant ↔ canonical đã khớp, 14 lớp hỏng = 0), hoặc (ii) thay runtime bằng bake thí nghiệm → cần re-ingest/re-embed/re-canonical + đo lại acceptance (không nằm trong P13).
- **Enforcement**: số liệu ở `docs/ai-context/ACCEPTANCE_TIMELINE.md` (mốc P13) và `docs/ROADMAP.md` Phase I ("Còn mở"). Bằng chứng tái lập: diff `data/_backup/p13_20261209T082403Z/processed/` ↔ `data/processed/` (1175 field) và diff runtime ↔ `data_experiments/.../data/processed/`.

## 53. Regex Diopter Đọc Nhầm Từ Tiếng Việt Bắt Đầu Bằng "d" (P14)
- **Symptom**: `_DIOPTER_RE = (\d+)...\s*d` khớp cả `"88 được"` (fold → `88 duoc`) và `"4 điểm"` (fold → `4 diem`) → `_diopter_values` trả `['3','4','88']` cho câu AC-11 thay vì `['3','4']`; `select_score_fact` không match fact dù fact đã duyệt có sẵn → `fidelity_gate` trả `no_authoritative_source`.
- **Root cause**: sau `fold_text`, chữ "đ"/"d" của `được`, `điểm`, `dưới` đều thành `d`; regex chỉ cần `số + khoảng trắng + d` là khớp, không phân biệt đơn vị diopter với từ thường.
- **Fix**: thêm lookahead `(?![a-z])` sau `d` → `88 duoc`/`4 diem` bị loại, `-3d`/`1,5 D`/`10/10 19/10` vẫn khớp. Test: `test_diopter_values_ignore_words_starting_with_d`.
- **Enforcement**: acceptance v20 3 run giống hệt; AC-11 từ refusal → `4 điểm`, cite TT105 p23. Không đổi threshold, không sửa câu hỏi.

## 54. Fallback Document Có Tác Dụng Phụ Lên Câu Khác Cùng Bảng (P14)
- **Symptom**: sau khi thêm fallback "không tìm thấy fact trong document được hỏi → thử mọi fact authoritative" (quyết định D-1 của owner cho AC-11), AC-12 ("Cận thị -4D đến dưới -5D **theo VBHN 88**") cũng chuyển từ câu trả lời LLM cite TT88 p29 sang deterministic cite TT105 p23 (5 điểm). Answer đúng, nguồn đúng, nhưng expectation cũ của AC-12 vẫn đòi `thông_tư_88` / `29` → doc + page miss. v20 còn đúng 1 failure set = {AC-12}.
- **Root cause**: AC-11 và AC-12 là **cùng lớp vấn đề** (bảng TT88 p29 tier D, `vlm_rejected`) nhưng owner chỉ cho phép sửa expectation AC-11; "không sửa câu khác" và "fallback khi nguồn bị loại" xung đột ở AC-12.
- **Fix**: **không** tự sửa khi chưa có phép; báo cáo + đề xuất owner đổi expectation AC-12 → `thông_tư_105` / `23` (cùng nhóm D-1). Owner đã chọn khuyến nghị (a) → expectation AC-12 đổi; **không** hardcode riêng AC-11, **không** thêm citation TT88 p29 (sẽ là trích nguồn đã bị loại).
- **Enforcement**: v20 ghi `failure_set: ["AC-12"]` + delta (`acceptance_variance_summary_v20.json`); v21 sau quyết định owner = `55/55 · 27/27 · 50/50 · 28/28`, `failure_set: []` (`acceptance_variance_summary_v21.json`). Bài học: **sửa expectation chỉ khi owner chốt**, dù nguyên nhân rõ ràng.

## 55. Citation Section Phụ Thuộc Ranked Candidates (P14)
- **Symptom**: deterministic answer cho "Mục I của phụ lục tiêu chuẩn sức khỏe quy định về gì?" ban đầu lấy evidence từ top-15 retrieval → trúng window bảng TT88 p30 (tier B mặc định) → answer đúng term nhưng citation trang 30 ∉ `[23,29]` → page miss. Với `candidates=[]` thì lại trúng TT105 p23 tier A → kết quả phụ thuộc thứ tự retriever.
- **Root cause**: top-k retrieval không đảm bảo chứa đúng chunk bảng nguồn; `select_section_evidence` còn có thể trả evidence có `topic=None` (dòng bảng không trích được nhãn) → `_section_answer` return None → rơi về LLM.
- **Fix**: với trigger "hỏi nội dung Mục <roman> + phụ lục tiêu chuẩn sức khỏe", `select_muc_i_vision_topic_evidence` quét **toàn bộ** `bm25_searcher.corpus_chunks` (pattern đã dùng cho `select_vision_score_evidence`) và xếp hạng `tier A trước → trang nhỏ trước → document_id`; term `thị lực` được lấy nguyên từ chunk tier A `thông_tư_105_chunk_0863_w1` (trang 23) — không tự bịa dấu. Các câu hỏi section khác giữ nguyên đường cũ.
- **Enforcement**: AC-35 citation ổn định TT105 p23 trong cả 3 run v20; test `test_muc_i_vision_topic_prefers_tier_a_table` + `test_ac35_muc_i_answer_uses_tier_a_vision_table`.

## 56. Đọc Token Acceptance Qua Console cp932 Dẫn Đến Chẩn Đoán Sai (P14)
- **Symptom**: agent đọc `AC-35` trên console (`thềElực`) và kết luận "từ khóa bị hỏng mã, cần sửa thành `thực lực`"; thực tế file chứa `thị lực` (`th\u1ecb l\u1ef1c`) — **không hỏng**, và không có chữ "thực lực" nào trong corpus/DOCX. Nếu làm theo chẩn đoán sai sẽ gõ expectation sai và sửa nhầm nguồn tier A.
- **Root cause**: thiếu bước đọc byte-level/unicode_escape trước khi kết luận (trap §48 đã có nhưng chưa áp cho dataset).
- **Fix**: mọi trước khi sửa expectation phải `json.dumps(..., ensure_ascii=True)` hoặc `text.encode("unicode_escape").decode("ascii")`; đo marker mojibake trong **5 file** (5 processed + canonical + BM25 + dataset) → 0. Kết luận: AC-35 giữ nguyên token `thị lực` + pages `[23,29]`; chỉ sửa sản phẩm.
- **Enforcement**: plan `drafts/plans/120926_02_draft/implementation_plan.md` mục 2 ghi rõ hiệu chỉnh; `ACCEPTANCE_TIMELINE.md` mốc P14.

## 57. So Khớp Lệnh "LOẠI" Bằng Substring Nuốt Mất Fact Y Tế (P15)
- **Symptom**: đếm dòng loại trong phiếu owner bằng `"LOẠI" in note.upper()` → **6** dòng, trong đó có `thông_tư_88_p37_score_030` ("- Các rối loạn nhân cách hỗn hợp và các loại nhân cách khác nhau") và `thông_tư_88_p49_score_002` ("- Các loại u ác tính các vị trí") — đây là **chữ sửa điều kiện**, không phải chỉ thị loại bỏ.
- **Root cause**: tiếng Việt dùng "loại" là từ thường ("các loại u ác tính"); so khớp substring không phân biệt chỉ thị hành động với nội dung y tế → nguy cơ xóa nhầm 2 fact y tế.
- **Fix**: chỉ nhận lệnh khi `note.strip().upper() == "LOẠI"` (so khớp **chính xác cả ô Ghi chú**) → **4** dòng thật; 2 dòng kia vẫn là fact y tệ và được duyệt kèm chữ sửa.
- **Enforcement**: dry-run in ra đúng 4 ID (`thông_tư_105_p52_score_001`, `thông_tư_105_p80_score_001..003`); byte-diff store vs backup xác nhận đúng 4 dòng `authoritative=false`; `acceptance_variance_summary_v22.json` ghi rõ danh sách này.

## 58. Promote Fact Canonical Không Đổi Hành Vi QA; Số `needs_human` Của Audit Gồm Cả Rule (P15)
- **Symptom**: sau khi owner duyệt 911 fact và promote, kỳ vọng acceptance đổi → **không đổi**; đồng thời `audit_canonical_facts.py` in `needs_human: 3` dù store đã **0 fact** chờ duyệt → dễ tưởng còn fact chưa duyệt.
- **Root cause**: (1) đường deterministic `_authoritative_score_answer` đọc store DOCX (`medical_scores_docx.json`, 687 fact) chứ **không** đọc `medical_scores.json` → nâng cấp store OCR không đổi câu trả lời; (2) audit cộng `facts + rules` → **3 rule** vẫn `needs_human=true` (facts = 1616, rules = 3).
- **Fix**: **không** rebuild corpus/BM25/Qdrant (không cần); kỳ vọng QA phải **không đổi** → đo 3 run, so **0/55 câu** đổi answer và citation so với v21; giải thích số audit bằng 3 rule, không phải fact.
- **Enforcement**: `acceptance_variance_summary_v22.json` (`answer_diff_vs_v21.changed_count = 0`, `citation_changed_count = 0`); `audit_canonical_facts.py` → `canonical facts: 1616 (docx: 687) | rules: 3` + `needs_human: 3 | authoritative: 1612`.

## 59. "Số Hiệu" OCR Mất Dấu "ố" — Rule Phải Chạy TRƯỚC Khi Mask Số (P16)
- **Symptom**: corpus còn **92 node / 98 occurrence** mà "số hiệu" bị OCR đọc thành `s` / `sô` / `só` (`s`=80, `só`=15, `sô`=3) đứng trước số hiệu dạng `N/YYYY` (vd `Thông tư s 105/2023/TT-BQP`, `Nghị định só 01/2022/NĐ-CP`). Owner duyệt (2026-12-10) áp cho **toàn lớp lỗi**, không chỉ 5 dòng mẫu.
- **Root cause**: rule chỉ có thể nhìn thấy số hiệu **trước** khi corrector mask chữ số; nếu chạy sau bước mask, pattern `\d{1,4}/\d{4}` không còn khớp → rule chết âm thầm (0 node đổi mà không báo lỗi).
- **Fix**: `_DOC_NUMBER_RE = (?<![sốSố])(?<!\w)(s|sô|só)(\s+)(?=\d{1,4}/\d{4})` chạy **ngay sau** vòng phrase, **trước** `_TAIL_RE` và trước bước mask số; lookahead `N/YYYY` + lookbehind `(?<!\w)` giới hạn phạm vi (chữ `s` trần không có số hiệu không bị đụng).
- **Enforcement**: đo phạm vi trước khi áp → **92 node/corpus, 0 vi phạm chữ số**; golden fixture `backend/tests/fixtures/p16_doc_number_rule.json` (98 occurrence / 92 node) + test `test_rule_covers_the_owner_approved_damage_class`; bất biến sau áp: `test_runtime_corpus_has_no_remaining_doc_number_damage` → **0** node còn lỗi; `audit_corpus_freshness` PASS (7335 = 7335 = 7335).

## 60. Number Lock Từ Chối Tách Run Số Dính → Dòng Chữ Ký Điện Tử Không Đi Qua Corrector (P16)
- **Symptom**: rule chữ ký điện tử (chuẩn hoá `CHINHPHU.VN Thời gian ký: 12.12.2023 15:02:49 +07:00`) **không** được áp qua corrector dù plan yêu cầu; node `thông_tư_105_text_1` vẫn giữ `12.12.202315:02:49+07:00`.
- **Root cause**: `scripts/correct_processed_text.py` so `Counter(_digit_runs(before)) != Counter(_digit_runs(after))` trên **chuỗi run số** → `['12.12','202315','02','49','07','00']` ≠ `['12.12','2023','15','02','49','07','00']` → lock **từ chối** thay đổi (đúng mục đích: không cho tách/ghép số trong corpus y tế).
- **Fix**: **không** nới lock. Chuyển thành script patch riêng `scripts/patch_signature_timestamp.py` — dry-run mặc định, allowlist **đúng 1 node id** (`thông_tư_105_text_1`), chỉ field `content`, backup + atomic write, và **ghi rõ** delta digit-run vào báo cáo (`p16_signature_timestamp.apply.json`) để không giấu sai lệch.
- **Enforcement**: `correct()` cố tình **không** đụng dòng chữ ký (test `test_signature_line_is_not_touched_by_the_corrector`) → tránh lệch giữa corpus và hiển thị lúc trả lời; sau apply, node chứa đúng target của owner, chạy lần 2 = **0 đổi**.

## 61. `scripts/ingest_chunks_to_qdrant.py` Không Có CLI — Chạy `--help` Vô Tình Xóa Collection (P16)
- **Symptom**: chạy `ingest_chunks_to_qdrant.py --help` để xem tuỳ chọn → script **không có argparse**, chạy thẳng `main()`: in `Recreating clean collection 'vietnamese_legal_docs'...`, **xoá collection**, rồi bị pipe cắt giữa lúc load model → store rơi vào trạng thái lơ lửng (tiến trình bị kill).
- **Root cause**: script là "one-shot importer" không có lớp CLI; mọi lệnh kèm cờ đều bị bỏ qua → `--help` chạy nguyên tác vụ phá hủy.
- **Fix**: sau sự cố, WAL của local store chưa flush nên collection giữ nguyên **7.338 point** (không mất dữ liệu) nhưng payload đã cũ → chạy lại ingest **đầy đủ** (7335 chunk / 187,8s) rồi `rebuild_critical_rules.py` để upsert lại 3 rule anchor (id 7336-7338) → **7.338 point, status green**.
- **Enforcement**: đo lại bằng `audit_corpus_freshness` (processed 7335 = bm25 7335 = qdrant chunk 7335, stale 0, `field_drift {}`) + `audit_index_consistency` + `audit_vector_store` → PASS. Luật: **không** chạy script ingestion bằng cờ `--help`; kiểm tra argparse bằng `grep add_argument` trước.

## 62. Bản Copy Script Trong Cây Thí Nghiệm Thiếu Number Lock (P17)
- **Symptom**: `data_experiments/qwen3.5-2b/scripts/correct_processed_text.py` chỉ **51 dòng** (bản root tracked: 404 dòng) → **không** có 2 lock (digit-run + signed-value). Nếu dùng nhầm bản này để apply lên corpus thí nghiệm thì có thể **tách/ghép số trong bảng điểm NVQS** mà không báo vi phạm.
- **Root cause**: cây thí nghiệm là snapshot theo thời điểm; các script được copy vào đó không được đồng bộ khi root thêm lock (P13).
- **Fix**: P17 **bắt buộc** gọi script **gốc tracked** `scripts/correct_processed_text.py` với `--processed-dir data_experiments/qwen3.5-2b/data/processed` → cùng code path, cùng lock, có backup + report riêng. Đo trước khi apply: **1.819 field**, **0** vi phạm lock, 2 node `retokenized_numbers` (tách số dính — lock cho phép vì multiset digit-run giữ nguyên).
- **Enforcement**: report `p17_experiment_corrections.apply.json` (`violations: 0`); diff sau apply: **0** vi phạm digit-run, **0** field khác ngoài `content`; dry-run lần 2 = **0** đổi.

## 63. `app.core.paths` Resolve Theo `SCAN2RAG_ROOT`, Không Theo CWD (P17)
- **Symptom**: `ingest_chunks_to_qdrant.py` lấy input bằng `glob("data/processed/*.json")` (**CWD-relative**) còn `LegalVectorStore` lấy store từ `app.core.paths.QDRANT_DB` (**env `SCAN2RAG_ROOT`**) → chạy sai thư mục sẽ **xoá/ghi nhầm store runtime** trong khi nạp chunk thí nghiệm.
- **Root cause**: `backend/app/core/paths.py` dùng `SCAN2RAG_ROOT` → `Path(__file__).parents[3]` → `/app` (đúng cho Docker nhưng không theo CWD); script ingestion lại dùng glob tương đối → 2 nguồn đường dẫn lệch nhau.
- **Fix**: mọi lệnh đọc/ghi stack thí nghiệm phải có **cả hai**: `SCAN2RAG_ROOT=<repo>/data_experiments/qwen3.5-2b` **và** CWD = `<repo>/data_experiments/qwen3.5-2b` (+ `PYTHONPATH=<repo>/backend` vì bản script trong cây thí nghiệm insert `ROOT/"backend"` không tồn tại).
- **Enforcement**: đã verify bằng `python -c "from app.core.paths import ROOT, DATA_DIR, BM25_INDEX, QDRANT_DB"` → trỏ đúng cây thí nghiệm; audit freshness **experiment-bound** (`audit_p17_freshness.py`) vì script root là ROOT-relative (luôn audit runtime).

## 64. Rebuild `build_clean_corpus.py` Xóa Phiếu Owner Và Sinh Sheet Rỗng (P17)
- **Symptom**: `build_clean_corpus.py` ghi đè **cả** `P9_CLEAN_CORPUS_SAMPLES.md` **và** `P9_CLEAN_CORPUS_VALIDATION.json`; mẫu lấy từ node **bị đổi** → sau khi corpus đã correct, `nodes_changed = 0` → sheet mới có **0 dòng mẫu**, 20 dòng review của owner biến mất (đã xảy ra ở round-2, trap §51).
- **Root cause**: generator lấy mẫu = "node mà corrector sẽ sửa"; đó là một mục đích **đúng** (mẫu để owner soi lỗi), nhưng nó không biết review đã nằm trong file đó.
- **Fix**: P17 dùng `restore_p9_owner_review_sheet.py` (máy owner): đọc phiếu đã backup → trích **nguyên văn** khối ký + 20 dòng review → ghép vào sheet mới dưới nhãn lịch sử + đo trạng thái từng dòng "Sửa lỗi" bằng cách so target của owner với corpus hiện tại; script **từ chối chạy** nếu phiếu backup không có khối ký hoặc không đúng 20 dòng.
- **Enforcement**: backup phiếu **đã có khối ký** (sha256 `87733F0B…1607`) trước khi rebuild; sau restore: 20 dòng + khối ký còn nguyên văn, `hitl_sample.reviewed=true` + `reviewer` + `review_date`; đối chiếu bằng diff với backup.

## 65. Bản Copy Dataset Acceptance Trong Cây Thí Nghiệm Có Expectation Drift (P17, QA v2)
- **Symptom**: lần đo **đầu tiên** của stack thí nghiệm ra **47/50 doc · 25/27 page**, fail citation ở AC-11/AC-12/AC-14 (answer + semantic vẫn 55/55 · 27/27). Agent quy chụp nguyên nhân là "canonical store thí nghiệm còn cũ" → **claim sai**, và đối chiếu "2 dataset giống nhau" cũng sai vì nó so key `expected` — **cả hai dataset đều không có key đó** → `None == None` → báo "0 diff".
- **Root cause**: P14 sửa expectation của AC-11/AC-12/AC-14 trong dataset **root** (`scripts/acceptance_questions.json`); cây thí nghiệm giữ **bản copy pre-P14** → lần đo đầu tiên bị chấm theo bộ expectation đã bị owner thay thế. Đây là **drift dữ liệu đo lường**, không phải lỗi sản phẩm.
- **Fix**: sync **đúng 6 field** (`expected_document_ids` + `expected_pages` của AC-11/AC-12/AC-14) từ dataset root → dataset thí nghiệm **trùng byte-for-byte** dataset root (sha256 `5f004ba2…`; bản pre-sync sha256 `d497348a…`, backup `_backup/p17_dataset_sync_20261210T100154Z/`). Không sửa query, không sửa `expected_answer_tokens`, không nới threshold.
- **Enforcement**: **regrade cùng kết quả đã lưu** (không gọi lại LLM) → dataset pre-sync **47/50 · 25/27** (miss AC-11/12/14) vs dataset owner duyệt **50/50 · 28/28** (0 miss); giữa hai lần chấm không có thay đổi text corpus / canonical fact. Sau sync: 3 run **55/55 · 27/27 · 50/50 · 28/28**, 3/3 giống hệt, parity tuyệt đối với runtime v23. **Luật**: so dataset bằng **toàn field** (duyệt key thật), và **regrade trước khi kết luận root cause**.

## 66. Console cp932 Làm Crash `correct_processed_text.py` (P17, QA v2)
- **Symptom**: `backend\.venv\Scripts\python.exe scripts\correct_processed_text.py --dry-run ...` trên console Windows mặc định → `UnicodeEncodeError: 'cp932' codec can't encode character '\xf4' in position 2: illegal multibyte sequence` (ký tự hỏng đầu tiên là `ô` trong `thông_tư_105.json`), exit **1**, **không** có report → dễ tưởng script lỗi dữ liệu.
- **Root cause**: script in tên file tiếng Việt (`thông_tư_105.json`) ra stdout; console cp932 không encode được `ô` (ký tự hỏng đầu tiên, vị trí 2) — `ư` (`\u01b0`) chưa tới đâu đã hỏng.
- **Fix**: chạy với `PYTHONUTF8=1` (hoặc `PYTHONIOENCODING=utf-8`) → exit 0, report ghi đủ. Script mới `scripts/patch_signature_timestamp.py` đã tự `sys.stdout.reconfigure(encoding="utf-8")` nên không dính.
- **Enforcement**: mọi lệnh dry-run/audit trong tài liệu kèm `PYTHONUTF8=1`; khi đọc kết quả tiếng Việt, dùng python `json.dumps(..., ensure_ascii=True)` thay vì tin render của console (trap §56).

## 67. `MODULE_MAP.md` Trộn Hai Quy Ước Đếm Dòng (P17, QA v2)
- **Symptom**: bảng 70 row viết tay, **lẫn lộn hai quy ước** (đa số là *tổng số dòng*, một số là *dòng không rỗng*) → phải đo lại toàn bảng: **61** ô số phải viết lại (đo được từ net diff `git diff -U0`), trong đó **8** row sai dù đổi quy ước nào (`vlm_rectifier`, `ocr_pipeline`, `compare_graph`, `corpus_graph`, `medical_rows`, `answer_evidence_selector`, `review_canonical_fact`, `sync_canonical_review_decisions`); doc vẫn ghi "non-empty" ở cả dòng 3 và §Conventions.
- **Root cause**: số dòng được ghi tay ở nhiều thời điểm, lẫn **hai** quy ước (tổng dòng vs dòng không rỗng) và không có quy trình đo lại bằng script.
- **Fix**: chốt **một** quy ước = **tổng số dòng** (`len(Path(f).read_text(encoding="utf-8").splitlines())`); **bước regenerate** ghi **chỉ ô số** cho **61** row (mọi ô khác + CRLF giữ nguyên) và sửa text quy ước ở dòng 3 + §Conventions. **Riêng phần tài liệu P16** (ngoài bước regenerate) có **2** thay đổi **có chủ ý**: mô tả row `backend/app/ingestion/vietnamese_corrector.py` được bổ sung rule `_DOC_NUMBER_RE` (rule mới của P16) và **thêm** row `scripts/patch_signature_timestamp.py` (script mới của P16) — đây là tài liệu bắt buộc theo doc trigger table, **không** phải thay đổi do bước regenerate.
- **Enforcement**: script đo lại → **70/70** row khớp tổng số dòng, 0 file thiếu; phân loại diff (`git diff -U0`) → **61** ô số đổi · **1** row thêm · **1** mô tả row đổi (P16) · **2** dòng quy ước · **0** dòng lạ khác. `TESTING_GUIDE §1` giữ metric riêng ("Lines in test_vlm_rectifier.py | 59 (non-empty)") và ghi rõ quy ước non-empty **cục bộ** — không dùng chung quy ước với MODULE_MAP.

## 68. Một Trang PDF Có ≥2 Bảng Logic — Áp VL Theo Trang Xoá Bằng Chứng (P48)
- **Symptom**: `scripts/patch_p29_vl_appendix.py` ánh xạ **1 trang PDF → 1 node** (`{DOC_ID}_table_p{page}`) và xoá fragment còn lại bằng heuristic `hierarchy_path` "Mục II". Chạy lại với `--pages 49` sẽ **ghi đè bảng Mục III** (tier A, owner đã ký) bằng dòng 191–205 và **xoá** `text_1068` (heading Mục III) + `text_1069` (câu dẫn) — mất đúng bằng chứng đã được owner xác nhận. Đây là gốc rễ P29 → P37 (gate 71/78 → revert toàn bộ) và P39 (VL round 2 bị chống định).
- **Root cause**: mapping **page-level** giả định 1 trang PDF = 1 bảng logic. Thực tế TT105 p48 chứa **2** khối (dòng 176–186 và dòng 187–190), p49 chứa **2** bảng (Mục II dòng 191–205 và Mục III danh mục bệnh miễn đăng ký nghĩa vụ quân sự). `p48.txt` còn có **2 separator** trong một file → gate `score-review` (`OcrVisionAuditor`) fail khi node TABLE có >1 separator. Ngoài ra heading "13. Bệnh Phụ khoa" trong file VL nằm **ở đầu file** (sai vị trí so với PDF) → adopt nguyên khối còn đặt heading sai chỗ.
- **Fix**: adopt VL **theo table block**, không theo trang — `scripts/patch_p48_node_level_appendix.py` đọc manifest `docs/quality/appendix_table_adoption.json` (mỗi entry = 1 bảng logic: `vl_block_index`, `content_sha256`, `target_node_id`, `drop_node_ids`, `owner_ruling_ref`); entry `status != approved` **không** bao giờ được áp dụng, node owner-verified không bị đụng nếu thiếu `owner_ruling_ref`, `thông_tư_105_table_p49` (Mục III, tier A) được giữ nguyên.
- **Enforcement**: gate `appendix-fidelity` (`scripts/audit_appendix_fidelity.py`) báo cáo **số bảng logic thật** mỗi trang (node TABLE + nhóm fragment vs số bảng VL) và drift score-cell; đo 2026-12-14 (sau rework QA lần 4): **14/27 trang phụ lục** là multi-table, chỉ **2/38 bảng VL** đã được corpus phủ đúng (p37, p38), **318 điểm thật** của VL chưa có trong corpus (VL 848 ô / 827 điểm vs corpus 581 ô / 510 điểm — ô chữ giải thích không tính là điểm, điểm được canonicalize trước khi so). Sửa **nhãn trang**: p48 = printed 26, p49 = printed 27, p50 = printed 28 (ghi chú P39 "Mục III ở trang PDF ~50" là **sai** — Mục III nằm cùng PDF p49 với dòng 191–205).

## 69. Ghi Theo Multiset Điểm — Hoán Đổi Điểm Giữa 2 Dòng Vẫn Xanh (P48, QA v3)
- **Symptom**: gate đo fidelity báo `missing_cells = 0`, `extra_cells = 0` (xanh) trong khi VL có `TT191 = 4`, `TT192 = 5` và corpus có `TT191 = 5`, `TT192 = 4` — điểm bị **gán nhầm dòng** mà metric không thấy. Vì `score_drift` so **multiset toàn trang**, hai giá trị sai chỗ triệt tiêu nhau.
- **Root cause**: đếm ở **mức ô** (cell) không giữ quan hệ "ô này thuộc dòng nào"; dòng là đơn vị ngữ nghĩa, mà dòng trong bảng phụ lục là **số TT** (dòng con `- Vô kinh` thuộc TT của dòng cha). Tên bệnh OCR mất dấu ("Sùi mào gà (Papyloma) hu môn, sinh duc") nên **không** dùng tên làm khoá so sánh.
- **Fix**: `compare_scored_rows` trong `scripts/appendix_fidelity_core.py` so theo **nhóm TT**: khoá dòng = số TT, giá trị = multiset điểm của dòng đó (điểm của dòng cha + các dòng con), bỏ qua ô không phải giá trị điểm (`is_score_value`: số 1–2 chữ số tuỳ chọn hậu tố `T` và khoảng `4-5-6` — regex **không** giới hạn riêng 1–6; loại ô trống, marker `E`, ô chữ như "Tính điểm theo mục 137", và tên bệnh nằm nhầm cột điểm của bảng 2 cột). Kết quả: mỗi lệch được báo theo TT với `reason` = `row_missing` / `score_missing` / `score_mismatch`.
- **Enforcement**: đo 2026-12-14 (sau rework QA lần 4) — **747 dòng có điểm** ở VL (56 dòng cha tự có điểm + 691 dòng con có điểm, trên 198 dòng cha có ≥1 điểm) → **72 nhóm TT khớp · 103 nhóm TT thiếu · 22 nhóm TT lệch điểm · 0 nhóm mơ hồ · 18 nhóm TT chỉ có ở corpus** (báo; chặn `ADOPTED` nhưng không tự nó làm trang thành PARTIAL). Con số **318 điểm thật** là metric *điểm*; metric *ô* (848 ô VL / 581 ô corpus) chỉ là chẩn đoán và **không** được dùng làm tiêu chí "dòng thiếu điểm" (ô chữ "Tính điểm theo mục 137" không phải điểm). Test chống hồi quy: `backend/tests/test_appendix_fidelity.py::test_compare_scored_rows_detects_a_swapped_score`, `..._flags_a_swap_inside_one_tt`, `..._reports_an_extra_occurrence`.

## 70. Ghi Nhiều Layer Độc Lập — Một Layer Từ Chối, Layer Khác Vẫn Bị Ghi (P48, QA v3)
- **Symptom**: công cụ adopt áp entry lên 3 layer (runtime / experiment / clean); nếu **một** layer từ chối (thiếu node, thiếu owner ruling) mà tool chỉ "bỏ qua entry đó", các layer khác **vẫn được ghi** và tool trả exit **0** → runtime đã adopt, experiment chưa, clean đã → rebuild index sau đó có thể lấy nội dung từ layer khác nhau, khó truy nguyên.
- **Root cause**: vòng lặp theo từng layer ghi ngay khi layer đó xong; không có bước **preflight** xuyên suốt trước khi ghi, và exit code không phản ánh việc có layer nào bị từ chối.
- **Fix**: `scripts/patch_p48_node_level_appendix.py` chạy `--apply` theo **transaction**: (1) preflight validate **mọi** entry trên **cả 3** layer; (2) nếu có bất kỳ lỗi nào → in `REFUSED`, in `ABORT`, **không ghi layer nào**, exit **1**; (3) chỉ khi cả 3 layer sạch mới backup + ghi atomic + report.
- **Enforcement**: `PROTECTED_NODE_IDS = {thông_tư_105_table_p49, thông_tư_105_text_1068, thông_tư_105_text_1069}` (bằng chứng Mục III) — **không** replace, **không** drop, kể cả khi manifest đã ký; `action` chỉ nhận `create_node` / `replace_node` (mọi action khác bị từ chối, không rơi vào nhánh create). Phép thử synthetic trên **bản corpus thật copy ra temp** (7 kịch bản, chạy **in-process** để không bao giờ chạm đường dẫn thật: 1 layer từ chối / replace Mục III / drop Mục III / action lạ / entry chưa owner ký / lỗi ghi lớp 2 / entry hợp lệ) → 4 kịch bản đầu **exit 1, 0 byte corpus nào đổi**, entry chưa ký **exit 2**, lỗi ghi **exit 1 + mọi lớp đã ghi được khôi phục từ backup**, entry hợp lệ ghi đủ 3 lớp + backup + report. Test: `backend/tests/test_appendix_fidelity.py::test_main_aborts_the_transaction_when_one_layer_refuses`, `..._rolls_back_every_layer_when_a_write_fails`.

## 71. Detector Header So Khớp Chính Xác — Bỏ Sót Biến Thể OCR Của Chính Pipeline (P48, QA v4)
- **Symptom**: gate đo fidelity báo **PARTIAL 23 / SCORES_PRESENT 2 / ADOPTED 2**, **711 dòng có điểm**, **554 ô điểm** thiếu — trong khi bộ đo "nhạy" (dùng đúng bộ hint của pipeline) cho ra **PARTIAL 24 / SCORES_PRESENT 1**, **722 dòng**, chỉ **324 điểm** thiếu. Số liệu "đẹp" của gate **đã** bỏ sót 13 khối bảng thật: corpus `Điêm` ×8, `Diêm` ×2, `Dié` ×2; VL `Diểm` ×1.
- **Root cause**: detector header của audit so khớp **chính xác** chuỗi `"điểm"`, trong khi pipeline ingest (`app.ingestion.table_structure`) dùng bộ hint **fuzzy** (`diem`, `điem`, `iem`, `dim`, `đim`, `die`, `ieam`) + thuật toán fold NFKD bỏ dấu phụ. Hai bên không dùng chung detector ⇒ audit **không nhìn thấy** đúng những bảng mà pipeline đọc được ⇒ mọi metric (drift ô, dòng có điểm, nhóm TT) bị lệch theo hướng "trông có vẻ ổn".
- **Fix**: `scripts/appendix_fidelity_core.py` dùng **cùng bộ hint + cùng thuật toán fold** với `app.ingestion.table_structure` (`HEADER_HINTS`, `normalize_header`); report thêm chẩn đoán `header_diagnostics` (khối nào **không** nhận diện được cột điểm) để khối bị bỏ qua **hiện ra** thay vì biến mất. Test `test_header_detection_matches_the_ingestion_pipeline` ràng buộc hai bên (đổi hint ở pipeline ⇒ test đỏ).
- **Enforcement**: đo 2026-12-14 sau rework QA lần 4 — **747 dòng có điểm** ở VL · **72 nhóm TT khớp · 103 thiếu · 22 lệch · 0 mơ hồ · 18 nhóm chỉ có ở corpus** · **1 bảng VL** không có cột điểm + **1 bảng VL không có separator** + **0 bảng corpus không có cột điểm** (được báo rõ trong `header_diagnostics`; trước rework lần 4 là corpus 2 — bộ chọn cột chỉ nhìn dòng header đầu tiên nên 2 bảng corpus mà pipeline vẫn đọc được bị báo là "không có cột điểm"). Bộ hint của pipeline **không** được sửa ở P48 (sửa ⇒ đổi hành vi ingest ⇒ cần owner duyệt riêng); parity được test trên **kết quả chọn cột của từng khối** (`test_score_column_selection_matches_the_pipeline_on_every_block`).

## 72. TT Không Phải Identity Duy Nhất — Hoán Đổi Điểm Trong Cùng TT Bị Giấu (P48, QA v4)
- **Symptom**: hai dòng **cùng số TT** (thực tế có trong `data/_backup/p29_vl_texts/p27.txt`: TT 29 xuất hiện 2 lần) đổi chỗ điểm cho nhau ⇒ so theo multiset của nhóm TT vẫn **xanh** (`matched=1, mismatched=0`).
- **Root cause**: khoá so sánh là **số TT**, mà số TT **không duy nhất** trong phụ lục; đổi điểm giữa hai dòng cùng TT giữ nguyên multiset của nhóm ⇒ hai lỗi triệt tiêu nhau.
- **Fix**: identity của dòng thành **(TT, occurrence)** — occurrence là thứ tự xuất hiện của dòng đó trong cùng TT; so chuỗi điểm theo từng occurrence. Khi chuỗi lệch **nhưng** multiset của cả nhóm vẫn bằng nhau (điểm đã **di chuyển giữa các dòng của nhóm**) ⇒ phân loại `duplicate_tt_ambiguous` và **không** tính là `matched` (bằng chứng không đủ để quy trách nhiệm cho dòng nào).
- **Enforcement**: test `test_compare_scored_rows_flags_a_swap_inside_one_tt` (hoán đổi trong cùng TT ⇒ `matched=0`, `mismatched=0`, `ambiguous=1`); metric `ambiguous_tt_groups` có mặt trong summary + từng trang. Đo corpus thật 2026-12-14: **0 nhóm mơ hồ** (không có hoán đổi nào trong corpus hiện tại) — con số này **phải** được giữ 0 sau mỗi lần adopt.

## 73. Transaction Chỉ Atomic Ở Mức Validation — Không Rollback Khi Ghi Lỗi, Và Ghi Sai Schema Lớp Clean (P48, QA v4)
- **Symptom**: fault injection (lỗi ghi ở lớp thứ 2) để lại `runtime=true, experiment=false, clean=false` — lớp 1 **đã adopt**, lớp 2/3 chưa ⇒ đúng failure mode mà P48 tuyên bố đã chặn. Song song, writer của lớp clean ghi `hierarchy_path` thành **chuỗi repr** `"['Chương V', …]"` trong khi **6756/6756** record hiện có dùng **list** ⇒ một apply hợp lệ làm lớp clean lệch schema với toàn bộ corpus.
- **Root cause**: (1) `write_atomic_json` ghi từng lớp **ngay** khi lớp đó xong — atomic **từng file**, không atomic **cả transaction**; chỉ có bước preflight là xuyên suốt; (2) chỗ ghi `hierarchy_path` dùng `str(list(...))` (repr) thay vì `list(...)`, và không có bước kiểm schema trước khi ghi.
- **Fix**: `commit_layers()` **stage cả 3 lớp** (ghi file tạm, chưa thay thế) → validate schema → mới `os.replace` lần lượt; nếu bất kỳ lần ghi nào lỗi ⇒ **khôi phục mọi lớp đã commit từ backup** và trả exit **1**. `clean_layer_record()` + `apply_to_clean_layer()` dùng `list(...)`; `validate_layer_schema()` chặn lớp clean có `hierarchy_path` không phải list.
- **Enforcement**: test `test_main_rolls_back_every_layer_when_a_write_fails` (fault injection lớp 2 **và** lớp 3 ⇒ cả 3 lớp **khớp byte** trước đó, không có report) và `test_main_refuses_to_write_an_inconsistent_clean_schema` (exit 1, 0 byte đổi). Phép thử synthetic trên bản corpus thật copy ra temp: 7/7 kịch bản đạt. Bài học vận hành: **script kiểm chứng phải trỏ tool vào bản copy** — lần chạy đầu của P48 đã vô tình ghi 1 node thử vào corpus thật (đã khôi phục nguyên trạng từ backup pre-write của chính tool: sha256 runtime `75e95791…`, experiment `f7419b3b…`, clean `c9f1c7cc…`, mtime về 12/12/2026).

## 74. Parser Chỉ Mở Khối Tại Separator — Bảng Thật Không Có Separator Biến Mất Khỏi Mọi Metric (P48, QA v5)
- **Symptom**: gate báo TT105 **p25** là `SCORES_PRESENT` với **1** điểm; trong khi VL p25 có một bảng thật (header `TT | Bệnh tật | Điểm` ở **dòng 9**, **34 dòng dữ liệu**, **25 điểm** trong riêng run này — 26 điểm là tổng của cả trang, gồm 1 điểm ở run đầu trang — **không có dòng separator**). Sau khi parser nhận thêm run này: p25 = **PARTIAL**, **26** điểm, **8** điểm thiếu, dòng **2 khớp / 2 thiếu / 1 lệch**; tổng toàn cục đổi từ **802** lên **827** điểm VL, trạng thái từ `PARTIAL 24 · SCORES_PRESENT 1` thành `PARTIAL 25`.
- **Root cause**: `split_table_blocks()` coi **separator là điểm bắt đầu khối**; một bảng mà header đi liền ngay dòng dữ liệu (rất phổ biến khi OCR đánh rơi dòng `| --- | --- | --- |`) **không tạo ra khối nào** ⇒ không chỉ mất bảng đó mà mất **toàn bộ điểm** của nó trong mọi metric (drift ô, dòng có điểm, nhóm TT) — và gate vẫn **xanh** vì nó chỉ so những gì nó đọc được.
- **Fix**: `split_table_runs()` nhận **mọi run** (có separator và không separator) và gắn nhãn: run không separator mà **ô đầu là số** là **dòng nối** của bảng trước (không phải bảng), còn lại là **bảng thật**. `table_runs()` trả các bảng thật; mọi hàm đo dùng `table_runs()`. Adoption **giữ nguyên** hợp đồng cũ: `split_table_blocks()` (chỉ run có separator) là API của manifest ⇒ **index block không đổi**, và bảng không separator **không bao giờ** được adopt (gate `score-review` cần 1 header + 1 separator).
- **Enforcement**: report có chẩn đoán `blocks_missing_separator` (VL 1 · corpus 0) và `blocks_without_score_header` (VL 1 · corpus 0 — số corpus 0 là sau rework QA lần 4 khi cột điểm được chọn bằng vòng quét của pipeline; trước đó là 2) ⇒ **bảng nào không được đọc thì phải hiện ra**, không được biến mất. Test `test_a_table_without_a_separator_is_still_measured`, `test_a_continuation_run_is_not_counted_as_a_table`.

## 75. So Điểm Bằng Chuỗi Thô — `"6."` ≠ `"6"` Sinh Cặp Missing/Extra Giả (P48, QA v5)
- **Symptom**: p44 báo thiếu `"6"` **và** dư `"6."`; p47 báo thiếu `"4 - 5 - 6"` **và** dư `"4-5-6"` — cùng một giá trị, hai cách viết của OCR. Tổng `extra_point_values` = **19** trong khi không có một điểm nào thật sự dư.
- **Root cause**: `score_drift()` đưa **ô thô** vào `Counter` trong khi helper `normalize_score_value()` (bỏ khoảng trắng, bỏ dấu chấm cuối) đã tồn tại nhưng **không** được dùng ⇒ hai lỗi cùng một nghĩa triệt tiêu nhau nhưng vẫn được báo.
- **Fix**: canonicalize **trước** khi so (`normalize_score_value`), giữ ô thô trong chẩn đoán `*_raw_non_score_cells`; `metric_semantics` ghi rõ quy tắc (`6.` = `6`, `4 - 5 - 6` = `4-5-6`).
- **Enforcement**: test `test_score_drift_canonicalises_the_point_values`; sau fix các cặp missing/extra giả biến mất — `extra_point_values` toàn phụ lục về **0** ở thời điểm fix (trước đó 19); sau rework QA lần 4 (cột điểm chọn theo pipeline) là **1** điểm dư thật ở p24 (corpus có giá trị VL không có), không phải cặp giả.

## 76. Manifest Drop Chính Target — Adopt Rồi Xoá, Vẫn Báo `APPLIED` (P48, QA v5)
- **Symptom**: entry `replace_node` với `target_node_id = thông_tư_105_table_p48` **và** `drop_node_ids = ["thông_tư_105_table_p48"]` ⇒ tool báo `APPLIED` nhưng node target **không còn** trong cả 3 lớp (vừa replace xong bị xoá ngay sau đó).
- **Root cause**: validation không cấm target nằm trong danh sách drop; thứ tự `replace → drop` khiến node vừa adopt biến mất, và báo cáo không kiểm tra lại sự tồn tại của target sau khi ghi.
- **Fix**: `validate_entry()` từ chối khi `target_node_id ∈ drop_node_ids`; thêm `targets_missing()` — sau khi dựng payload, **target phải có ở cả 3 lớp**, nếu không ⇒ `ABORT`, exit **1**, **không** ghi lớp nào.
- **Enforcement**: test `test_validate_entry_rejects_an_entry_that_drops_its_own_target`; phép thử synthetic trên bản copy (exit 1, 0 byte đổi).

## 77. Baseline Làm Yếu — Strict Gate Bị Vô Hiệu Hoá Mà Không Ai Thấy (P48, QA v5)
- **Symptom**: sửa **bản copy** của baseline theo 3 kiểu — hạ trạng thái `ADOPTED → PARTIAL`, **xoá** trang 37, **xoá** `adopted_nodes` của trang 37 ⇒ gate `--strict` vẫn **PASS** (exit 0). Đổi sha256 của node thì mới fail.
- **Root cause**: `baseline_failures()` chỉ so **những trang có trong baseline** ⇒ baseline bị làm yếu ⇒ không còn gì để so; không có digest/schema độc lập nào phát hiện việc làm yếu.
- **Fix**: (1) gate kiểm tra **tính đầy đủ**: mọi trang mà report gọi là `ADOPTED` phải có trong baseline, đúng trạng thái `ADOPTED`, và có ít nhất một node với sha256 hợp lệ; mọi trang trong baseline phải có trạng thái hợp lệ, không lặp trang, sha256 phải là 64 ký tự hex; (2) **ghim digest** của file baseline trong `kit.config.json` (`--baseline-sha256`) ⇒ mọi thay đổi byte trên baseline đều lộ; (3) baseline giờ ghi **đủ 27 trang** (trước chỉ 2) và có lệnh `--write-baseline` để tạo có kiểm chứng.
- **Enforcement**: test `test_baseline_failures_detects_a_weakened_baseline` (5 biến thể: xoá trang, hạ trạng thái, xoá node, đổi sha, sai digest); gate `appendix-fidelity` trong `kit.config.json` truyền `--baseline-sha256`; **cập nhật baseline là hành động có chủ đích** — owner ký thay đổi corpus rồi mới chạy `--write-baseline` và ghim digest mới **cùng commit**.

## 78. Adopt Một Phần Trang Nhiều Khối — Vẫn Được Ghi `ADOPTED` (P48, QA lần 4)
- **Symptom**: chỉ owner-sign **khối A** của TT105 p48 (trang có 2 khối có cột điểm) và xoá khối B khỏi cả 3 lớp ⇒ tool trả `exit=0` nhưng audit báo trang là **`ADOPTED`** trong khi `missing_point_values=6`, `missing_tt_groups=4`, `uncovered=1`. Sau khi baseline được ghim lại, `--strict` vẫn PASS ⇒ gate **chứng nhận** một trang chưa adopt đủ là đã adopt.
- **Root cause**: `audit_page()` đặt `status="ADOPTED"` ngay khi `adopted` có **ít nhất một** node — không kiểm "mọi khối có cột điểm đã được phủ chưa" và không kiểm drift. Việc adopt theo khối (đúng thiết kế) gặp ngữ nghĩa trạng thái theo trang (sai) ⇒ một phần adopt được tính là toàn phần.
- **Fix**: bất biến adopt của trang là **`adopted_blocks == scored_blocks`** (số khối VL có cột điểm mà node đã adopt phủ được) **và drift rỗng hai chiều** (không thiếu/dư điểm, không thiếu/lệch/mơ hồ/dư dòng). Baseline v3 lưu hai số này cho từng trang ADOPTED; `baseline_failures()` kiểm tra bất biến **trong baseline** và **so với trang đo được** ⇒ không thể ký một trang adopt một phần. Kèm: gate kiểm **đúng tập trang** (xoá trang PARTIAL / thêm trang giả đều fail kể cả khi re-pin digest), các node bảng cùng trang được nối bằng **dòng trống** (trước đây nối bằng `"\n"` gộp hai bảng thành một run), và cột điểm được chọn bằng **đúng vòng quét của pipeline** (mọi dòng của khối — sửa §71: trước đây core chỉ nhìn dòng header đầu tiên nên tại p24/p49 có bảng mà pipeline đọc được nhưng audit báo "không có cột điểm").
- **Enforcement**: test `test_a_partially_adopted_two_block_page_is_not_adopted`, `test_a_fully_adopted_two_block_page_is_adopted`, `test_an_extra_corpus_row_blocks_adopted`, `test_two_corpus_table_nodes_keep_their_boundary`, `test_score_column_selection_matches_the_pipeline_on_every_block`; proof synthetic kịch bản 16–19 (xoá trang PARTIAL, thêm trang giả, phá bất biến trong baseline ⇒ gate exit 1; adopt 1/2 khối end-to-end ⇒ không bao giờ ADOPTED). Đo lại sau fix: p37/p38 giữ bất biến 1/1 + drift rỗng ⇒ vẫn `ADOPTED`; corpus 510 điểm (p24: +2 điểm, +1 dư; thiếu 318, dòng thiếu 103, lệch 22).

## 79. Chunk VL Trang Thị Lực Lọt Ngữ Cảnh Làm Suy Biến Câu LLM — Hardening Matcher Tất Định Không Cứu Được (P57)
- **Symptom**: adopt TT105 p23 (VL đã sửa typo “Cần thị”×6 đối chiếu PDF + hardening candidate matcher quét điểm sau ô điều kiện) giữ nguyên provider/metric của cụm tất định AC-01/02/03/06/35 ở cả 2 lượt acceptance — nhưng macro đóng băng rớt **77/78 · 29/29 · 67/68 · 42/43**: AC-65 `answer_hit` true→false (đường LLM, 2 lượt ra 2 biến thể đều sai kỳ vọng đóng băng), AC-78 doc/page true→false (trích TT88 p.29 thay vì TT105 p.23).
- **Root cause**: chunk bảng thị lực VL p23 rất liên quan tới truy vấn thị lực nên lọt vào top-k ngữ cảnh của các câu **LLM-path**, đổi phân phối đáp án của LLM — cùng lớp cơ chế H0 đã chứng minh ở p24 (P56 bác bỏ giả thuyết trùng-ngữ cảnh H1 bằng thí nghiệm drop-all). Đây không phải lỗi matcher: AC-78 là `lm_studio_local` ở **mọi** trạng thái (kể cả baseline đạt), nên sửa đường tất định không thể cứu nó; chẩn đoán P53 (“deterministic-path nhạy chữ canonical”) chỉ đúng một nửa.
- **Fix / Enforcement**: rollback phẫu thuật đúng p23 theo cổng plan (entry `rolled_back` có bằng chứng; corpus/BM25/Qdrant/VL-text/baseline+digest byte-identical mốc P55-final; acceptance sau rollback 2 lượt **0 diff** so nền). Hardening matcher giữ lại trong code vì đúng phạm vi + có regression test (`test_candidate_score_ignores_diopter_digits_in_condition_cell`), nhưng **không** cấu thành điều kiện adopt. Luật cho p23/p24: chỉ adopt lại sau một milestone retrieval/context-packing (điều tra chunk nào lọt ngữ cảnh AC-65/AC-78 và vì sao) chứng minh bằng acceptance 0-diff — cấm suy luận “matcher đã sửa ⇒ trang đã adopt được”.

## 80. Rerank Bão Hoà Boost +2.0 Làm Window Cùng Node Đảo Thứ Tự Bằng Nhiễu — Bằng Chứng Nằm Ở Tầng Rerank, Không Phải Hybrid (P58)
- **Symptom**: trace A/B (canonical vs VL p23) cho AC-78: fused top-10 gần như giống hệt, nhưng top-5 rerank khác window sống sót của cùng một node bảng (`0863_w2` chứa hàng “−4D đến dưới −5D = 5” bị `w4` loạn thị hất ra ở B — 2.000 vs 2.005) ⇒ LLM mất đúng bằng chứng quyết định và bám chunk TT88 đứng #1 ở cả hai trạng thái. AC-65: chunk VL chỉ lọt vào fusion ở B (rank 11) rồi chiếm rerank #1 (2.054) nhờ cùng cơ chế boost.
- **Root cause**: `LegalReranker` cộng **+2.0** cho mọi chunk bảng khi query chứa token trần “điểm” (rộng hơn `_has_table_intent` của service vốn đòi “mấy điểm/bao nhiêu điểm”); các window cùng node đều bão hoà ~2.0 nên thứ tự sống sót trong top-5 do raw cross-encoder score nhiễu ±0.04 quyết định — và passage đã được linearize theo hàng khớp token query nên raw gần 0 với truy vấn số như “−4,5°”.
- **Fix / Enforcement**: chẩn đoán P58 (trace ở temp `p58_trace.json`) — sửa chữa thuộc giai đoạn 2 chờ owner duyệt riêng: (a) AC-78-type đi đường tất định containment thay vì phụ thuộc thứ tự rerank; (b) câu so sánh không strong-token bị **demote −2.0** chunk bảng (xem §81 — hai biến thể nhẹ hơn đều đã thất bại). Luật vận hành: khi một adopt làm suy biến câu LLM-path, **trace từng tầng** (fusion → guards → rerank) trước khi kết luận “ngữ cảnh xấu” chung chung — ở cả p23/p24, hybrid chính là tầng vô tội; cấm chữa bằng cách tăng top-k (chỉ thêm candidate cho rerank bão hoà chọn sai có hệ thống hơn).

## 81. Thu Hẹp Token Rerank Phá AC-60, Withholding Boost Không Cứu AC-65 — Chỉ Demote Chủ Động Mới Qua (P58)
- **Symptom**: hai biến thể sửa nhẹ đều trượt đúng một câu khác. (1) Thu hẹp `table_intent` của reranker (bỏ token trần “điểm”): canonical tụt **67/68 doc · 42/43 page** — AC-60 (câu “cho điểm theo thị lực nào”, không so sánh) mất boost nên citation trượt TT106→TT88 dù đáp án đúng. (2) Chỉ withholding boost cho câu so sánh (không phạt): adopted VL p23 vẫn **77/78** — window VL tụt xuống rerank #4 nhưng chỉ riêng sự hiện diện của nó trong context đã đủ làm LLM lạc khung (mất token kỳ vọng “dưới 19/10/không gọi nhập ngũ”).
- **Root cause**: boost +2.0 là con dao hai lưỡi theo **loại câu**, không theo từ khoá rời rạc: câu so sánh cần bằng chứng văn xuôi hai văn bản (bảng là nhiễu neo), câu hỏi điểm trực tiếp cần bảng (boost là cứu cánh). Token “điểm” xuất hiện ở cả hai loại nên không tách được bằng token-set; withholding cũng không đủ vì window vẫn lọt top-5 nhờ raw score.
- **Fix**: phân loại theo **cấu trúc câu**: comparative (“khác”/“so sánh”) + không strong-token bảng (“bảng/phụ lục/trang nào/mấy điểm/bao nhiêu điểm”) ⇒ **demote −2.0** chunk bảng (đối xứng boost); mọi trường hợp khác giữ nguyên hành vi gốc. Kèm containment tất định cho AC-78 (fallback parse “độ” + band [lo,hi)) để câu số không còn phụ thuộc thứ tự rerank. Proof: canonical + adopted đều **78/29/68/43**, metric-diff rỗng (chỉ AC-78 provider deterministic — chủ đích).
- **Enforcement**: test `test_reranker_table_boost_requires_real_table_intent` (stub model: so sánh→−2, “mấy điểm”→+2, AC-60-shape không-so-sánh→giữ boost) + 3 test containment; luật: mọi sửa rerank/packing phải qua cổng acceptance toàn bộ 78 câu ở **cả** trạng thái canonical lẫn adopted — sửa “đúng cục bộ” mà không đo hai trạng thái sẽ lặp lại AC-60/AC-65.

## 82. Drop Fragment Xóa Mất Bằng Chứng Neo Top-5 — Demote Không Cứu Được Thứ Đã Bị Xoá (P58 p24 proof)
- **Symptom**: proof p24 (biến thể P50: replace bảng VL + drop 25 fragment tier-B) đạt macro 78/29/68/43 nhưng AC-65 mất refusal-marker ở **cả 2 lượt** (11/78) với câu chữ dè dặt cụt — cùng kiểu suy biến đã thấy ở P50/P56 dù nay đã có rerank-demotion.
- **Root cause**: stage-trace trên trạng thái adopted cho thấy context cuối của AC-65 **không chứa chunk VL p24 nào** — cơ chế không phải injection mà là **evidence removal**: fragment canonical `thông_tư_105_chunk_0881` (trang 24, nội dung ghi chú “- Không nh hưng đn thị lực…”) vốn nằm trong top-5 rerank ở trạng thái canonical đã bị drop cùng 25 fragment, nên phía TT105 mất neo và LLM kết luận chung chung. Cả biến thể drop-all (P56) cũng drop fragment này ⇒ cùng một thất bại.
- **Fix / Enforcement**: chưa có fix — p24 hoãn với cơ chế đã biết. Hướng cho lần thử sau: drop **chọn lọc** (giữ lại node chứa fragment bằng chứng đang nằm top-5 của câu đóng băng liên quan) hoặc giữ toàn bộ fragment + chỉ replace bảng, rồi proof acceptance 0-diff như thường lệ. Luật: khi một adopt làm suy biến câu LLM-path, trace phải phân biệt ba cơ chế — injection (chunk mới vào context), displacement (chunk cũ bị hất khỏi top-5), và **removal** (chunk cũ không còn tồn tại trong corpus) — vì thuốc chữa của chúng ngược nhau (demote không khôi phục được thứ đã xoá). **Cập nhật cùng đợt:** biến thể drop-chọn-lọc (giữ `text_880`, drops=24) đã proof đạt cổng 0-diff (78/29/68/43 ×2, refusal 12/78, audit 27/27) và đã absorb chính thức (ruling `owner-ruling-2026-12-15-p58-p24`) — bằng chứng hai chiều (xoá fragment → trượt, giữ lại → đạt) được xác nhận.

## 83. Token Kỳ Vọng Đóng Băng Trói Wording Người Dùng + Bỏ Dấu Ở Index-Time Làm Xáo Trộn Pool (P59)
- **Symptom**: đổi wording thông điệp thiếu-fact sang ngôn ngữ thân thiện làm AC-52/53 trượt acceptance (dataset kỳ vọng token “1D” và cụm “chưa đủ fact canonical”/thay thế đã liệt kê “chưa đủ dữ liệu canonical”); đồng thời BM25 thêm token bỏ dấu ở index-time làm AC-27 (refusal-marker lật) và AC-39 (mất citation TT88) hồi quy dù corpus không đổi.
- **Root cause**: (1) `expected_answer_tokens`/`expected_answer_contains` của bộ đóng băng có thể chứa cả cụm nội bộ — wording mới phải giữ token spec chấp nhận (kể cả dạng thay thế đã liệt kê) thay vì tự do diễn đạt lại; (2) thay đổi `tokenize` toàn cục đổi điểm BM25 cho **mọi** truy vấn, kể cả truy vấn có dấu vốn không cần bỏ dấu — pool xáo trộn ngoài ý muốn.
- **Fix**: giữ token đóng băng bằng trong wording thân thiện (ghi chú trong ngoặc); bỏ dấu chuyển sang **query-time gated** — chỉ khi truy vấn không chứa dấu nào mới mở rộng qua vocab gốc, index/tokenize giữ nguyên hành vi cũ cho câu có dấu. Luật: sửa lớp trình bày/định tuyến vẫn phải qua acceptance 2 lượt như sửa retrieval — “chỉ đổi chữ” cũng có thể trượt cổng đóng băng.

## 84. Mốc Cuối Khoảng Bị Coi Là Điều Kiện Thứ Hai Khi Fold Không Chuẩn Hoá “đ” — Và Fallthrough Một Phần Ở Caller (P60)
- **Symptom**: phân rã câu “Cận thị từ -4D đến dưới -5D và viễn thị +2D” sinh thêm dòng giả “−5D trở lên được 6 điểm” — mốc cuối khoảng bị tính là một điều kiện điểm riêng, trả lời sai tự tin.
- **Root cause**: scanner kiểm tra gap bằng chuỗi ASCII “den”, nhưng `fold_text` giữ nguyên “đ” (“đến” → “đen”) nên điều kiện không bao giờ khớp với câu có dấu; chỉ câu không dấu mới đúng. Cùng đợt phát hiện fallthrough một phần: `_medical_row_answer` khi một cặp tỷ lệ không phân giải được vẫn rơi về trả lời một dòng đơn (âm thầm thiếu vế), và số mạch bị hút vào spec cận khi đứng sau mà không có reset theo từ khoá.
- **Fix**: chuẩn hoá gap (đ→d) và kiểm tra cả “den”/“duoi”/“toi”; reset loại điều kiện khi gap chứa “mach”/“huyet”; caller tỷ lệ chuyển all-or-nothing (thiếu một cặp → defer, không trả lời một nửa). Luật: mọi scanner chạy trên văn bản đã fold phải tự kiểm chứng với cả hai dạng có dấu và không dấu bằng test hồi quy dạng khoảng — fold của repo không đồng nhất với strip-dấu đầy đủ.

## 85. Không Gom Cả Trang Văn Bản Thường Thành Một Node Khi Absorb VL (P64)
- **Symptom**: absorb TT106 theo kiểu phụ lục (mỗi trang → 1 node markdown sạch, drop các node OCR nhỏ) làm acceptance tụt 76/78 answer, 65/68 doc, 41/43 page dù bản markdown đã hết lỗi chữ.
- **Root cause**: văn bản thường khác phụ lục — các clause ngắn (Khoản 8, ngày hiệu lực, Điều 7) nằm rải rác trong ~25 node/trang. Gom cả trang rồi để chunker cắt lại làm các clause đó bị hoà vào khối lớn, mất khả năng trích dẫn đúng trang/clause. Với bảng phụ lục (1 node/khối) cách gom này đúng; với văn bản thường thì sai mô hình dữ liệu.
- **Fix/Enforcement**: absorb văn bản thường phải ánh xạ **đoạn markdown → từng node/clause cũ** theo thứ tự và heading, giữ granularity; không thay bằng một node trang. Mọi absorb kiểu này phải qua acceptance 2 lượt — “chữ sạch hơn” không đủ điều kiện. Rollback phải lấy runtime từ snapshot, không chỉ từ backup tool: tool từng ghi đè runtime 1255 node bằng bản experiment 1222 node.

## 86. Thay Toàn Bộ Nội Dung Node Bằng Markdown Sạch Cũng Có Thể Làm Hồi Quy Retrieval (P65)
- **Symptom**: căn chỉnh VL-1.8 vào đúng 1255 node TT106 (giữ id/page/breadcrumb, chỉ thay chữ) vẫn cho acceptance 77/78 answer, 67/68 doc ở 2 lượt ổn định — dù bản markdown đã hết lỗi chữ.
- **Root cause**: ngữ cảnh truy xuất của câu đóng băng không chỉ phụ thuộc chữ sạch mà còn phụ thuộc **độ dài/chunkid/điểm BM25 của từng clause**. Khi toàn bộ 1255 node đổi nội dung, points giảm 7173→7106, phân phối rerank đổi: câu phân loại thể lực chọn TT106 (4 loại) thay vì TT88/TT105 (6 loại), câu so sánh TT106/TT105 mất refusal-marker, một câu rơi fallback LLM.
- **Fix/Enforcement**: không absorb diện rộng theo kiểu “thay tất cả node sạch hơn”. Dùng **patch có chọn lọc** theo từng nhóm node có lỗi rõ, đo acceptance sau mỗi nhóm. Luật: `clean text ≠ safe absorb` — mọi thay đổi nội dung diện rộng phải chứng minh bằng acceptance 0-diff như mọi đợt corpus trước. P66 hiện thực hóa luật này bằng evidence layer opt-in + patch 5 node pilot, acceptance giữ nguyên.

## 87. Lớp Đối Chiếu VL-1.8 Được Nối Vào Prompt Là Suy Biến Hành Vi, Không Phải "Cải Tiến UI" (P67 → P68)
- **Symptom**: bật cờ evidence để "xem thử nguồn VL-1.8" trong 28 câu đo → 24/28 câu y hệt nhưng **4/28 đáp án đổi**, trong đó Q15 suy diễn sai ("Chẩn đoán ≥5 điểm" bị dùng cho cận −5D), Q17 diễn đạt kém; 0 câu HTML thô. Bật cờ trong lúc chỉ muốn "đối chiếu bằng mắt" vẫn làm đổi hành vi trả lời.
- **Root cause**: cùng một lớp text VL-1.8 khi đi qua `evidence_for()` → `_prepare_candidates` sẽ thành **candidate truy xuất**, đổi top-k/rerank/window ngữ cảnh và đổi đường LLM. Cơ chế giống hệt P58/P65 (đổi phân phối ngữ cảnh → đổi đáp án), chỉ khác là nó xảy ra ở tầng UI.
- **Fix / Enforcement**: tách **lớp đối chiếu** (P68) khỏi **lớp nghiệm thu** (P66). Endpoint `GET /api/v1/evidence/{document_id}/{page}` chỉ đọc file, không chạm retrieval; `VL18_EVIDENCE_ENABLED` vẫn mặc định `false`; nếu owner muốn bật inject thì đó là task retrieval riêng, bắt buộc qua acceptance 2 lượt toàn bộ 78 câu và so diff nền (không được coi là thay đổi UI). Luật: **mọi lớp dữ liệu mới sinh ra từ nguồn thay thế phải có hai đường vào tách biệt — hiển thị cho người, và truy xuất cho máy — và chỉ mở đường máy khi đo được 0-diff.**

## 88. Fold Bỏ Dấu Gộp Hai Từ Hợp Lệ Thành Một → Audit Lỗi Chữ Báo Vạn False Positive (P70.1)
- **Symptom**: audit đầu tiên của `scripts/audit_garble_scope.py` báo **6466/6624 node có lỗi chữ** (97%) — trong đó `phúc`, `tháng`, `các`, `lý` (chữ hoàn toàn đúng) bị gắn nhãn "ký tự ngoài bảng chữ Việt", và `CỤC` → `Cục` bị báo sai dấu. Sau khi sửa, số node "xác nhận" rơi còn **3245**; 30/30 mẫu ngẫu nhiên là lỗi thật.
- **Root cause**: ba lỗi cùng lúc. (1) Bộ chữ cái hợp lệ viết tay thiếu **chữ hoa ASCII** và các dấu cơ bản `á é í ó ú ý` → mọi tiêu đề in hoa bị coi là lỗi. (2) So khớp bằng **fold bỏ dấu** làm hai từ hợp lệ trùng nhau: `NAM`↔`năm`, `chung`↔`chứng`, `dung`↔`dụng`, `Tự`↔`Tư`. (3) Quy tắc "rơi cả chữ mang dấu" quá rộng: bỏ `ư` khỏi `được` ra `đoc` → trùng ngẫu nhiên với `Độc`.
- **Fix / Enforcement**: dùng bộ chữ cái **sinh từ Unicode** (base a-z/đ + đúng 9 dấu tiếng Việt: 0300/0301/0302/0303/0306/0308/0309/031B/0323), không viết tay; chặn bằng **từ vựng toàn văn bản** (chữ xuất hiện nguyên văn trong bản chép sạch thì không phải lỗi) + **kiểm tra ngữ cảanh** (ứng viên chỉ được xác nhận khi từ láng giềng khớp); mọi phát hiện chia 3 mức `confirmed` / `ambiguous` / `unaligned` để owner không phải đọc 6000 dòng rác. Luật: **đo lỗi chữ bằng cách so chữ, không được đo bằng cách gộp chữ cái** — và mọi con số audit phải kèm mẫu đối chiếu mắt trước khi trình owner.
- **Bẫy phụ (cùng lần này)**: console PowerShell **méo dấu tiếng Việt** đủ để tưởng bản chép VL-1.8 bị lỗi (`BềE`, `SềE`, `QUÁE` là ảo — thật ra là `Số:`, `CỘNG QUÂN Y`). Vì vậy **0 trang VL có dấu vết marker P63**, và mọi kết luận về chữ phải đọc từ **file** hoặc từ **code point** (`unicodedata.name`), không tin console (cùng cơ chế với trap §56).

## 89. Cú Pháp Python 3.12 Chạy Được Ở Máy Nhưng CI (3.11) Đỏ — Và Tokenize 3.12 Không Còn Thấy F-String (P70.0)
- **Symptom**: PR #77 CI đỏ 2 lần với `SyntaxError: f-string expression part cannot include a backslash` trong khi máy dev (3.12) chạy xanh. Sau khi sửa, guard mới `scripts/check_python311_compat.py` báo **0 finding** cho 220 file — nhưng bản đầu tiên của guard cũng báo 0 khi được hỏi "file này có lỗi PEP 701 không?".
- **Root cause**: (1) máy dev dùng Python 3.12, CI dùng 3.11 → cú pháp PEP 701 (backslash trong biểu thức f-string, quote lồng, f-string lồng cùng quote) chỉ lộ ra trên CI. (2) **Python 3.12 tokenize f-string thành `FSTRING_START/MIDDLE/END`**, nên guard viết bằng `tokenize.STRING` **không thấy f-string nào** → báo "sạch" trong khi file có lỗi. (3) `ast.parse` fail trên file có BOM (Python thực tế chấp nhận BOM) → false positive khác.
- **Fix / Enforcement**: guard quét qua **AST** (`ast.JoinedStr` + `ast.get_source_segment`) chứ không qua `tokenize`; strip BOM trước khi parse; chỉ coi f-string lồng là lỗi khi **dùng lại quote của f-string ngoài** (3.11 vẫn cho phép f-string lồng với quote khác). Gate `python311-compat` chạy trong `verify --fast` (16 gate). Luật: **mọi guard cú pháp phải được thử bằng chính file từng gây lỗi** — guard "0 finding" mà không có bằng chứng bắt được lỗi gốc là guard vô dụng.

