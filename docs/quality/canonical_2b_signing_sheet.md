# Gói ký canonical (2b) — 5 fact, chờ owner ký từng fact

> Nguồn chi tiết: `data/exports/analysis/canonical_candidates_2b.json` (status `draft_pending_owner_signoff`).
> Mọi fact đã đối chiếu văn bản chính thức `vanban.chinhphu.vn` (TT105, docid 209184) theo chỉ đạo owner 2026-12-24.
> **Quy tắc: không bao giờ bịa trường reviewer/chữ ký — owner ký từng fact trong turn tới.**

## Cách ký

Với mỗi fact dưới đây, owner trả lời theo một trong các dạng:
- `SIGN <proposed_id>` — chấp nhận nguyên văn (condition/value/evidence như đề xuất);
- `SIGN <proposed_id> WITH <thay đổi>` — chấp nhận kèm sửa đổi nêu rõ;
- `REJECT <proposed_id> <lý do>` — loại.

Sau khi có đủ chữ ký cho fact nào, việc đó được merge vào `data/canonical/medical_scores*.json` + thay exact-match bằng band-containment (mục "Hệ quả sau ký") trong một chu trình kiểm chứng riêng (tests + gate + shadow nếu chạm corpus).

## Danh sách 5 fact

### 1. `thông_tư_105_p23_score_013` — Loạn thị sinh lý hoặc < 1D = **2 điểm**
- Evidence: TT105 Phụ lục I mục 4 (tr.23): "Sinh lý hoặc < 1D | 2". Văn bản chính thức giống hệt.
- Ghi chú parser: builder dừng ở score_012; row_index sống đã trích được hàng này.

### 2. `thông_tư_105_p23_score_014` — Loạn thị ≥ 1D = **3 điểm**
- Evidence: TT105 Phụ lục I mục 4 (tr.23): "≥ 1D | 3".
- Ghi chú parser: bị lọc vì `len(condition) < 6` ("≥ 1D" chỉ 4 ký tự) — cần sửa parser hoặc thêm tiền tố condition như đề xuất.

### 3. `thông_tư_105_p37_score_016` — Tăng huyết áp độ 1 = **4 điểm**
- Evidence: TT105 Phụ lục I chương 8 mục 100 (tr.37). Fact canonical tr.37 hiện chỉ phủ chương lao.

### 4. `thông_tư_105_p37_score_017` — Tăng huyết áp độ 2 = **5 điểm**
- Evidence: như trên.

### 5. `thông_tư_105_p37_score_018` — Tăng huyết áp độ 3 = **6 điểm**
- Evidence: văn bản chính thức ghi "Tăng huyết độ 3" (thiếu âm "áp" ngay trong văn bản gốc); rule hàng-chuẩn sống đã trả 6 đúng (đã đo); canonical còn thiếu fact.

## Câu hỏi schema (chưa cần ký ngay)

3 hàng trong bảng chỉ có **giá trị văn bản, không phải điểm số**: "Cận thị dưới -3D → cho điểm theo mục 1.2"; "Viễn thị dưới +1,5D → theo mục 1.1"; "Cận thị/Viễn thị/Loạn thị đã phẫu thuật → theo mục 1.1 + 1 điểm". `CanonicalFact.value_type='score'` không chứa được — cần quyết định: thêm `value_type='rule_text'` hay để nguyên ngoài canonical (dải hiện trả được qua row_index).

## Hệ quả sau ký (đã chuẩn bị sẵn, không tự làm khi chưa ký)

- `eligibility_graph.decide_multi` nhánh loạn thị: thay exact-match (fact.value == số độ truy vấn — sai ngữ nghĩa với band) bằng **band-containment** theo mẫu `diopter_bands._band_for` trên các fact đã ký → câu "loạn thị 0,5 độ" hỏi điểm sẽ trả 2 (sinh lý/<1D) thay vì rơi LLM.
- Câu hỏi tăng huyết áp độ 1/2/3 ("được mấy điểm") sẽ có đường tất định qua fact p37 đã ký.
- Boundary probe BP-17/18 (thị lực trong dải) không thuộc gói này — cần band-containment cặp thị lực, làm kèm sau.
