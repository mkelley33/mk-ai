---
name: mk-current-branch
description: >-
  Work in the currently checked out Git branch instead of creating a worktree
  or switching branches. Use when the user says to stay on, use, keep, or
  commit to the current branch or this branch, to work here or in place, or
  says no worktree, skip the worktree, don't create a worktree, don't branch
  off main, or don't switch branches. Overrides any standing instruction to
  start work in a new worktree, except on the main branch: there it moves
  uncommitted changes to a new branch, or starts a new worktree when there
  are none.
metadata:
  slash-command: /mk-current-branch
---

# Work in the Current Git Branch

Work in the currently checked out Git branch instead of switching to another branch automatically in a worktree unless you are on the main branch.
If you are on the main branch, and there are no changes to commit, and no work is being done on the current branch, the skill may allow switching to a worktree for other branches as needed.
If you are on the main branch, and it has changes, put any unstaged or untracked changes on a new branch and don't switch to a work tree.
If you are on the main branch and there are no changes yet, work in a new worktree.

This skill ensures that all Git operations are performed in the context of the current branch, maintaining consistency
and avoiding unintended branch changes.

## Usage

Invoke this skill using the `/mk-current-branch` slash command or by instructing the agent to stay on the current
branch, work here, or avoid creating a worktree.