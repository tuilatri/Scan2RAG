# EXPLAIN_THE_NUMBER — Scan2RAG metric evidence rules

Every measured number that appears in a report, notebook, PR body, or milestone statement must be explainable.

A number without evidence is not a metric. It is a claim.

---

## 1. Required metadata

For each metric you report, declare:

1. **Source artifact**
   - acceptance JSON path
   - benchmark JSON path
   - notebook output path
   - script output path

2. **State**
   - corpus root or data state
   - model/provider
   - mode
   - branch/commit when behavior changed

3. **Run structure**
   - number of runs
   - median or mean when multiple runs exist
   - whether the metric was manually inspected

4. **Time**
   - `generated_at` for any generated artifact

5. **Boundary**
   - what the number does **not** prove

---

## 2. Examples

Bad:

```text
qwen3.5-2b median answer 45/55.
```

Better:

```text
qwen3.5-2b median answer 45/55.
Source: data_experiments/qwen3.5-2b/data/exports/acceptance_variance_summary_v3.json
Runs: 3
Corpus: after VLM rectify + Groq cloud verify
generated_at: 2026-12-03T15:18:07Z
Boundary: does not prove model superiority; citation/page metrics remain below original baseline.
```

---

## 3. Enforcement tool

Run:

```powershell
backend\.venv\Scripts\python.exe scripts\evaluation\check_metric_evidence.py
```

Initial controlled scope:

- `docs/reports/EXPERIMENT_QWEN35_2B_INTERIM.md`
- `docs/reports/METRICS_APPENDIX.md`
- `docs/reports/TECHNICAL_ACADEMIC_REPORT.md`
- `docs/ai-context/ACCEPTANCE_TIMELINE.md`

The checker looks for lines containing fraction-form metrics and warns when a line does not cite an artifact/evidence marker. Warnings are review items, not silent passes.

---

## 4. Hard rule

Never:

- invent a metric to fill a table
- copy an old metric into a new comparison without a source
- turn a missing metric into `0` to look stable
- report a single non-deterministic model output as a conclusion