# SKILL-SOURCES — provenance and refresh record

> Update this file BEFORE dropping a new skill folder (AGENTS.md standing rule 12).

## Canonical roots

Both roots are canonical per AGENTS.md: `.agent/skills/` **and** `.claude/skills/`.
`.claude/skills-disabled/` is the inactive pool. Global skill dirs are personal
convenience only and must not be required by repo docs.

| Root | Top-level folders | Triage | Note |
|---|---:|---|---|
| `.agent/skills/` | 45 | ACTIVE | repo-local kit + project skills |
| `.claude/skills/` | 105 | ACTIVE | repo-local kit + project skills; 43 names overlap with `.agent/skills` |
| `.claude/skills-disabled/` | 13 | DISABLED | inactive pool, not counted as active |

Active top-level folders: **150** (45 + 105), with **43** duplicate names across
roots; disabled pool **13**. No current `verify.mjs` gate checks this count —
this manifest is the audit record, not a generated assertion.

## New Scan2RAG skills (declared 2026-11-29)

| Skill | Folder | Source | License | Triage |
|---|---|---|---|---|
| `ocr-quality-loop` | `.claude/skills/ocr-quality-loop/` | Local custom | Apache-2.0 | ACTIVE |
| `canonical-source-fidelity` | `.claude/skills/canonical-source-fidelity/` | Local custom | Apache-2.0 | ACTIVE |
| `acceptance-harness` | `.claude/skills/acceptance-harness/` | Local custom | Apache-2.0 | ACTIVE |
| `scan2rag-domain-verifier` | `.claude/skills/scan2rag-domain-verifier/` | Local custom | Apache-2.0 | ACTIVE |

### Group members (existing, notable)

- `unslop`: <https://github.com/heydamir/unslop> · CC-BY-4.0 · anti-slop frontend refinement.
- `ocr-processing`: Local custom · Apache-2.0 · PDF inspection, OpenCV, PaddleOCR, CER/WER.
- `document-intelligence`: Local custom · Apache-2.0 · Vietnamese legal hierarchy and temporal versioning.
- `rag-advanced`: Local custom · Apache-2.0 · hybrid search, reranking, LM Studio/cloud routing.

## Refresh / add workflow

1. Add a row to the table above and increment the honest count.
2. Drop the folder into `.claude/skills/` (or `.claude/skills-disabled/`).
3. If the skill is used by the pre-task checklist, add it to `.agent/rules/AUTO_AGENT_LOADING.md`.
4. Run `node scripts/verify.mjs --fast` and `node scripts/verify.mjs --only doc-truth`.

`kit.config.json → skillPaths` currently lists `.claude/skills`; `.agent/skills`
is canonical per AGENTS.md but not yet registered there. Add it before relying
on config-driven skill discovery.
