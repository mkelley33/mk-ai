---
name: mk-enable-skills
description: >
  Enables specified skills by removing "_DISABLED" from their SKILL.md files. Accepts a comma-separated list of skill names to enable.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-enable-skills
  args: rawPrompt
---

# mk-enable-skills

Accept a comma-separated list of skill names to enable.
Enable each specified skill by removing "_DISABLED" from the name of its SKILL.md file.
For example, `mk-prompt/SKILL_DISABLED.md` becomes `mk-prompt/SKILL.md`.
If the skill is symlinked, follow the symlink to the real file and remove "_DISABLED" there instead.
Use ONLY when the user explicitly requests to enable skills by name. Do not invoke automatically.

## Argument

| # | Name | Required | Example |
|---|------|----------|---------|
| 1 | `rawPrompt` | yes | `enable mk-prompt, mk-diagrams` |

`rawPrompt` holds a comma-separated list of the skills to enable. If it is not supplied, ask the user for it before proceeding.
