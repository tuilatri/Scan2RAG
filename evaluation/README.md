# Evaluation Suite

Jupyter evaluation suite cho Scan2RAG. Mục tiêu là cho thấy toàn bộ quá trình OCR, chunking, retrieval, acceptance, experiment local model và future priorities trong một bộ notebook chạy được.

## Notebooks

| Notebook | Mục đích |
|---|---|
| `00_evaluation_index.ipynb` | Bản đồ toàn bộ stage và artifact availability |
| `01_ocr_ingestion_quality.ipynb` | OCR engine comparison, diacritics, VLM/auditor scalar metrics |
| `02_structure_chunking_audit.ipynb` | Chunk/node/page benchmark và point-consistency data |
| `03_hybrid_retrieval_audit.ipynb` | BM25/Qdrant consistency và acceptance retrieval summaries |
| `04_acceptance_timeline_overview.ipynb` | Timeline trước/sau các acceptance artifacts |
| `05_release_v062_serving_acceptance.ipynb` | Các acceptance gần nhất theo mode |
| `06_qwen35_experiment_comparison.ipynb` | qwen3.5-2b vs qwen2.5-1.5b trên experiment corpus |
| `07_citation_failure_analysis.ipynb` | Liệt kê record fail citation/answer thật |
| `08_future_upgrade_priorities.ipynb` | Target baseline vs current experiment metric |

## Requirements

Cài evaluation runtime:

```powershell
backend\.venv\Scripts\python.exe -m pip install -r requirements-evaluation.txt
```

Cài Jupyter kernel riêng cho suite:

```powershell
backend\.venv\Scripts\python.exe -m ipykernel install --user --name scan2rag-eval --display-name "Scan2RAG Eval"
```

## Execute all notebooks

Notebooks đọc dữ liệu từ `data/benchmarks` và `data/exports`. Các artifact này nằm local nên phải chạy trên máy có data.

Từ repo root:

```powershell
$repo = (Resolve-Path .).Path
$env:SCAN2RAG_ROOT = $repo
$env:PYTHONPATH = "$repo;$env:PYTHONPATH"
$python = "$repo\backend\.venv\Scripts\python.exe"
foreach ($nb in Get-ChildItem "$repo\evaluation\*.ipynb") {
  & $python -m nbconvert --to notebook --execute --inplace $nb.FullName --ExecutePreprocessor.timeout=900
}
```

Render HTML local:

```powershell
$repo = (Resolve-Path .).Path
$python = "$repo\backend\.venv\Scripts\python.exe"
foreach ($nb in Get-ChildItem "$repo\evaluation\*.ipynb") {
  & $python -m nbconvert --to html --output-dir "$repo\evaluation\rendered" $nb.FullName
}
```

## Data policy

- Source of truth: các file JSON artifact hiện có.
- Local-only outputs:
  - `data/exports/evaluation_local/`
  - `evaluation/rendered/`
- Notebook không được ghi số liệu không có trong artifact.
- Nếu thiếu artifact, notebook sẽ hiện `MISSING ARTIFACT`.
- Không hạ tiêu chí acceptance cho dễ pass.

## Maintenance

Regenerate notebook code nếu loader hoặc artifact schema đổi:

```powershell
backend\.venv\Scripts\python.exe scripts\evaluation\build_evaluation_notebooks.py
```

Sau khi regenerate, phải execute lại toàn bộ notebook.

## Latest execution

Xem `evaluation/reports/execution_log.md`.