# Experiment qwen3.5-2b — Comparison Report

**Date:** 2026-12-03  
**Report generated_at:** `2026-12-03T12:06:10Z`  
**Experiment root:** `data_experiments/qwen3.5-2b/`  
**Purpose:** so sánh model local `qwen3.5-2b` vs `qwen2.5-1.5b-instruct` trên cùng experiment corpus đã PaddleOCR, qwen3-vl-4b rectify, cloud verify Groq và rebuild index.  
**Status:** đã hoàn tất đủ pipeline experiment và 3 vòng acceptance mỗi model; chưa commit.

## Headline

- `qwen3.5-2b` và `qwen2.5-1.5b` có **median bằng nhau** sau 3 vòng:
  - answer_hit: `45/55`
  - semantic_hit: `23/27`
  - citation_doc_hit: `32/50`
  - citation_page_hit: `14/27`
- `qwen3.5-2b` ổn định hơn: cả 3 vòng giống nhau.
- `qwen2.5-1.5b` có 1 vòng lệch, làm mean doc/page nhỉnh hơn nhưng median không đổi.
- Experiment corpus vẫn kém baseline gốc `v0.6.2`: `47/55`, `27/27`, `42/50`, `21/27`.
- Kết luận: chưa có lợi thế rõ ràng của `qwen3.5-2b` trên thử nghiệm này.

---

## 1. Pipeline status

| Step | Status |
|---|---|
| PaddleOCR + parser | done |
| Rule-based corrector | done |
| qwen3.5-2b cleanup | not run on full corpus (few OCR markers remained) |
| qwen3-vl-4b table rectification | done: 111/111 tables, 49 accepted / 62 rejected |
| Cloud verify | done: Groq `qwen/qwen3.8-27b`, `1177` flagged non-table nodes, fixed `348` fields, rejected by guard `0` |
| BM25 | done: 7238 chunks |
| Qdrant local | done: 7241 points |
| Acceptance local | done after cloud verify: 3 runs per model (`qwen3.5-2b` and `qwen2.5-1.5b`) |

Experiment data snapshot:
- nodes: 6753
- tables: 111
- accepted VLM tables: 49
- rejected VLM tables: 62
- processed-but-unfinished: 0/111
- canonical facts: copied from original `data/canonical` to keep ground truth comparable
- cloud verify artifact: `data_experiments/qwen3.5-2b/data/exports/cloud_verify_groq.json`

---

## 2. Results

Original baseline `v0.6.2` on original `data/`:
- local model: `qwen2.5-1.5b-instruct`
- Qdrant points: 7338
- BM25 chunks: 7335

Results after cloud verify — **3 runs per model**, median shown:

| Metric | Original `v0.6.2` baseline | Experiment `qwen3.5-2b` median | Experiment `qwen2.5-1.5b` median |
|---|---:|---:|---:|
| answer_hit | 47/55 | 45/55 | 45/55 |
| semantic_hit | 27/27 | 23/27 | 23/27 |
| citation_doc_hit | 42/50 | 32/50 | 32/50 |
| citation_page_hit | 21/27 | 14/27 | 14/27 |
| refusal_marker | 6–8/55 | 6/55 | 6/55 |

Mean values:
- `qwen3.5-2b`: answer `45.00/55`, semantic `23.00/27`, doc `32.00/50`, page `14.00/27`
- `qwen2.5-1.5b`: answer `44.67/55`, semantic `22.67/27`, doc `33.00/50`, page `14.67/27`

Key run detail:
- `qwen3.5-2b` run values are perfectly stable across 3 runs: `45`, `23`, `32`, `14`.
- `qwen2.5-1.5b` has one outlier-ish first run: `44`, `22`, `35`, `16`; runs 2–3 are `45`, `23`, `32`, `14`.

Reports:
- `data_experiments/qwen3.5-2b/data/exports/cloud_verify_groq.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_variance_summary_v3.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen35_v3.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen35_v3_run2.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen35_v3_run3.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen25_v3.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen25_v3_run2.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen25_v3_run3.json`

Interpretation:
- On the median metric, `qwen3.5-2b` and `qwen2.5-1.5b` are now equal on answer, semantic, citation doc, and citation page.
- `qwen3.5-2b` is more stable: all 3 runs are identical on the reported metrics.
- `qwen2.5-1.5b` has slightly higher mean doc/page because one run produced `35/50` doc and `16/27` page, but its median match qwen3.5.
- Experiment corpus still trails the original corpus clearly: answer `45/55` vs `47/55`, semantic `23/27` vs `27/27`, doc median `32/50` vs `42/50`, page median `14/27` vs `21/27`.
- Acceptance still depends on the local model only for a subset of questions; deterministic/retrieval paths dominate, so model differences are partly masked.

---

## 3. Những thay đổi kỹ thuật đã tạo

- `ModelRouter._local_model_from_env()` hỗ trợ:
  - `SCAN2RAG_EXPERIMENT=01`
  - `LOCAL_LLM_MODEL_EXPERIMENT_01=qwen3.5-2b`
- `.gitignore` thêm `data_experiments/`.
- Sửa import order trong `ocr_engine.py`: `torch` phải trước `paddle` để tránh lỗi `shm.dll WinError 127`.

---

## 4. Việc cần làm để có kết luận công bằng

1. Đã xong: qwen3-vl-4b rectification trên `111/111` bảng.
2. Đã xong: cloud verify Groq trên experiment corpus.
3. Đã xong: rebuild BM25/Qdrant/critical rules sau cloud verify.
4. Đã xong: chạy acceptance 3 lần cho cả `qwen3.5-2b` và `qwen2.5-1.5b` trên cùng experiment corpus đã cloud verify.
5. Đã xong: so sánh median với baseline original `v0.6.2`.
6. Còn lại nếu muốn kết luận chắc chắn hơn: phân tích lỗi cụ thể AC-id của experiment corpus để biết vì sao trượt 4 answer, 4 semantic, 18 citation doc, 13 citation page.

## 5. Kết luận

Sau cloud verify và 3 vòng acceptance mỗi model:
- Median của `qwen3.5-2b` và `qwen2.5-1.5b` **bằng nhau** trên answer, semantic, citation doc, citation page.
- `qwen3.5-2b` ổn định hơn vì 3 vòng cho cùng kết quả; `qwen2.5-1.5b` có một vòng lệch.
- Nếu xét mean, `qwen2.5-1.5b` hơi nhỉnh hơn về doc/page, nhưng vẫn chưa đủ bền để kết luận.
- Quan trọng hơn: experiment corpus vẫn kém baseline gốc rõ rệt, đặc biệt ở citation doc/page và semantic.

Vậy chưa có lợi thế rõ ràng của `qwen3.5-2b` trong thử nghiệm này. Yếu tố hạn chế lớn vẫn là chất lượng corpus/post-process, không chỉ là lựa chọn model local.