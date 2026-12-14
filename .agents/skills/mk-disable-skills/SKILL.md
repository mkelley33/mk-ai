---
name: mk-disable-skills
description: >
  Disables specified skills by appending "_DISABLED" to their SKILL.md files. Accepts a comma-separated list of skill names to disable.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-disable-skills
  args: rawPrompt
---

# mk-disable-skills

Accepts a comma-separated list of skill names to disable.
Skill followed by a star will match all skills with that prefix.
Disable specified skills by appending "_DISABLED" to the SKILL.md file in question.
For example, `mk-prompt` would become `mk-prompt/SKILL_DISABLED.md`.
If the skill is symlinked, follow the symlink to the actual file and append "_DISABLED" there instead.
Use ONLY when the user explicitly requests to disable skills by name. Do not invoke automatically.

## Argument

| # | Name | Required | Example |
|---|------|----------|---------|
| 1 | `rawPrompt` | yes | `disable mk-prompt, mk-diagrams, cave*` |

`rawPrompt` should contain a comma-separated list of the skills to disable. If not supplied, ask the user for it before proceeding.
