---
name: mk-current-branch
description: >-
  Work in the currently checked out Git branch instead of creating a worktree
  or switching branches. Use when the user says to stay on, use, keep, or
  commit to the current branch or this branch, to work here or in place, or
  says no worktree, skip the worktree, don't create a worktree, don't branch
  off main, or don't switch branches. Overrides any standing instruction to
  start work in a new worktree, except on the main branch, where it moves
  uncommitted changes to a new branch, or starts a new worktree when there
  are none.
metadata:
  slash-command: /mk-current-branch
---

# Work in the current Git branch

Work in the currently checked out Git branch. Do not create a worktree or switch to another branch, unless you are on the main branch.
If you are on the main branch and it has changes, put the unstaged and untracked changes on a new branch, and do not switch to a worktree.
If you are on the main branch and it has no changes yet, work in a new worktree.

## Usage

Invoke this skill with the `/mk-current-branch` slash command, or by telling the agent to stay on the current
branch, work here, or not create a worktree.
