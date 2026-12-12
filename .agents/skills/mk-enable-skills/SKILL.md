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

Accepts a comma-separated list of skill names to enable.
Enable specified skills by removing "_DISABLED" from the SKILL.md file in question.
For example, `mk-prompt/SKILL_DISABLED.md` would become `mk-prompt/SKILL.md`.
If the skill is symlinked, follow the symlink to the actual file and remove "_DISABLED" there instead.
Use ONLY when the user explicitly requests to enable skills by name. Do not invoke automatically.

## Argument

| # | Name | Required | Example |
|---|------|----------|---------|
| 1 | `rawPrompt` | yes | `enable mk-prompt, mk-diagrams` |

`rawPrompt` should contain a comma-separated list of the skills to enable. If not supplied, ask the user for it before proceeding.
