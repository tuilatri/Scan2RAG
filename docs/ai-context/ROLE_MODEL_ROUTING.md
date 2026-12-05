# ROLE_MODEL_ROUTING — agent/model lanes for Scan2RAG

This is not a replacement for runtime `ModelRouter`. It documents which agent/model lane to use for work lanes so the 4GB VRAM laptop stays predictable.

---

## 1. Work lanes

| Work lane | Preferred lane | Why |
|---|---|---|
| File/module discovery, impact analysis | code intelligence / read-only exploration | Symbol-level call graph avoids blind edits |
| Deterministic validation | local Python verifier/gate | Fully reproducible and cheap |
| OCR/VLM table extraction | local Python + PaddleOCR/Qwen-VL phase | Needs GPU; run sequentially, not with QA LLM |
| Retrieval/embedding audit | local Python + Qdrant/BM25 audit | Durable artifacts and exact counts |
| Simple extraction/classification repair | local small LLM, e.g. `qwen2.5-1.5b-instruct` | Fits local VRAM when no OCR job is running |
| Multi-document reasoning/legal comparison | cloud LLM | Avoids local VRAM/context pressure |
| Domain correctness review | human/owner or role `legal-domain-specialist` | Legal/medical ambiguity is not delegated |
| Maintenance/refactor pruning | `gardener` role | Keeps code/doc/data drift from growing |

---

## 2. Runtime owner

Runtime query routing remains existing `ModelRouter` behavior. Do not create a second local/cloud decision engine for ordinary QA without a separate approved code change.

---

## 3. Hardware sequencing rules

For a 4GB VRAM machine:

- Run OCR/VLM/indexing and LLM serving as separate phases.
- Unload the local chat model before starting OCR/VLM when memory pressure is high.
- Unload OCR/VLM before long local QA runs.
- Record the loaded model in experiment reports when comparing model behavior.
- Do not co-load OCR/VLM + chat LLM + multiple cloud verifiers at once unless a run proves it fits.

---

## 4. Agent role mapping

| Role | Existing file |
|---|---|
| Backend engineer | `.claude/agents/be-engineer.md` |
| Frontend engineer | `.claude/agents/fe-engineer.md` |
| Database engineer | `.claude/agents/db-engineer.md` |
| DevOps/CI | `.claude/agents/devops-ci.md` |
| QA reviewer | `.claude/agents/qa-reviewer.md` |
| Security auditor | `.claude/agents/security-auditor.md` |
| Test writer | `.claude/agents/test-writer.md` |
| Documentation writer | `.claude/agents/doc-writer.md` |
| Release manager | `.claude/agents/release-manager.md` |
| Data pipeline engineer | `.claude/agents/data-pipeline-engineer.md` |
| RAG/eval engineer | `.claude/agents/rag-eval-engineer.md` |
| OCR/vision specialist | `.claude/agents/ocr-vision-specialist.md` |
| Legal/health specialist | `.claude/agents/legal-domain-specialist.md` |
| Gardener | `.claude/agents/gardener.md` |
| Orchestrator | `.claude/agents/orchestrator.md` |

The orchestrator sequences work and verifies gates. It does not own feature files unless explicitly assigned a concrete scope.

---

## 5. Human approval lanes

Never automate without explicit owner instruction:

- merge to `main`
- release/tags
- data deletion
- canonical legal/medical changes
- experiment data overwrite
- external-facing publication