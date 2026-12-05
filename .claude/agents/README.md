# Agent roles — Scan2RAG

The 15 role files in this directory are ready to use. This is the canonical role-card root.

Each role card follows the same structure:

```text
frontmatter
Required Reading
Owned Scope
Verify (definition of done)
Escalate
Never Do
Handover Format
```

General rules live in `AGENTS.md`. Role cards only add domain-specific constraints and verification.

## Current roles

| Role | File | Scope |
|---|---|---|
| Backend engineer | `be-engineer.md` | Backend API, services, tests |
| Frontend engineer | `fe-engineer.md` | React UI, frontend tests, build |
| Database engineer | `db-engineer.md` | Database schema, vector/index audits |
| DevOps/CI | `devops-ci.md` | CI, lint, verify gates |
| Documentation writer | `doc-writer.md` | Docs and doc-truth |
| QA reviewer | `qa-reviewer.md` | Independent read-only QA |
| Security auditor | `security-auditor.md` | Auth matrix, security audit |
| Test writer | `test-writer.md` | Unit/integration tests, counts |
| Release manager | `release-manager.md` | PR readiness, release checks |
| Data pipeline engineer | `data-pipeline-engineer.md` | Ingestion, corpus audit, domain behavior |
| RAG/eval engineer | `rag-eval-engineer.md` | Retrieval, reranking, acceptance |
| OCR/vision specialist | `ocr-vision-specialist.md` | OCR, layout, table/number-lock |
| Legal/health specialist | `legal-domain-specialist.md` | Authority, versioning, domain invariants |
| Gardener | `gardener.md` | Maintenance and drift detection |
| Orchestrator | `orchestrator.md` | Task sequencing, role assignment, verification |

## Verify rule

A role card is not done just because it exists. Its Verify section must point to real commands or artifacts. Do not use placeholder text like `audit report` or `PR checklist`.

## Legacy root

`.agent/agents/` is the legacy Claude-native set. The canonical orchestrator is this directory's `orchestrator.md`. See `.agent/agents/README.md` for the legacy note.

## Change policy

- Add new roles only when they own a real scope.
- Keep one owner per file.
- Update role count here and in `AGENTS.md` Quick Facts when adding/removing roles.
- Never add skills or roles without updating `SKILL-SOURCES.md` when the change introduces a skill.
