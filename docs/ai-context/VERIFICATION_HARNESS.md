# VERIFICATION_HARNESS — Scan2RAG proving behavior

This document defines the minimum verification standard for agent work that changes behavior. It adapts the “verification first” pattern learned from Lauren Tan / pstack, without importing Cursor-only tooling.

---

## 1. Core rule

Before an agent reports done, it must show evidence from a real artifact or a real command.

Acceptable evidence:

- acceptance JSON summary
- corpus audit output
- retrieval/citation report
- notebook execution output with `generated_at`
- specific pytest output with counts
- rendered table/chart evidence for user-facing claims

Not acceptable as sole proof:

- “the code compiles”
- “the unit tests pass” when the change affects a domain behavior not covered by the test
- “the model says it is correct”
- “the output looks likely”

---

## 2. Required verification levels

| Change type | Minimum verification |
|---|---|
| OCR / ingestion / preprocessing | OCR audit + corpus audit + affected acceptance IDs |
| VLM / table rectification | VLM report + remediation count + affected acceptance IDs |
| chunking / structure | index consistency + chunk audit + citation checks |
| hybrid retrieval / reranking | retrieval audit + acceptance local run + citation doc/page |
| canonical facts / eligibility | domain verifier + tests + acceptance local run |
| experiment/model comparison | acceptance 3-run or explicit variance-safe statement |
| docs/report-only | doc-truth + metric evidence checker |

---

## 3. Deterministic domain verifier

The project-specific deterministic verifier lives at:

- `scripts/evaluation/verify_domain_behavior.py`

It checks:

- local artifacts exist
- BMI boundary helper behavior
- refractive-distance boundary helper behavior
- acceptance artifacts include required metric fields
- acceptance exports do not contain fabricated missing values
- report claim metadata links exist when checked by a later scope

Run from repo root:

```powershell
backend\.venv\Scripts\python.exe scripts\evaluation\verify_domain_behavior.py
```

The script must exit non-zero on FAIL. It prints `MISSING ARTIFACT` when local data is unavailable and must not convert that into PASS.

---

## 4. Evidence bundle for larger changes

For a feature/fix that spans multiple files or components, the final report must include:

- changed files
- commands run
- exit code
- key output lines
- affected acceptance IDs
- artifact paths
- `generated_at` for any newly generated report
- whether old metrics changed and why

---

## 5. Skill integration

Repo-local skill:

- `.claude/skills/scan2rag-domain-verifier/SKILL.md`

The agent should load that skill when the task touches:

- OCR/VLM/table extraction
- retrieval/citation quality
- canonical facts/eligibility
- experiment model/evaluation

---

## 6. Hardware guardrail

For 4GB VRAM machines:

- Do not run OCR/VLM retraining/ingestion concurrently with local LLM serving when unnecessary.
- Do not co-load multiple large local models unless the model list has been verified to fit.
- Prefer sequential model phases and record which model was loaded during a run.

The verifier does not enforce hardware state, but generated comparison reports must record model phase when model behavior is involved.

---

## 7. Do not

- Do not edit answer keys to pass a metric.
- Do not create a “verification” script that always exits 0.
- Do not claim PASS when an artifact is missing.
- Do not weaken thresholds to make a milestone look green.