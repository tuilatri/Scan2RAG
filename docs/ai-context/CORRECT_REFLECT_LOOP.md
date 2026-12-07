# CORRECT_REFLECT_LOOP — Scan2RAG failure-to-enforcement loop

When an agent makes a class of mistake twice, do not just correct the current file again. Turn the lesson into structure.

---

## 1. Trigger

Escalate to this loop when either condition is true:

1. The same correction is requested a second time in one task.
2. A known trap reappears in a new file/module/changed scope.

---

## 2. Fix escalation order

Fix at the highest layer that can actually prevent recurrence:

1. **Architecture / module boundary** — make the wrong shape hard to represent.
2. **Types / data schema** — reject invalid state at parse time.
3. **Lint rule / static analysis** — mechanically fail on the pattern.
4. **Test / gate** — fail when the invariant breaks.
5. **Docs** — only after the enforcement is proven stable.

Do not stop at prose if a mechanical enforcement is possible.

---

## 3. Required table

Maintain this pairing inside the change report or `KNOWN_TRAPS.md` when a new trap is discovered:

| Mistake / trap | Current enforcement | Gap / next action | Evidence |
|---|---|---|---|
| *(example only)* BMI boundary drift | `backend/tests/test_domain_behavior_verifier.py` | None for boundary unit logic | pytest output |
| Short `mc` → `mục` rule corrupts medical terms (`giác mạc`, `niêm mạc`, `mắc bệnh`, `bút mực`, `mặc quần`, `mức độ`) | `backend/tests/test_vietnamese_corrector.py` (113 cases) + `build_clean_corpus.py` known-artifact scan | Residual digit-bearing `mc` contexts documented in `P9_FINETUNE_READINESS.md` | 406 backend tests passed; `artifact_scan.clean=true` |

A mistake with no mechanical enforcement is allowed temporarily, but must be listed as a gap, not ignored.

---

## 4. Reflect after larger work

For large refactors, migrations, OCR/VLM corrections, or acceptance improvements:

1. List what was unexpectedly slow.
2. List every repeated correction class.
3. Record whether a script, lint rule, gate, or doc should own the correction next time.
4. Propose exactly one concrete archive step:
   - new lint rule
   - new gate
   - new test
   - new skill edit

---

## 5. Tool

Use:

```powershell
backend\.venv\Scripts\python.exe scripts\evaluation\correct_reflect_scan.py
```

Output:

- trap / heading
- detected mechanical enforcement keywords
- gap status
- local evidence JSON under `data/exports/evaluation_local/`

`correct_reflect_scan.py` never modifies docs or data. It only reports what is already enforceable.