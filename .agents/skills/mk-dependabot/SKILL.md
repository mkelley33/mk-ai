---
name: mk-dependabot
description: Fixes all Dependabot alerts about vulnerabilities by updating the flagged packages/libraries to non-vulnerable versions on a `chore/fix-dependabot-vulnerabilities` branch off the latest main, then opens a pull request.
disable-model-invocation: true
allowed-tools: Bash(git checkout main) Bash(git pull) Bash(git checkout chore/fix-dependabot-vulnerabilities) Bash(git checkout -b chore/fix-dependabot-vulnerabilities) Bash(git merge main) Bash(git log:*) Bash(git diff:*) Bash(git push -u origin chore/fix-dependabot-vulnerabilities) Bash(git push origin chore/fix-dependabot-vulnerabilities)
---

# Fix Dependabot vulnerabilities

1. Checkout main, pull latest. Create branch `chore/fix-dependabot-vulnerabilities` off main if absent; else update the existing branch by merging main and resolving conflicts.
2. Update dependencies flagged by Dependabot to latest non-vulnerable versions; make only the codebase changes needed to remediate each reported vulnerability.
3. Lint, format, typecheck, run tests, update e2e tests as needed, then run `/mk-pr`.
