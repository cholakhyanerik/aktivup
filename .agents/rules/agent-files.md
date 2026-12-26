---
description: "How the shared files of Claude and Gemini work"
trigger: glob
globs: "CLAUDE.md, GEMINI.md, AGENTS.md, MEMORY.md, .claude/**, .agents/**, .gemini/**, scripts/agents_*.py"
---
# Agent files

| What | Claude Code | Gemini CLI | Antigravity |
|---|---|---|---|
| Main rules | `CLAUDE.md` | `GEMINI.md` | `AGENTS.md`, `GEMINI.md` |
| Memory | `MEMORY.md` | `MEMORY.md` | `MEMORY.md` |
| Path rules | `.claude/rules/` | open by hand | `.agents/rules/` |
| Skills | `.claude/skills/` | `.agents/skills/` | `.agents/skills/` |
| Subagents | `.claude/agents/` | `.gemini/agents/` | `.agents/agents/` |
| Hooks | `.claude/settings.json` | `.gemini/settings.json` | `.agents/hooks.json` |

- `scripts/agents_sync.py` copies an edit, a new file or a deletion from any tool to the others. The hooks run it.
- `.agents/sync.json` stores the last common state. Never edit it by hand, always commit it.
- "Edited differently": two copies changed at once. Merge them, make them equal, run the script again.
- Rules differ only in frontmatter: Claude `paths: "a, b"`, Antigravity `trigger: glob` and `globs: "a, b"`. One line, comma separated, in quotes. The script translates it. Antigravity silently skips a file without a trigger.
- Skills and subagents use only fields that all tools know: `name`, `description`, and `model: inherit` for subagents.
- `MEMORY.md`: one line per fact, at most 200 lines, no names, phones or secrets. Correct old lines instead of adding new ones.
- Hook commands start with `uv run --no-project`: it works on Windows and before `uv sync`.
