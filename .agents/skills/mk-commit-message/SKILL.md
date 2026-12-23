---
name: mk-commit-message
description: Generate a commit message to copy based on the recent changes in the current branch that are unstaged, staged, or untracked.
allowed-tools: Bash(git diff:*) Bash(git log:*) Bash(git status:*) Bash(git add:*)
---

## Instructions

Generate a git commit message. Follow these steps in order:

1. Inspect the working tree:
   - Run `git status --short` to see staged, unstaged, and untracked files.
   - Run `git diff HEAD` and `git diff --cached` to read the changes.
2. If there are no changes of any kind, stop and report that there is nothing to commit.
3. Check for repository conventions and let them override the defaults below:
   - Look in `.gitmessage`, `CONTRIBUTING.md`, `commitlint.config.*`, and recent `git log` history for the project's established style.
4. Generate the commit message:
   - Write a subject of at most 50 characters, in the imperative mood. After the subject's prefix, include the gitmoji that signals the change type, such as feat: ✨, test: ✅, fix: 🐛, refactor: ♻️, docs: 📝, chore: 🔧, perf: ⚡, style: 🎨.
   - Follow the subject with one blank line.
   - Write a body with each line hard-wrapped at 72 characters or fewer. Explain what changed and why, not how. Omit the body for a trivial one-line change.
   - Never include "Co-authored-by" or any AI or Claude attribution line.
5. Present the message in a form that is safe to paste into zsh:
   - Put single quotes around the message.
   - Escape any internal single quote as '\''.
   - For a multi-line body, use repeated -m flags or a quoted heredoc.
6. After presenting the message to copy, run `git add .` to stage all changes, but only if the changes are not yet staged.
7. Stop. Do not run `git commit` or any other commands. Do not output anything else.
