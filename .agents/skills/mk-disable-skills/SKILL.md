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

Accept a comma-separated list of skill names to disable.
A skill name followed by a star matches every skill with that prefix.
Disable each specified skill by appending "_DISABLED" to the name of its SKILL.md file.
For example, `mk-prompt/SKILL.md` becomes `mk-prompt/SKILL_DISABLED.md`.
If the skill is symlinked, follow the symlink to the real file and append "_DISABLED" there instead.
Use ONLY when the user explicitly requests to disable skills by name. Do not invoke automatically.

## Argument

| # | Name | Required | Example |
|---|------|----------|---------|
| 1 | `rawPrompt` | yes | `disable mk-prompt, mk-diagrams, cave*` |

`rawPrompt` holds a comma-separated list of the skills to disable. If it is not supplied, ask the user for it before proceeding.
