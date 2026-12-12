---
name: mk-commit
description: Invoke /mk-commit-message and commit changes based on the generated message.
disable-model-invocation: true
allowed-tools: Bash(git diff:*) Bash(git log:*) Bash(git status:*) Bash(git add:*) Bash(git commit:*)
metadata:
  invocation: explicit-only
  slash-command: /mk-commit
---

# mk-commit

Invoke `/mk-commit-message` to generate a commit message based on the current changes, then commit those changes using the generated message.
