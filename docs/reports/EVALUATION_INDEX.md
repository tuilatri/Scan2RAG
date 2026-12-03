# Evaluation Index

Bộ evaluation đầy đủ của Scan2RAG được triển khai bằng Jupyter notebooks trong `evaluation/`.

- Suite guide: [`evaluation/README.md`](../../evaluation/README.md)
- Execution log: [`evaluation/reports/execution_log.md`](../../evaluation/reports/execution_log.md)
- Loader: [`scripts/evaluation/build_evaluation_tables.py`](../../scripts/evaluation/build_evaluation_tables.py)
- Notebook generator: [`scripts/evaluation/build_evaluation_notebooks.py`](../../scripts/evaluation/build_evaluation_notebooks.py)
- Evaluation dependencies: [`requirements-evaluation.txt`](../../requirements-evaluation.txt)

## Latest execution

- generated_at: `2026-12-03T15:18:07Z`
- Result: `9/9` notebook OK
- HTML render: `9/9` OK, output local-only under `evaluation/rendered/`

## Notebook map

| Notebook | Scope |
|---|---|
| `00_evaluation_index.ipynb` | Stage map and artifact availability |
| `01_ocr_ingestion_quality.ipynb` | OCR, diacritics, VLM/auditor benchmarks |
| `02_structure_chunking_audit.ipynb` | Chunk/node/page structure evidence |
| `03_hybrid_retrieval_audit.ipynb` | Hybrid retrieval and point consistency |
| `04_acceptance_timeline_overview.ipynb` | Acceptance timeline from real artifacts |
| `05_release_v062_serving_acceptance.ipynb` | Latest serving acceptance evidence |
| `06_qwen35_experiment_comparison.ipynb` | qwen3.5-2b vs qwen2.5-1.5b |
| `07_citation_failure_analysis.ipynb` | Failed records and failure classes |
| `08_future_upgrade_priorities.ipynb` | Target vs current upgrade priorities |

## Data policy

Source of truth là các artifact JSON hiện có. Notebooks không fabricate metrics. Nếu thiếu artifact, notebook hiển thị explicit missing warning. Normalization/output local nằm dưới `data/exports/evaluation_local/` và `evaluation/rendered/`.