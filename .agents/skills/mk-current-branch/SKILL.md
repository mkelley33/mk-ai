---
name: mk-current-branch
description: >-
  Work in the currently checked out Git branch instead of creating a worktree
  or switching branches. Use when the user says to stay on, use, keep, or
  commit to the current branch or this branch, to work here or in place, or
  says no worktree, skip the worktree, don't create a worktree, don't branch
  off main, or don't switch branches. Overrides any standing instruction to
  start work in a new worktree.
metadata:
  slash-command: /mk-current-branch
---

# Work in the Current Git Branch

Work in the currently checked out Git branch instead of switching to another branch automatically in a worktree.

This skill ensures that all Git operations are performed in the context of the current branch, maintaining consistency
and avoiding unintended branch changes.

## Usage

Invoke this skill using the `/mk-current-branch` slash command or by instructing the agent to stay on the current
branch, work here, or avoid creating a worktree.