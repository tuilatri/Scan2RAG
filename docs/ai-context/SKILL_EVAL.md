# SKILL_EVAL — comparing skills and prompts without fooling ourselves

Use this harness when adding/changing a skill, rule, prompt, retrieval behavior, or agent workflow.

It follows the Lauren Tan idea that skills should be tested like code: same task, with and without the change, then compare measured behavior.

---

## 1. Non-negotiable rules

1. Do not edit answer keys to pass.
2. Do not compare different corpus states unless the report explicitly says so.
3. Do not declare a change is better from a single run when the output is non-deterministic.
4. Do not loosen acceptance thresholds to make a treatment look better.
5. Missing artifacts must be reported, not skipped silently.

---

## 2. Baseline vs treatment

Two roles:

- **baseline**: current documented behavior/config
- **treatment**: changed skill/prompt/config being evaluated

Example command after running acceptance for each side:

```powershell
backend\.venv\Scripts\python.exe scripts\evaluation\skill_eval_harness.py `
  --baseline data\exports\acceptance_baseline.json `
  --treatment data\exports\acceptance_treatment.json `
  --name retrieval-table-boost `
  --skill scan2rag-domain-verifier `
  --branch feat/scan2rag-agent-reliability `
  --model qwen2.5-1.5b-instruct
```

The harness does not run the model or OCR. It compares real acceptance artifacts produced by the repo’s acceptance harness.

---

## 3. Metrics to compare

At minimum:

- `answer_hit`
- `semantic_hit` when present
- `citation_doc_hit`
- `citation_page_hit`
- `refusal_marker`
- `secondary_cloud_count`
- `local_fallback_count`

For non-deterministic local/cloud runs:

- run at least 3 times per side
- report median and mean
- identify unstable metrics explicitly

---

## 4. Output

The harness writes local-only evidence:

- `data/exports/evaluation_local/skill_eval_<name>.json`

Required fields:

- `generated_at`
- baseline/treatment artifact paths
- run counts
- metrics for each side
- delta
- corpus/model metadata if provided
- status `PASS` / `NEEDS-REVIEW` / `INCOMPLETE`

NEEDS-REVIEW is returned when a metric improves but another critical metric regresses. That is not an automatic failure; it is a review call for the owner.

---

## 5. Suggested review checklist

- Did a low-level mechanical issue get fixed or merely masked?
- Did fail-closed refusal behavior change?
- Did citation reliability improve without losing answer coverage?
- Did refusal markers move for a legitimate reason?
- Was the baseline artifact generated on a comparable corpus state?