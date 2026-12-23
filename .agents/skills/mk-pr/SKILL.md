---
name: mk-pr
description: Generate a pull request title and description from the current branch's commits.
allowed-tools: Bash(git log:*) Bash(git diff:*) Bash(git push:*) Bash(gh:*) Bash(source:*) Bash(nvm:*)
---

# Generate a pull request title and description

## Node version

Two commands here depend on Node: `git push`, which
triggers husky hooks, and `gh`. Before either one,
if `.nvmrc` exists, load nvm and select the repo's
`.nvmrc` version. Otherwise rely on the version in
`mise.toml`. Never use the shell's default or system
Node unless it is the same as the version in `.nvmrc`
or `mise.toml`. Prepend each such command with:

```bash
source ~/.nvm/nvm.sh && nvm use 24
```

## Steps

1. Run the following to get the commit history and diff stats against the base branch, which defaults to `main`:
```bash
git log --oneline origin/${BASE_BRANCH:-main}..HEAD
git diff origin/${BASE_BRANCH:-main}...HEAD --stat
```

If the user specifies a different base branch, such as `develop` or `staging`, substitute it for `main`.

2. Generate the following for a GitHub pull request, for use in step 3. Follow the Rules section below.

```
<title>
```
```markdown
## Summary

<!-- A high-level description, 1 to 20 sentences long, of what this pull request does and why. Break it into paragraphs when appropriate. -->

## Changes

<!-- Bulleted list of the meaningful changes, grouped by area if helpful -->
```

3. Push and open the pull request using the repo's nvm Node, which the husky hooks fired by `git push` need:
```bash
source ~/.nvm/nvm.sh && nvm use && git push origin <branch-name>
```
Then use `gh` to push the title, summary, and changes.

## Rules

These rules apply to what step 2 generates.

- **Title**: Use Conventional Commits format, such as `feat:`, `fix:`, `chore:`, or `refactor:`. Keep it to 72 characters or fewer, in the imperative mood, with no trailing period. Include the gitmoji that signals the change type, such as feat: ✨, test: ✅, fix: 🐛, refactor: ♻️, docs: 📝, chore: 🔧, perf: ⚡, style: 🎨.
- **Summary**: Use plain language. Explain what changed and why, not how.
- **Changes**: Group related changes. Skip trivial changes, such as formatting and lock file bumps, unless they are the entire point of the pull request.
- Do **not** include a "Co-authored-by" line or any AI attribution.
- Output only the title block and the markdown block, with no preamble and no explanation.
