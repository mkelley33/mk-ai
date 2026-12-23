---
name: mk-dependabot
description: Fixes all Dependabot alerts about vulnerabilities by updating the flagged packages and libraries to non-vulnerable versions on a `chore/fix-dependabot-vulnerabilities` branch off the latest main, then opens a pull request.
disable-model-invocation: true
allowed-tools: Bash(git checkout main) Bash(git pull) Bash(git checkout chore/fix-dependabot-vulnerabilities) Bash(git checkout -b chore/fix-dependabot-vulnerabilities) Bash(git merge main) Bash(git log:*) Bash(git diff:*) Bash(git push -u origin chore/fix-dependabot-vulnerabilities) Bash(git push origin chore/fix-dependabot-vulnerabilities)
---

# Fix Dependabot vulnerabilities

1. Check out main and pull the latest changes. If the branch `chore/fix-dependabot-vulnerabilities` does not exist, create it off main. If it exists, update it by merging main and resolving any conflicts.
2. Update each dependency that Dependabot flagged to its latest non-vulnerable version. Change only the code needed to remediate each reported vulnerability.
3. Run the linter, formatter, type checker, and tests, and update the end-to-end tests as needed. Then run `/mk-pr`.
