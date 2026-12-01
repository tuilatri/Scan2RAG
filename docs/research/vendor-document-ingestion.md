# Vendor document ingestion cho legal/medical RAG — research từ primary sources

- **Ngày tra cứu:** 2026-11-30. Docs là tài liệu sống (live docs); con số/trích dẫn có thể thay đổi — khi có mâu thuẫn, ưu tiên phiên bản docs được link ở dưới và ghi ngày.
- **Phạm vi:** chỉ official docs / API reference / first-party documentation của OpenAI, Anthropic, Google. Không dùng blog bên thứ ba để kết luận.
- **Quy ước:** câu trích dẫn trong dấu `"` là nguyên văn từ docs. Chỗ không có công bố chính thức ghi rõ **"not publicly documented"** — không suy diễn.
- Bối cảnh Scan2RAG (từ owner/AGENTS.md, **không phải vendor claim**): OCR confidence không hoàn hảo; **60/111 bảng chưa có canonical DOCX facts**; cần từ chối khi nguồn không authoritative; ưu tiên VBHN, gắn `is_superseded`.

---

## 1. Bảng so sánh

| Tiêu chí | OpenAI | Anthropic | Google |
|---|---|---|---|
| **Đường vào tài liệu** | Files API → `input_file` (Responses API) hoặc `file_id`/URL/base64; Chat Completions chỉ nhận PDF. File search dùng vector store riêng. | Files API → `document` block (PDF/text) qua URL, base64 hoặc `file_id`; `image` block cho ảnh. | Document AI processors (Enterprise OCR, Form Parser, Layout Parser, Custom Extractor) + Gemini API Files API; Vertex AI RAG Engine / Agent Search để truy xuất. |
| **PDF: text hay image?** | **Cả hai**: "extracts both text and page images and sends both to models that accept image inputs". Non-PDF: **text only**. | **Cả hai**: mỗi trang được convert thành image + text được trích xuất kèm theo. | Tách bạch theo processor: OCR trích text/layout/deskew; Layout Parser tạo tree + chunks; Gemini có thể gửi `page_image` và/hoặc `page_text`. |
| **Scanned PDF** | Không có câu "scanned PDF unsupported"; nhưng vision limits áp dụng (small text, rotation, non-Latin). **Không công bố OCR confidence.** | Ảnh trang vẫn được gửi cho vision; **nhưng citations không hoạt động nếu không có extractable text**: "can't cite a PDF that is a scan of a document and has no extractable text". | Hỗ trợ rõ ràng: "scanned documents as images" là use case của Enterprise Document OCR; có image-quality score, deskew, native PDF parsing (tự chọn digital text vs optical OCR). |
| **Giới hạn** | ≤50 MB/file và ≤50 MB tổng trong request `input_file`; image request tới 512 MB / 1.500 images. | PDF: 128 MB trên first-party API; 600 trang/request (100 nếu context <1M tokens); PDF không password/encryption; images: 8000×8000 px, 10 MB/image. | Layout Parser online: 20 MB & 15 trang/PDF; batch: 1 GB & 500 trang/PDF. Gemini API: tới 1.000 trang PDF, 2.000 trang Office; file lưu 48 giờ. |
| **Layout / tables** | **Not publicly documented** như một tính năng structured table extraction; khuyến nghị convert sang PDF để giữ chart/diagram; spreadsheet bị cắt ở 1.000 rows/sheet + summary. | Có thể hỏi về "charts, and tables" qua image+text; **không có structured table schema hay table confidence được công bố**. | Công bố rõ: Form Parser cho bảng **đơn giản** (không merged cells); Layout Parser xử lý merged cells/header phức tạp nhưng "Tables spanning multiple pages might be split in two tables"; entity relations có `subjectId/objectId/relation` (đánh dấu *placeholder*). |
| **Chunking** | Vector store tự động "chunked, embedded, and indexed"; có `chunking_strategy` static (ví dụ docs dùng `max_chunk_size_tokens: 1200`, `chunk_overlap_tokens: 200`). **Default chunk size không được công bố.** | Citations chunk theo **câu** cho PDF/plain text; custom content **không chunk thêm** → kiểm soát granularity bằng cách tách block. | Layout Parser tạo **context-aware chunks** kèm "ancestral headings and table headers"; `DocumentLayout` tree giữ hierarchy. |
| **Citations / grounding** | `file_citation` annotation: `{file_id, filename, index, type}` — **citation cấp file, không có page/span** (API reference). Có `include: file_search_call.results`, attribute filter, `score_threshold`. | Citations PDF trả **page range (1-indexed)** + `cited_text`; `search_result` blocks trả `source`/`title` do chính bạn cung cấp — rất hợp RAG tự build. **Citations xung đột với structured outputs (400 error).** | `groundingMetadata` gồm `groundingChunks`, `groundingSupport` (segment + supportChunkIndices + confidenceScore 0–1; **"Not available for Gemini 2.5 and later"**). |
| **Confidence / review** | **Not publicly documented** cho OCR confidence hay human-review workflow. Có retrieval `score` và `score_threshold` (lọc relevance, **không phải xác suất đúng của OCR**). | **Not publicly documented** cho OCR confidence. Có hướng dẫn: "Always carefully review and verify Claude's image interpretations, especially for high-stakes use cases." | Công bố đầy đủ nhất: entity confidence `[0,1]`, image quality score `[0,1]` + 8 defect types, F1-optimal threshold. **Nhưng Document AI HITL đã deprecated** — không nên phụ thuộc vào dịch vụ review của Google. |

---

## 2. Key claims & source URLs

### 2.1 OpenAI

- **[O-1] PDF được đưa vào cả dạng text lẫn ảnh trang.**
  URL: https://platform.openai.com/docs/guides/pdf-files
  > "For **PDF files**, the API extracts both text and page images and sends both to models that accept image inputs."

- **[O-2] Non-PDF chỉ lấy text; chart trong non-PDF bị bỏ.**
  URL: https://platform.openai.com/docs/guides/pdf-files
  > "Non-PDF document and text files (for example, `.docx`, `.pptx`, `.txt`, and code files): the API extracts text only."
  > "To preserve chart and diagram fidelity, convert the file to PDF first, then send the PDF as `input_file`."

- **[O-3] File search là hosted RAG; input_file không phải retrieval.**
  URL: https://platform.openai.com/docs/guides/pdf-files · https://platform.openai.com/docs/guides/tools-file-search
  > "Use File Search for retrieval over large files instead of passing them directly as `input_file`."
  > "When you add a file to a vector store it will be automatically chunked, embedded, and indexed."

- **[O-4] Chunking/ranking có thể cấu hình, nhưng default không công bố; score là relevance.**
  URL: https://platform.openai.com/docs/guides/retrieval
  > "A higher `score_threshold` will limit the results to more relevant chunks, though it may exclude some potentially useful ones."
  Ví dụ docs dùng `max_chunk_size_tokens: 1200`, `chunk_overlap_tokens: 200`; **default values: not publicly documented**.

- **[O-5] Citation của file search là cấp file, không có page number.**
  URL: https://developers.openai.com/api/reference/resources/responses/methods/retrieve
  > `FileCitation object { file_id, filename, index, type }` — "A citation to a file."
  > Không có field `page_number`/`start_index` trong `file_citation` (so sánh: `url_citation` có `start_index`/`end_index`). Muốn cite trang/Điều/Khoản phải tự bổ sung metadata trong ứng dụng.

- **[O-6] OCR nên dùng detail cao; vision có giới hạn rõ ràng.**
  URL: https://platform.openai.com/docs/guides/images-vision
  > "For tasks that require fine visual detail or precise coordinates, such as optical character recognition (OCR), small-object detection, or computer use, use `\"detail\": \"original\"` when supported."
  > "The model may not perform optimally when handling images with text of non-Latin alphabets" · "Small text: Enlarge text within the image to improve readability." · "The model may generate incorrect descriptions or captions in certain scenarios."

- **[O-7] Không công bố OCR confidence / human review.**
  **Not publicly documented** trên các trang trên; không có field confidence cho `input_file`/file search, không có review queue do OpenAI cung cấp.

---

### 2.2 Anthropic

- **[A-1] Mỗi trang PDF → image + extracted text.**
  URL: https://platform.claude.com/docs/en/build-with-claude/pdf-support (mirror: https://docs.anthropic.com/en/docs/build-with-claude/pdf-support)
  > "The system converts each page of the document into an image."
  > "The text from each page is extracted and provided alongside each page's image."

- **[A-2] Giới hạn PDF & cảnh báo dense PDF.**
  URL: https://platform.claude.com/docs/en/build-with-claude/pdf-support
  > "Maximum request size | 128 MB on the first-party Claude API (varies by platform)"
  > "Maximum pages per request | 600 (100 when the request's context window is under 1M tokens)"
  > "Dense PDFs (many small-font pages, complex tables, or heavy graphics) can fill the context window before reaching the page limit."
  Lưu ý: mirror `docs.anthropic.com/docs/en/build-with-claude/pdf-support` ghi **32 MB**, trong khi `docs.anthropic.com/en/docs/build-with-claude/pdf-support` và `platform.claude.com` ghi **128 MB** → docs chưa đồng nhất; kiểm tra theo platform thực tế trước khi thiết kế.

- **[A-3] Scanned PDF không trích được text → không cite được, dù vẫn "nhìn" được ảnh.**
  URL: https://platform.claude.com/docs/en/build-with-claude/citations
  > "Claude can't cite images, so it can't cite a PDF that is a scan of a document and has no extractable text."

- **[A-4] Chunking cho citations theo câu; custom content không chunk.**
  URL: https://platform.claude.com/docs/en/build-with-claude/citations
  > "For PDFs: The API extracts text as described in PDF support and chunks it into sentences."
  > "For custom content documents: The API uses your content blocks as they are and does no further chunking."
  > "For PDFs: Citations include the page number range (1-indexed)."

- **[A-5] `search_result` block là cơ chế RAG citation do mình kiểm soát `source`/`title`.**
  URL: https://platform.claude.com/docs/en/build-with-claude/search-results
  > "Search result content blocks let Claude cite your own content the same way it cites web search results: each citation carries the source and title you provided."
  > "Search results hold text only. Images and other media are not supported inside the `content` array."
  > `source` có thể là "an internal identifier such as `kb://article-1234`" → gắn được canonical doc ID/version.

- **[A-6] Hướng dẫn human verification & giới hạn vision.**
  URL: https://platform.claude.com/docs/en/build-with-claude/vision
  > "Always carefully review and verify Claude's image interpretations, especially for high-stakes use cases."
  > "Claude might hallucinate or make mistakes when interpreting low-quality, rotated, or very small images under 200 pixels."
  > "Healthcare applications: ... outputs should not be considered a substitute for professional medical advice or diagnosis."

- **[A-7] Citations không đi cùng structured outputs.**
  URL: https://platform.claude.com/docs/en/build-with-claude/citations
  > "Citations cannot be used together with structured outputs ... the API returns a 400 error."
  > Workaround chính thức: "prompt Claude to answer with one line per field" rồi parse ở code.

- **[A-8] Không công bố OCR confidence hay review workflow.**
  **Not publicly documented** — không có confidence score cho PDF/vision, không có human-review API.

---

### 2.3 Google

- **[G-1] Layout Parser = OCR + Gemini, chống "flatten" tài liệu.**
  URL: https://cloud.google.com/document-ai/docs/layout-parse-chunk
  > "It combines Google's specialized Object Character Recognition (OCR) models with the generative AI capabilities of Gemini."
  > "standard OCR flattens documents, destroying the very context and structure that adds valuable meaning, like headings, tables, and lists."

- **[G-2] Chunk có ngữ cảnh tổ tiên (rất đáng học cho Scan2RAG).**
  URL: https://cloud.google.com/document-ai/docs/layout-parse-chunk
  > "It creates context-aware chunks that include content from ancestral headings and table headers. A retrieved chunk contains not just the text, but also the structural context needed for an accurate LLM response."
  > Cấu trúc: "All elements are identified and organized into a tree format. This `DocumentLayout` proto field preserves the document's inherent hierarchy."

- **[G-3] Giới hạn bảng & trang của Layout Parser.**
  URL: https://cloud.google.com/document-ai/docs/layout-parse-chunk
  > "Tables spanning multiple pages might be split in two tables."
  > "Online processing: Input file size maximum of 20 MB for all file types; Maximum of 15 pages per PDF file. Batch processing: Maximum single file size of 1 GB for PDF files; Maximum of 500 pages per PDF file."

- **[G-4] Enterprise Document OCR: deskew, quality score, native PDF parsing, pin version.**
  URL: https://cloud.google.com/document-ai/docs/enterprise-document-ocr
  > "detect blocks, paragraphs, lines, words, and symbols from PDFs and images, as well as deskew documents for better accuracy."
  > "Image-quality score: ... quality score `[0, 1]`, where `1` means perfect quality. If the quality score detected is lower than `0.5`, a list of negative quality reasons ... is also returned." (8 defects: blurry, noisy, dark, faint, text too small, document cutoff, text cutoff, glare)
  > "if there is digital text, the built-in digital PDF model is automatically used. If there is non-digital text, the optical OCR model is automatically used."
  > "use a *frozen model version* to pin behavior to a legacy OCR model for up to 18 months."

- **[G-5] Form Parser chỉ cho bảng đơn giản; cảnh báo ngôn ngữ không Latin.**
  URL: https://cloud.google.com/document-ai/docs/form-parser
  > "Form Parser extracts from simple (no cells that span rows or columns) tables"
  > "The KVP parsing on documents in certain languages may have lower quality than Latin languages."
  → Đặc biệt liên quan tới tiếng Việt (dấu + font cũ).

- **[G-6] Confidence score & manual review by exception.**
  URL: https://cloud.google.com/document-ai/docs/custom-extractor-overview · https://cloud.google.com/document-ai/docs/evaluate
  > "The confidence score communicates how strongly your model associates each entity with the predicted value. The value is between zero and one ... This allows users to set triggers for manual review of individual entities when the value is low."
  > "Document AI automatically computes the optimal threshold, which maximizes the F1 score."
  > "higher confidence threshold results in: higher precision ... lower recall."
  API field: `Entity.confidence` range `[0,1]` — https://docs.cloud.google.com/document-ai/docs/reference/rest/v1/Document

- **[G-7] HITL của Google đã deprecated — đừng thiết kế phụ thuộc vào nó.**
  URL: https://cloud.google.com/document-ai/docs/hitl · https://cloud.google.com/document-ai/docs/hitl/concepts
  > "Human in the Loop (HITL) | January 16, 2024" (bảng deprecated)
  > "Document AI Human-in-the-Loop is deprecated and will no longer be available on Google Cloud after January 16, 2025. New customers are not allowlisted."
  > Mâu thuẫn ngày giữa 2 trang docs → ghi nhận là docs chưa thống nhất; kết luận: **không dùng HITL hosted làm review queue**.
  Pattern đáng giữ lại (ý tưởng, không phải dịch vụ): "only pages with fields that are below this validation threshold are enqueued for review, [fields] above the threshold are not enqueued."

- **[G-8] Entity relation tồn tại nhưng còn placeholder.**
  URL: https://docs.cloud.google.com/document-ai/docs/reference/rest/v1/Document
  > `entityRelations[]`: "Placeholder. Relationship among `Document.entities`." · `EntityRelation { subjectId, objectId, relation }`.
  → Không nên coi đây là giải pháp quan hệ pháp lý "`Điều X` sửa đổi `Điều Y`" chưa được kiểm chứng.

- **[G-9] Gemini document understanding: page_text trước, page_image có chọn lọc.**
  URL: https://ai.google.dev/gemini-api/docs/document-processing
  > "up to 1,000 PDF pages or up to 2,000 Office and OpenDocument pages or slides."
  > "For large documents or slide decks, scan with `page_text` first. Then request `page_image` at `high` resolution only for pages with charts or dense layouts."
  > `content_layers`: `page_image` / `page_text`; "The Files API is available at no cost ... Uploaded files are stored for 48 hours."

- **[G-10] Grounding metadata có support segment + confidence, nhưng không còn ở Gemini 2.5+.**
  URL: https://cloud.google.com/vertex-ai/generative-ai/docs/grounding/overview · https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-vertex-ai-search
  > "Provides auditability by providing grounding support, which are links to sources."
  > "Confidence scores: A number from 0 to 1 that indicates how grounded the claim is in the provided set of grounding chunks. **Not available for Gemini 2.5 and later.**"
  > "there are several reasons this metadata may not be provided ... low-source relevance or incomplete information" → **không có grounding metadata ≠ câu trả lời sai, nhưng cũng không được coi là có bằng chứng**.

- **[G-11] RAG Engine pipeline chuẩn.**
  URL: https://cloud.google.com/vertex-ai/generative-ai/docs/rag-engine/rag-overview
  > Data ingestion → "Data transformation ... data is split into chunks" → Embedding → Indexing (corpus) → Retrieval → Generation "factually grounded and relevant responses."

---

## 3. Khuyến nghị cho Scan2RAG

### 3.1 Nguyên tắc nền tảng (không đàm phán)

1. **Canonical source of truth trước, OCR sau.** Chỉ `DOCX canonical / VBHN / văn bản gốc có text layer` được phép sinh ra "sự thật" (`fact`). OCR/PaddleOCR chỉ sinh `candidate` — phải đối soát mới được nâng cấp. Đây là rule của repo (`docs/ai-context/KNOWN_TRAPS.md`: ưu tiên VBHN 88, gắn `is_superseded`), không phải tính năng của vendor.
2. **Page coverage ≠ correctness.** "Đã OCR 111/111 trang", "đã retrieve 10 chunk", "có citation" chỉ là **completeness/đường dẫn**, không phải độ đúng của một ô bảng hay một câu trả lời. Sự thật chỉ được công nhận ở mức **cell/claim** sau đối soát với ground truth.
3. **Confidence là tín hiệu định tuyến, không phải xác suất đúng.** Google định nghĩa confidence là mức độ model "associates each entity with the predicted value" (G-6) — dùng để **quyết định ai review**, không để tự động tin. Grounding confidence của Gemini thậm chí bị bỏ ở bản 2.5+ (G-10).
4. **Human review theo ngoại lệ (by exception), không review toàn bộ.** Chỉ đưa vào queue các đơn vị dưới ngưỡng hoặc có conflict; nhờ vậy vẫn scale được với ngân sách hạn chế.
5. **Từ chối (refuse) là kết quả hợp lệ.** Khi không có nguồn authoritative, khi nguồn đã `is_superseded`, hoặc khi bảng chưa đối soát → trả lời "không có trong nguồn đã kiểm chứng", kèm lý do + nơi cần review. Không "đoán cho đầy đủ".

### 3.2 Phân tầng authority (authority tiers)

| Tier | Nguồn | Quyền sinh fact | Hành động |
|---|---|---|---|
| **A — Canonical** | DOCX gốc/VBHN đã đối soát, có doc_id + version + `is_superseded=false` | ✅ Trả lời được, citation đầy đủ | Index bình thường |
| **B — Digital PDF có text layer** | PDF chính thức, text trích trực tiếp (Google "native PDF parsing") | ⚠️ Chỉ sau khi khớp Tier A hoặc có human sign-off | Gắn `verification=pending` |
| **C — OCR/scanned** | Ảnh trang, PaddleOCR output | ❌ Không trả lời trực tiếp | Đối soát/cell-level, review by exception |
| **D — Không rõ nguồn** | File không có metadata authority, bảng thiếu canonical facts | ❌ Từ chối | Đưa vào backlog, không index như fact |

> Áp dụng ngay cho con số **60/111 bảng chưa có canonical DOCX facts**: xếp Tier D, hiện rõ trong UI/admin report là `unverified`, **không** đưa vào answer path dù OCR có đọc được Page.

### 3.3 Workflow đề xuất (từng bước, có tiêu chí dừng)

1. **Intake & identify authority.** Với mỗi file: `doc_id`, `version`, `issuing_org`, `effective_date`, `is_superseded`, `source_tier`. Nếu thiếu → Tier D, dừng. Không để file lọt vào retrieval dưới dạng fact.
2. **Pre-OCR quality gate (học G-4).** Deskew/denoise, sau đó chấm quality score `[0,1]` + defects (blurry/noise/glare/cutoff/text-too-small). Ngưỡng gợi ý: `<0.5` → **quarantine + chụp/quét lại**, không tiếp tục (trùng với ngưỡng chính thức của Google).
3. **Parse theo cấu trúc, không flatten (học G-1/G-2).** Giữ tree `Chapter → Article → Khoản → Điểm → table(row,col)`; parse bảng sang Markdown/HTML table **trước khi chunk**; chunk kèm heading tổ tiên + header cột. Không chunk cắt ngang một hàng bảng (lỗi đã ghi trong KNOWN_TRAPS.md).
4. **Chấm confidence ở mức thấp nhất có ý nghĩa.** Mỗi cell/entity có `ocr_confidence`, `cell_match_confidence`, `source_tier`. Không dùng confidence của cả trang thay cho confidence của ô.
5. **Reconcile với canonical DOCX facts.** Key đối soát = `(doc_id, version, table_id, row, col, field)`. So sánh OCR cell ↔ canonical cell; nếu không có canonical (60 bảng kia) → giữ `unverified`, **không nâng cấp**. Đây là bước quyết định, không phải optional.
6. **Routing by exception (học G-6, nhưng tự build vì G-7).** Định nghĩa 3 băng (threshold phải calibrate bằng evaluation F1, không chọn cảm tính):
   - `confidence ≥ T_high` **và** `tier ∈ {A,B có sign-off}` **và** khớp canonical → auto-index, trả lời được, có citation.
   - `T_low ≤ confidence < T_high` **hoặc** conflict `is_superseded` → hàng đợi review_human, **chưa** trả lời.
   - `confidence < T_low` **hoặc** quality < 0.5 **hoặc** thiếu canonical cho ô bắt buộc → reject/quarantine, trả lời "không có nguồn đã kiểm chứng".
7. **Generate có citation bắt buộc.** Mọi claim phải mang `source_id + version + page + Điều/Khoản/Điểm + span + provenance_tier`. Implementation gợi ý theo vendor:
   - Dùng cơ chế `search_result` của Anthropic (A-5) với `source = "kb://<doc_id>@<version>#p<page>#d<dieu>"`, `title` = tên văn bản; **tách mỗi cell/claim thành một text block** để citation có granularity mịn (docs: "block is the minimal citable unit"). Lưu ý A-7: không dùng structured outputs nếu cần citation — parse "field: value" lines ở code.
   - Nếu dùng OpenAI file search, nhớ `file_citation` chỉ là file-level (O-5): phải tự enrich bằng attribute filter (`is_superseded`, `tier`, `version`) và tự map chunk → page/Điều trong payload.
   - Nếu dùng Google: lấy `groundingChunks/groundingSupport`, nhưng **không trông chờ confidenceScore trên Gemini 2.5+** (G-10).
8. **Refuse/caveat gate trước khi trả về.** Từ chối nếu: (a) không có Tier A/B source, (b) mọi source liên quan `is_superseded=true`, (c) câu trả lời chỉ dựa vào ô `unverified`, (d) citation thiếu page/Điều, (e) retrieval có score cao nhưng Tier D. Caveat nếu: nguồn Tier B chưa sign-off hoặc được TT mới sửa đổi — nêu rõ "theo văn bản cũ/chưa đối soát, cần kiểm tra VBHN".
9. **Đo lường & đóng vòng review.** Reviewer sửa → ghi lại `corrected_value` làm ground truth → chạy lại evaluation F1 để calibrate `T_low/T_high`. Metrics tối thiểu: CER/WER theo ngôn ngữ có dấu, **table cell exact-match**, precision/recall của refusing, RAGAS faithfulness. **Không** dùng "số trang đã xử lý" làm KPI chất lượng.

### 3.4 Điều không được làm

- Không đưa OCR text của scanned PDF vào answer path chỉ vì Claude/Gemini "nhìn" được ảnh trang — A-3 nói rõ không cite được;vision có thể hallucinate (A-6, O-6).
- Không coi Google `confidence` hay OpenAI retrieval `score` là xác suất câu trả lời đúng.
- Không xây review queue trên Document AI HITL hosted (G-7 đã deprecated).
- Không dùng Layout Parser cho bảng trải dài nhiều trang mà không đối soát — G-3 cảnh báo tables bị tách đôi (đúng trap của Thông tư 105).
- Không để citation UI hiển thị "trang N" như bằng chứng đã đúng; phải hiển thị cả `tier` và `verification status`.
- Không dùng 60 bảng thiếu canonical làm "dữ liệu mẫu" để fine-tune ground truth.

### 3.5 Definition of done cho đợt xử lý này

- 111/111 bảng có `verification_status`; trong đó 60 bảng gắn `unverified` + lý do `missing_canonical_docx`.
- 0 câu trả lời production trích ô `unverified` / Tier C / Tier D (kiểm chứng bằng log refusal + audit sample).
- 100% answer fact có citation kèm `doc_id@version`, page, Điều/Khoản; 0 citation trỏ tới văn bản `is_superseded=true`.
- Ngưỡng `T_low/T_high` được chọn bằng F1 evaluation có ground truth, có số liệu precision/recall thực tế trong report.
- Có test refusal: câu hỏi về bảng thiếu canonical → phải từ chối/caveat, không hallucinate điểm số.

---

## 4. Những chi tiết **not publicly documented**

| Câu hỏi | Kết luận |
|---|---|
| OpenAI có OCR riêng cho scanned PDF không, confidence bao nhiêu? | **Not publicly documented.** Docs chỉ nói trích text + ảnh trang; không có confidence field. |
| OpenAI file search citation có page/paragraph không? | **Không** — schema `FileCitation` chỉ có `file_id, filename, index, type` (O-5). |
| Default chunk size/overlap của OpenAI vector store? | **Not publicly documented** (chỉ có ví dụ static 1200/200 trong guide). |
| Anthropic có hỗ trợ scanned PDF "tốt" không? | Ảnh trang được gửi cho vision, nhưng **không có tài liệu hứa OCR accuracy**; và chắc chắn **không cite được** nếu không có extractable text (A-3). |
| Anthropic có OCR confidence / human review API không? | **Not publicly documented.** Chỉ có lời khuyên review thủ công (A-6). |
| Google có cho confidence cho OCR text nói chung không? | Confidence được công bố cho **entity** và **image quality/defects**; confidence cho từng token OCR text: **not publicly documented** trong các trang đã tra cứu. |
| Gemini 2.5+ grounding confidence? | **Không còn** theo docs (G-10). |
| Document AI entity relation đã production-ready cho quan hệ pháp lý chưa? | Docs ghi **"Placeholder"** (G-8) — không coi là đã đáng tin cho `Điều X bị thay thế bởi Điều Y`. |

---

## 5. Source index (tất cả primary URLs)

**OpenAI**
1. https://platform.openai.com/docs/guides/pdf-files
2. https://platform.openai.com/docs/guides/tools-file-search
3. https://platform.openai.com/docs/guides/retrieval
4. https://platform.openai.com/docs/guides/images-vision
5. https://developers.openai.com/api/reference/resources/responses/methods/retrieve

**Anthropic**
6. https://platform.claude.com/docs/en/build-with-claude/pdf-support · https://docs.anthropic.com/en/docs/build-with-claude/pdf-support
7. https://platform.claude.com/docs/en/build-with-claude/citations
8. https://platform.claude.com/docs/en/build-with-claude/search-results
9. https://platform.claude.com/docs/en/build-with-claude/vision
10. https://platform.claude.com/docs/en/build-with-claude/files

**Google**
11. https://cloud.google.com/document-ai/docs/overview
12. https://cloud.google.com/document-ai/docs/enterprise-document-ocr
13. https://cloud.google.com/document-ai/docs/layout-parse-chunk
14. https://cloud.google.com/document-ai/docs/form-parser
15. https://cloud.google.com/document-ai/docs/custom-extractor-overview
16. https://cloud.google.com/document-ai/docs/evaluate
17. https://cloud.google.com/document-ai/docs/hitl · https://cloud.google.com/document-ai/docs/hitl/concepts
18. https://docs.cloud.google.com/document-ai/docs/reference/rest/v1/Document
19. https://ai.google.dev/gemini-api/docs/document-processing
20. https://cloud.google.com/vertex-ai/generative-ai/docs/rag-engine/rag-overview
21. https://cloud.google.com/vertex-ai/generative-ai/docs/grounding/overview
22. https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-vertex-ai-search

---

*Ghi chú trách nhiệm: tài liệu này là research artifact. Không có code nào bị sửa, không commit, không push. Con số 60/111 là dữ liệu do owner cung cấp, cần đối chiếu lại với artifact thực tế trong `data/processed/` trước khi dùng làm KPI.*
