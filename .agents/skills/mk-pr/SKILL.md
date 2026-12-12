---
name: mk-pr
description: Generate a pull request title and description from the current branch's commits.
allowed-tools: Bash(git log:*), Bash(git diff:*), Bash(git push:*), Bash(gh:*), Bash(source:*), Bash(nvm:*)
---

# Generate PR Title & Description

## Node version

Before any Node-dependent command (`git push` — which
triggers husky hooks — and `gh`), if `.nvmrc` exists,
load nvm and select the repo's `.nvmrc` version
otherwise rely on the version in `mise.toml`. Never
use the shell's default/system Node unless it's the
same as what is in `.nvmrc` or `mise.toml`. Prepend
each such command with:

```bash
source ~/.nvm/nvm.sh && nvm use 24
```

## Steps

1. Run the following to get commit history and diff stats vs the base branch (default: `main`):
```bash
git log --oneline origin/${BASE_BRANCH:-main}..HEAD
git diff origin/${BASE_BRANCH:-main}...HEAD --stat
```

If the user specifies a different base branch (e.g. `develop`, `staging`), substitute it for `main`.

2. Generate the following for a github pull-request that you can use in step 3:
---

```
<title>
```
```markdown
## Summary

<!-- 1-20 sentence high-level description of what this PR does and why, breaking it into paragraphs when appropriate. -->

## Changes

<!-- Bulleted list of the meaningful changes, grouped by area if helpful -->

---

## Rules

- **Title**: Conventional Commits format (`feat:`, `fix:`, `chore:`, `refactor:`, etc.), ≤ 72 characters, imperative mood, no trailing period with a gitmoji that signals the change type (e.g. feat: ✨, test: ✅, fix: 🐛, refactor: ♻️, docs: 📝, chore: 🔧, perf: ⚡, style: 🎨).
- **Summary**: Plain language. Explain the *what* and *why*, not the *how*.
- **Changes**: Group related changes. Skip trivial noise (formatting, lock file bumps) unless they're the entire point of the PR.
- Do **not** include a "Co-authored-by" line or any AI attribution.
- Output only the markdown block above — no preamble, no explanation.
```

3. Push and open the PR using the repo's nvm Node (the `git push` fires husky hooks that need it):
```bash
source ~/.nvm/nvm.sh && nvm use && git push origin <branch-name>
```
Then use `gh` to push the title, summary, and changes.
