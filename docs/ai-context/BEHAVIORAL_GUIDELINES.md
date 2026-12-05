# BEHAVIORAL_GUIDELINES — Scan2RAG

Thinking principles and skill/agent selection for this repo. These are project rules, not generic engineering-kit placeholders.

## 1. Think Before Coding

- State assumptions. If uncertain, ask.
- Simplicity First. Surgical Changes.
- Change data shape before adding branching logic.
- Add complexity only when proven necessary.

## 2. Goal-Driven Execution

- Define done as measurable evidence, not “looks right”.
- Prove behavior against a real artifact or real command output.
- If the same correction is needed twice, encode it as a test, lint rule, gate, or script instead of writing another prose reminder.

## 3. Skill / Agent Auto-Selection

Skills live in repo-local roots: `.claude/skills/` and `.agent/skills/`. Load a skill only when the task matches its trigger — loading costs context.

| Task Type | Load |
|---|---|
| Any code change | `clean-code` |
| PDF processing, OpenCV, PaddleOCR | `ocr-processing`, `python-patterns`, `clean-code` |
| Legal document structure, chunking | `document-intelligence`, `python-patterns`, `clean-code` |
| RAG, vector search, Qdrant, rerank | `rag-advanced`, `api-patterns`, `database-design` |
| Local/cloud LLM routing, LangGraph | `rag-advanced`, `api-patterns`, `python-patterns` |
| FastAPI / backend API | `api-patterns`, `python-patterns`, `clean-code` |
| Frontend / React UI / OCR review | `impeccable`, `unslop`; optional `ui-ux-pro-max`, `react-patterns`, `typescript-expert`, `clean-code` |
| PostgreSQL / migrations | `database-design`, `clean-code` |
| Testing / RAGAS / OCR benchmarks | `testing-patterns`, `pytest`, `tdd` |
| Debugging / diagnostics | `systematic-debugging`, `diagnosing-bugs`, `clean-code` |
| Planning / architecture | `writing-plans`, `architecture`, `to-spec` |
| GitNexus / code exploration | `gitnexus/gitnexus-exploring`, `gitnexus/gitnexus-impact-analysis` |
| OCR/VLM/citation verification | `scan2rag-domain-verifier`, `ocr-processing`, `rag-advanced`, `clean-code` |

**Triage discipline**: move irrelevant skills to `.claude/skills-disabled/` and record the reason in `SKILL-SOURCES.md`. Do not re-enable them "just in case".

## 4. Comments and Complexity

Borrowed from Lauren Tan/pstack and Matt Pocock skills:

- If a comment is needed to explain a name, rename the name.
- Delete obvious comments. Keep only comments that preserve non-obvious invariants.
- Encode constraints in structure first:
  - type/schema
  - lint rule
  - unit test
  - runtime check
  - gate
- Keep functions small. Prefer guard clauses over deep nesting.
- Count readers' hidden state: collapse one-caller wrappers, reduce mutable scope, avoid extra layers.
- Use the deletion test: if removing a module does not concentrate complexity, the module is probably shallow.
- Never use a comment as the only enforcement for a legal/medical rule or a numeric invariant.

Good comment targets in Scan2RAG:

- `torch` must be imported before PaddleOCR on Windows.
- Number-lock requires `Counter(original) == Counter(rectified)`.
- A missing authority must fail closed.
- Superseded TT105 must not be treated as current without VBHN88/TT106 context.

Bad comment targets:

- "This function gets user by ID."
- "We import requests here."
- "This is the retrieval step."
- Any rule that could become a test or gate.

## 5. Verification Before Done

- Build success is not proof of behavior.
- Tests pass is not proof when the changed behavior is not covered.
- Use real artifacts with `generated_at`.
- For behavior-facing changes use `FEATURE_MAP.md` and `VERIFICATION_HARNESS.md`.
- For repeated failures use `CORRECT_REFLECT_LOOP.md`.
- For skills/prompts/workflows use `SKILL_EVAL.md`.

## 6. Do Not Use

- Do not load PixiJS skills for Scan2RAG work.
- Do not load game-development skills.
- Do not rely on global skills; repo must work from local skills only.
- Do not add a role or skill without a real owned scope and verification command.