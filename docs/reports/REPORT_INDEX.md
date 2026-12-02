# Scan2RAG — Report Index and Reading Guide

**Report date:** 2026-12-02  
**Current version:** `0.6.2`  
**Main merge commit:** `ff7a390` — *Merge branch 'docs/ocr-roadmap' (release v0.6.2)*  
**Release tag:** `v0.6.2` → `c701c21`

This report set tells the Scan2RAG project as a continuous engineering story. It is written to answer six questions in order:

1. What was Scan2RAG supposed to solve?
2. What did we use to build it?
3. What did we actually do, phase by phase?
4. What improved, failed, or was reverted?
5. What is the measured current state?
6. What is still open?

## Why this report exists

The project started as a Vietnamese legal/military-medical RAG demo. It did not stay a demo. It became an evidence-controlled QA system with explicit refusal behavior. This distinction matters because the original metric — “answer contains the expected token” — was later proven insufficient. Token presence did not mean the answer was semantically correct or fully cited.

These reports preserve the uncomfortable parts too:
- re-bake regressions,
- rejected VLM output,
- invalid runs,
- cloud variance,
- citation misses,
- missing canonical facts.

## Report map

| File | Purpose | Read this first if... |
|---|---|---|
| `FULL_PROJECT_JOURNEY.md` | narrative journey from baseline to v0.6.2 | you want the full story |
| `FULL_TECHNICAL_APPENDIX.md` | architecture, stack, pipeline, commands, risks | you need engineering details |
| `EXPERIMENT_FAILURE_CHANGE_LEDGER.md` | attempts, failures, before/after, decisions | you want the experiment ledger |
| `METRICS_APPENDIX.md` | milestone-by-milestone numbers | you need evidence, not story |
| `TECHNICAL_ACADEMIC_REPORT.md` | concise academic framing | you need the executive version |
| `REPORT_INDEX.md` | reading guide | you are starting here |

## Evidence policy

No number in these reports was estimated. Main sources:
- `docs/ai-context/ACCEPTANCE_TIMELINE.md`
- `docs/ROADMAP.md`
- `docs/releases/v0.6.1.md`
- `docs/releases/v0.6.2.md`
- git history
- measured reports under `data/exports/`

When a claim is measured, the report cites the milestone or run file. When a claim is architectural, the report points to the relevant source path or command.

## Important honesty note

“Local 47/55” is not the same as “the system is 47% correct.” The dataset changed over time from 50 to 52 to 55 questions, and metrics measure different things:
- `answer_hit` = expected token present.
- `semantic_hit` = expected conclusion/equivalent present.
- citation doc/page = correct source and page.

The reports deliberately keep those metrics separate. The central lesson of this project is that combining them into one “accuracy” number hides the most important failures.