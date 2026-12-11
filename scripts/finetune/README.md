# QA pair pilot — luồng duyệt bằng file MD (4 bước)

Bạn **không cần gõ JSON**. Agent chuẩn bị sẵn câu hỏi, đáp án và trích dẫn có thật trong corpus; bạn chỉ tick, sửa nếu cần, rồi ký.

> Đây là công cụ thu thập mẫu, **không phải lệnh train** (pilot train nằm ở đoạn P23 cuối file). Gate fine-tune production vẫn **NO-GO** cho tới ≥500 cặp do con người duyệt; pilot P23 trên 416 train/val là ngoại lệ đo lường có ghi hồ sơ (held_out 0% → 36,8%). Không upload Hugging Face.

## Bước 1 — Nhận file MD

File làm việc: `data_experiments/qwen3.5-2b/data/exports/analysis/P18_QA_PAIR_REVIEW.md`
(mỗi dòng là một candidate, dạng `## P18-... — [ ] approve`).

Nếu cần sinh lại lô khác (agent chạy, dry-run trước):

```powershell
$env:PYTHONUTF8 = "1"
backend\.venv\Scripts\python.exe scripts\finetune\build_qa_review_md.py --family all --limit 50
backend\.venv\Scripts\python.exe scripts\finetune\build_qa_review_md.py --family all --limit 50 --apply
```

`--family`: `all` (mặc định hữu dụng), `vision`, `physical`, `disease_table`, `administrative`.
**10 lô đã sinh sẵn**: `P18_QA_PAIR_REVIEW.md` (lô 1) + `P18_QA_PAIR_REVIEW_BATCH02.md`…`BATCH10.md` — mỗi lô 50 dòng, ID liên tục `P18-ALL-001`…`P18-ALL-500`. Muốn sinh lô mới: thêm `--offset <số dòng đã có>` (ví dụ `--offset 500`).
**Vòng 2 — hàng bảng (P20)**: `P20_QA_PAIR_REVIEW_ROWS01.md`…`ROWS09.md` (437 candidate, ID `P20-ROWS-001`…) — agent khai thác hàng bảng trực tiếp từ corpus (`--source rows --tier 1`); ~122 dòng `Split: held_out` là tập đo riêng, không train vào.
**Vòng 3 — fact chưa duyệt (P21)**: `P21_QA_PAIR_REVIEW_NEEDS01.md`, `NEEDS02.md` (61 candidate) + `P21_QA_PAIR_REVIEW_TROWS01.md` (24 candidate hàng 4 ô) — từ fact `needs_human` **chưa được duyệt từ trước: đối chiếu đáp án với trích dẫn kỹ hơn**, vì lỗi có thể nằm ở chính đáp án. Held_out của vòng này được cắt **sau khi bạn duyệt** (agent chọn theo nhóm, không train vào).
**Pilot fine-tune (P23)**: `prepare_sft.py` (chỉ cặp train → SFT, seal val/held_out) → `train_lora_pilot.py` (QLoRA 4-bit trên `Qwen3.5-2B`, máy 4GB) → `eval_pilot.py` (baseline vs tuned trên val/held_out/acceptance closed-book). Pilot đạt: held_out exact 0% → 36,8%. Chi tiết xem `ACCEPTANCE_TIMELINE.md` mốc P23. Adapter nằm ở `data_experiments/qwen3.5-2b/data/finetune/pilot_v1/` (local, không upload). **Tích hợp P24: GGUF tuned làm acceptance RAG tụt (47/55 vs base-local 55/55) → giữ nguyên model gốc.**
**Không ghi đè file đã có dòng `[x]`** — muốn ghi đè phải có backup và `--force`.

## Bước 2 — Tick và sửa ngay trong MD

```
## P18-ALL-001 — [x] approve
- Câu hỏi: Theo thông_tư_105 trang 23, 10/10, 19/10 được mấy điểm?
- Đáp án: 1
- Trích dẫn: | 10/10 | 19/10 | 1 |
- Doc: thông_tư_105 | Trang: 23 | Họ: vision | SHA: 047ae927ffe978a1 | Split: train
```

- Đổi `[ ]` → `[x]` cho dòng bạn thấy đúng. Dòng `[ ]` sẽ **bị bỏ qua**.
- Câu hỏi máy móc? **Sửa trực tiếp sau dấu `:`** — export giữ nguyên text bạn sửa.
- Đáp án phải ngắn và nằm trong `Trích dẫn`. `Trích dẫn` phải trích **nguyên văn** từ `corpus_clean.jsonl`. (Generator đã loại sẵn các candidate mà đáp án không nằm trong trích dẫn — nếu bạn sửa đáp án thì giữ nguyên quy tắc này.)
- Không đổi nhãn (`Câu hỏi`, `Đáp án`, `Trích dẫn`, `Doc`), chỉ đổi giá trị.
- Không chép câu hỏi trong 55 câu acceptance (`scripts/acceptance_questions.json`).

## Bước 3 — Ký 3 dòng ở đầu file

```
- Reviewer: Hà Minh Trí
- Date: 2026-12-10
- Evidence checked: yes
```

Script **từ chối** nếu Reviewer rỗng / là `agent` / `...`, Date sai `YYYY-MM-DD`, hoặc Evidence checked khác `yes` — cùng quy tắc với `P9_CANONICAL_REVIEW.md`.

## Bước 4 — Gửi lại agent để export

Agent chạy (dry-run trước, `--apply` mới ghi; có backup):

```powershell
$env:PYTHONUTF8 = "1"
backend\.venv\Scripts\python.exe scripts\finetune\export_review_md_to_pairs.py
backend\.venv\Scripts\python.exe scripts\finetune\export_review_md_to_pairs.py --apply
```

Kết quả: JSON cặp QA + report có `ok` (kể cả khi `ok=false` — agent vẫn ghi report để bạn có bằng chứng sửa). Nếu `ok=false`, đọc từng dòng `<id>: <mã lỗi>`, **bạn sửa trong MD** rồi gửi lại; agent không sửa thay. Mỗi lần `--apply` đều backup file cũ trước khi ghi.

## Mã lỗi (từ validator P18)

`missing_field` · `bad_reviewer` · `bad_review_date` · `evidence_not_checked` · `evidence_span_not_in_corpus` · `answer_not_in_evidence` · `acceptance_leak_exact` · `acceptance_leak_paraphrase` · `duplicate_pair` · `train_val_group_leak` · `damaged_evidence`.

## Quy tắc còn lại

- 55 câu acceptance **loại trừ tuyệt đối** khỏi train/val; generator đã lọc, validator chặn lại lần 2.
- `Split` đã được gán theo nhóm (`Họ` + `SHA`) để không dính train/val — bạn không cần tự chia.
- Agent **không tick, không ký, không viết đáp án thay bạn**.
