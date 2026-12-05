# `.agent/agents/` — Legacy agent root

This directory is the legacy Claude-native agent set from the earlier `.agent/` workflow.

Canonical role cards are now in:

```text
.claude/agents/
```

In particular, the canonical orchestrator role card is:

```text
.claude/agents/orchestrator.md
```

The file `orchestrator.md` in this directory is a legacy adapter only. It remains for older workflows that reference `.agent/agents/`, but new work should use `.claude/agents/`.

Do not add new roles here unless a legacy workflow specifically requires it. Add new roles to `.claude/agents/` and update:

- `.claude/agents/README.md`
- `AGENTS.md` Quick Facts
- `docs/ai-context/ROLE_MODEL_ROUTING.md`