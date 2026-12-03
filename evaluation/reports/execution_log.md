# Evaluation Execution Log

- generated_at: `2026-12-03T15:18:07Z`
- repository root: `F:\GitHub_Interesting_Repos\Scan2RAG`
- branch at execution: `main`
- runtime: `backend/.venv`
- Python: `3.12.10`
- pandas: `2.3.3`
- matplotlib: `3.11.2`
- nbconvert: `7.17.2`
- Jupyter kernel: `scan2rag-eval`

## Command

```powershell
$repo = "F:\GitHub_Interesting_Repos\Scan2RAG"
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = "$repo;$env:PYTHONPATH"
Set-Location -LiteralPath $repo
& "$repo\backend\.venv\Scripts\python.exe" "$repo\scripts\evaluation\build_evaluation_notebooks.py"
foreach ($nb in Get-ChildItem -LiteralPath "$repo\evaluation" -Filter "*.ipynb") {
  & "$repo\backend\.venv\Scripts\python.exe" -m nbconvert --to notebook --execute --inplace $nb.FullName --ExecutePreprocessor.timeout=900
}
foreach ($nb in Get-ChildItem -LiteralPath "$repo\evaluation" -Filter "*.ipynb") {
  & "$repo\backend\.venv\Scripts\python.exe" -m nbconvert --to html --output-dir "$repo\evaluation\rendered" $nb.FullName
}
```

## Result

- Notebook execution:
  - `00_evaluation_index.ipynb`: OK
  - `01_ocr_ingestion_quality.ipynb`: OK
  - `02_structure_chunking_audit.ipynb`: OK
  - `03_hybrid_retrieval_audit.ipynb`: OK
  - `04_acceptance_timeline_overview.ipynb`: OK
  - `05_release_v062_serving_acceptance.ipynb`: OK
  - `06_qwen35_experiment_comparison.ipynb`: OK
  - `07_citation_failure_analysis.ipynb`: OK
  - `08_future_upgrade_priorities.ipynb`: OK
- Total: `9/9` notebook OK
- HTML render: `9/9` OK
- HTML output directory: `evaluation/rendered/`
- Notebook outputs are saved inside `.ipynb`; HTML is local-only and gitignored.

## Notes

- Missing artifacts are displayed explicitly when absent.
- No acceptance threshold was weakened for this evaluation suite.
- No code/data artifact was modified during notebook execution.