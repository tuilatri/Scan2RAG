# FOUNDATION_ROADMAP — Scan2RAG (bản đồ bàn giao cho chủ dự án)

> **Mục đích:** lấy lại hiểu biết + quyền làm chủ sau giai đoạn tự động hoá dài.
> Đọc tài liệu này để biết: cái gì ĐANG CHẠY TỐT, cái gì YẾU (kèm số liệu), con
> đường có边界 nếu muốn tiếp tục, và quyết định đang thuộc về bạn.
> Ngày: 2026-12-28. Nguồn số liệu: `data/exports/analysis/foundation_health_report.md`.

## 1. Hệ là gì + cái gì đã chạy tốt (artifact tin cậy được)

Scan2RAG = RAG trả lời câu hỏi **tiêu chuẩn khám sức khỏe nghĩa vụ quân sự**
(TT 105/2023, TT 106/2025, VBHN 88, Hướng dẫn Cục Quân y), **local-first**
(Qwen3.5-2B) + grounding tất định.

**Lõi đã verify (đang chạy, không cần đụng):**
- **147 câu grader** (78 frozen + 69 hard) trả lời **100% deterministic, 0 đường
  LLM**; gate PASS; corpus garble đã vá **2641 node** (G1 1954 + X2 687).
- Frontend evidence-first citation; multi-turn resolver đạt ceiling; frontier
  regression gate (gate thứ 17) khoá 3 shape đã sửa.

→ Đây là **sản phẩm THẬT, đáng tin** cho nhóm câu hỏi "curated" (eligibility, điểm
số, hiệu lực, thủ tục cơ bản cho bệnh chính).

## 2. Ba lỗ rò cho câu hỏi "phức tạp / nhiều vế" (đã đo, có số)

Ngoài 147 câu curated, đo trên **30 câu thật rộng** + **14 câu phức hợp retrieval**:

| Lỗ rò | Số | Nghĩa |
|---|---|---|
| **#1 Coverage tất định** | **40%** | Chỉ 40% shape rộng được tầng deterministic trả lời; còn lại rơi xuống LLM |
| **#2 Delivery reranker** | **discovery 93% → delivery 71%** | Retrieval TÌM RA nguồn đáp án (93%) nhưng chỉ 71% tới được model (top-5 sau rerank) — reranker đẩy chunk QUY TẮC xuống dưới BẢNG ĐIỂM |
| **#3 Cấu trúc corpus** | **88% chunk phẳng** | Cây luật thưa (73 điều/253 khoản cho 287 trang), chỉ **3 chain liên kết** → ảnh hưởng ranking + coverage |

**Chuỗi nhân quả:** corpus phẳng → reranker không xếp nổi quy tắc trên bảng (71%) →
tầng tất định chỉ cover shape curated (40%) → còn lại phó mặc model 2B tổng hợp từ
context đã thiếu.

**Điều quan trọng nhất — hệ KHÔNG "hỏng":** sự kiện CÓ trong corpus và ĐƯỢC TÌM
THẤY (93%). Lỗ rò nằm ở **delivery + coverage + cấu trúc** — cả ba đều **có边界,
sửa được**. Đây不是 "nền yếu phải xây lại", mà là "ba chỗ cần siết".

## 3. Con đường có边界 nếu bạn chọn tiếp tục (theo thứ tự tác động)

**Đòn bẩy #1 — Coverage tất định (tác động lớn nhất)**
- Làm gì: thêm nhánh ghép cho các shape CỤ THỂ (multi-fact, quy tắc "không cho
  điểm" của tật khúc xạ/BMI, procedure, danh tính văn bản).
- Boundary: scope vào **danh sách shape XÁC ĐỊNH** (vd 14 câu đã đo + shape bạn
  thêm) — KHÔNG phải "mọi thứ" (đó là vòng xoáy vô tận).
- Rủi ro: chạm code nhạy (`qa_service`) → bắt buộc collision-scan 147 câu + gate.
- Effort: trung bình / mỗi shape.

**Đòn bẩy #2 — Delivery reranker**
- Làm gì: đảm bảo chunk quy tắc / đủ sự kiện multi-fact lọt top-5 (tune reranker
  HOẶC context-packing bảo vệ phủ đủ sự kiện cần).
- Rủi ro: chạm code nhạy (retrieval/packing). Effort: trung bình.

**Đòn bẩy #3 — Cấu trúc corpus**
- Làm gì: giảm chunk phẳng, trích cây luật nhiều hơn, thêm liên kết
  (điều kiện↔bảng, sửa đổi xuyên văn bản).
- Rủi ro: chạm corpus → chu trình đầy đủ snapshot/shadow/gate/rollback. Effort: lớn.

## 3b. Bản đồ gap (kết quả điều tra + collision-scan — vì sao MỖI fix không dễ)

Sau chẩn đoán recall, đã điều tra các gap coverage + collision-scan trên 147 câu.
Kết luận: **không có fix "an toàn + giá trị cao + có边界" nào hiện có sẵn** — mỗi
gap đều có sự tinh vi ẩn:

| Gap | Giá trị | Vì sao KHÔNG phải fix sạch |
|---|---|---|
| Cận thị "mấy điểm" | Cao (thường gặp) | **Mâu thuẫn corpus**: row path (bảng TT105 p23) trả "4 điểm", nhưng canonical HD p4 (legal_rule_edges REFRACTION_NOT_SCORED, owner-signed) nói cận thị "không cho điểm". Giải quyết cần XÁC MINH DOMAIN (nguồn nào governs NVQS?) — đoán = rủi ro "đáp án tự tin sai" (lớp lỗi nguy hiểm nhất của program). |
| BMI "mấy điểm" | Trung-cao | **ĐÃ SỬA an toàn (step 17, verify xanh):** thu hẹp mở rộng nhánh BMI-chấm-điểm vào đúng từ hỏi-GIÁ-TRỊ (mấy/bao nhiêu/tính điểm), chủ đích loại trừ "chấm điểm/cho điểm" → AC-21 không bị đụng. Bằng chứng: collision-scan 147 câu = **0 hit mới**; gate frozen ×3 **diff rỗng**; hard sets v1/v2/v3 ×3 **sạch tuyệt đối** (13/13·31/31·25/25, 100% deterministic); 2 test pins (gap đóng + negative-pin AC-21). "BMI 25 được tính mấy điểm?" nay trả "không được chấm điểm — tiêu chuẩn riêng, <18 hoặc >29,9 thì không gọi nhập ngũ". |
| Viễn thị "mấy điểm" | Thấp-TB | Có lẽ sạch (không dải điểm, ít va chạm) nhưng giá trị thấp. |
| Procedure ("ai thực hiện phúc tra") / Identity ("VBHN 88 là gì") | Thấp | Sạch + an toàn nhưng giá trị thấp — không giải quyết concern "câu phức tạp". |

**Kết luận trung thực:** việc cải thiện coverage cho câu phức tạp/hóc thật sự cần
**effort có chủ đích + owner duyệt từng bước** — mỗi fix: xác minh domain (nếu mâu
thuẫn) → collision-scan → nhánh grounded → gate+hard-set verify. Đây KHÔNG phải
quick-win tự động được. Tool chẩn đoán (retrieval_recall.py, realq_coverage.py ở
%TEMP%) là nền đo lường cho effort đó. *Ghi chú step 17:* gap BMI đã được sửa đúng
theo quy trình này (thu hẹp scope → collision-scan → nhánh grounded → gate+hard-set)
và là **minh chứng quy trình hoạt động an toàn** — nhưng chỉ khi scope thu hẹp đủ
tránh câu nhạy; các gap còn lại (mâu thuẫn cận thị, delivery, cấu trúc) vẫn cần
owner duyệt từng bước.

## 4. Điểm quyết định — của BẠN, không phải tôi

- **(A) Tiếp tục:** chọn một đòn bẩy, scope vào danh sách shape cụ thể → thực
  hiện có边界 + verify từng shape (grounding → nhánh → collision-scan → gate).
- **(B) Dừng tại đây:** hệ chạy tốt cho lõi curated (đã verify). Quay lại khi có
  người dùng / câu hỏi thật để định nghĩa scope.
- **Khuyến nghị trung thực của tôi: (B) hiện tại, hoặc (A) scope CỰC KỲ chặt.**
  Lý do: (1) chưa có người dùng thật — build theo shape phỏng đoán dễ lặp lại cảm
  giác "phình to, không biết đi tới đâu"; (2) tấm bản đồ giờ ở tay bạn — bạn có thể
  chỉ đạo (A) từ sự tỉnh táo, không phải bị cuốn; (3) sửa lỗ rò chạm code nhạy, đáng
  một efforts có chủ đích + bạn duyệt từng bước, không phải sprint tự động.

## 5. Số liệu nằm ở đâu (để verify lại bất cứ lúc nào)

- `data/exports/analysis/foundation_health_report.md` — đo toàn diện (cấu trúc,
  garble, coverage 30 câu, recall 14 câu phức hợp).
- `data/exports/analysis/realq_coverage.json` — coverage 30 câu thật.
- Script chẩn đoán (đang ở %TEMP%, có thể chuyển vào `scripts/` thành gate bền
  nếu bạn muốn): `retrieval_recall.py`, `realq_coverage.py`, `foundation_scan.py`.

## 6. Lịch sử quyết định gần nhất (để bạn nắm)

- PR #122 (slice 1): chained resolution multi-turn, resolver 62.5%→87.5%.
- PR #123 (slice 3): sửa **bug năm TT106 (106/2024→106/2025, live trong AC-28)**
  + 3 gap temporal.
- PR #124 (bước 16): frontier regression tool (gate 17).
- Bước 17 (này): đo nền + viết bản đồ này + **một fix an toàn duy nhất đã verify
  xanh:** gap "BMI mấy điểm?" (thu hẹp tránh AC-21 — collision-scan 0 hit, gate
  ×3 diff rỗng, hard sets v1/v2/v3 ×3 sạch 100% deterministic, frontier gate
  PASS, 2 test pins). Phần còn lại của bản đồ (mâu thuẫn cận thị, delivery
  reranker, cấu trúc corpus) vẫn thuộc về chủ dự án.
