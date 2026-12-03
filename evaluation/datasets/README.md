# Evaluation Datasets

Folder này không lưu dataset lớn.

Dataset/source artifacts được notebooks đọc trực tiếp từ các đường dẫn local có sẵn:

## Main corpus artifacts

- `data/benchmarks/ocr_engine_comparison.json`
- `data/benchmarks/diacritics_verification.json`
- `data/benchmarks/ragas_milestone2_report.json`
- `data/benchmarks/ocr_comparison/benchmark_summary.json`
- `data/benchmarks/ocr_comparison/gemini_auditor_report.json`
- `data/benchmarks/ocr_comparison/qwen3_vl_4b_report.json`

## Acceptance artifacts

- `data/exports/acceptance_*.json`
- `data/exports/eval_run1.json`
- `data/exports/eval_run2.json`
- `data/exports/eval_run3.json`

## Experiment artifacts

- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen35_v3.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen35_v3_run2.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen35_v3_run3.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen25_v3.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen25_v3_run2.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_local_qwen25_v3_run3.json`
- `data_experiments/qwen3.5-2b/data/exports/acceptance_variance_summary_v3.json`
- `data_experiments/qwen3.5-2b/data/exports/cloud_verify_groq.json`

## Local-only policy

Không copy dataset vào folder này. Notebook chỉ đọc file source thật để tránh lệch số liệu và lãng phí dung lượng repo.