# Acceptance Harness

Use when measuring answer quality after answers, routing, graph, or corpus change.

## Commands

```bash
backend/.venv/Scripts/python.exe scripts/acceptance_run.py --verify-dataset
backend/.venv/Scripts/python.exe scripts/acceptance_run.py --mode all
backend/.venv/Scripts/python.exe scripts/acceptance_run.py --mode local --ids AC-51,AC-52
```

Report lands in `data/exports/acceptance_report.json` (gitignored). `--regrade` behavior: if prompt/answer wording changes but answers do not, recompute metrics and record `regraded_at` in the timeline.

## Reading results

- Treat model output as variable: run stability across repeats; do not overfit one run.
- Check `weak:true` expectations before celebrating `answer_hit` — 33 legacy expectations were single generic tokens.
- Strong questions AC-51/52 require full conclusion + correct doc/page, not a token substring.
- Always report `answer_hit`, doc/page hits, refusal, latency, and mode (local/cloud) together.
- Write a new timeline milestone with `generated_at`, not a vague "improved".

Never add this suite to CI: CI lacks Qdrant, LM Studio, and cloud keys.
