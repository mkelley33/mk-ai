---
name: mk-instructions
description: >
  Generates a comprehensive, runnable developer guide from the current session's branch
  changes. The guide covers setup, reproduction, teardown, and architecture, and is written
  to docs/instructions/ as markdown plus a setup PDF rendered from Mermaid, with architecture
  diagrams from /mk-diagrams. Invoke ONLY when the
  user explicitly asks to generate developer/setup/runbook instructions for work done on
  the current branch. Trigger on: "/mk-instructions", "make instructions for this
  feature", "write a setup runbook for these changes", "document how to set up and tear down
  this branch". Do NOT trigger for general "how do I document X" questions, README edits,
  or API-doc generation unrelated to the current branch's diff.
disable-model-invocation: true
allowed-tools: Bash(git log:*) Bash(git diff:*) Bash(git rev-parse:*) Bash(git merge-base:*)
metadata:
  invocation: explicit-only
  slash-command: /mk-instructions
  args: baseBranch
---

# mk-instructions

Produce a thorough developer guide for the work on the current branch. The guide says how to
set the work up, run or reproduce it, tear it down, and understand its architecture. The
output is a markdown file under `docs/instructions/`, with a setup PDF rendered from Mermaid
beside it and architecture diagrams from the `/mk-diagrams` skill.

---

## Arguments

| # | Name | Required | Default | Example |
|---|------|----------|---------|---------|
| 1 | `baseBranch` | no | `main` | `develop`, `staging`, `release/2.4` |

If the user names a base branch, use it. Otherwise default to `main`. Do not prompt for it.

---

## Steps (follow in order)

1. **Resolve the base branch.** Use argument 1 if it is supplied, and `main` otherwise.
   Store the result as `BASE`.

2. **Gather the change set** against the merge-base with the base branch. The `...` form
   gives diffs relative to the branch:

```bash
   BASE="${1:-main}"
   git rev-parse --abbrev-ref HEAD                          # current branch name
   git log --oneline "origin/$BASE"...HEAD                  # commits on this branch
   git diff "origin/$BASE"...HEAD --stat                    # changed files + churn
   git diff "origin/$BASE"...HEAD --name-only               # file list for grouping
```

   If `origin/$BASE` does not exist, fall back to the local ref `$BASE` and note it.
   If the branch has no commits beyond the base, tell the user there is nothing to document
   and stop.

3. **Read the changed files** to understand the constructs in them: components, hooks, server
   actions, routes, Prisma models, environment variables, and scripts. Group them by area:
   the data layer (Prisma or MongoDB schema and migrations), server actions and API routes,
   React components and hooks, configuration and environment, infrastructure and scripts,
   and tests. Do not document from the diff stat alone. Open the files.

4. **Write the guide** to `docs/instructions/<branch-or-feature-slug>.md` with the section
   structure below. Be thorough and concrete. Use real commands, real file paths, and real
   environment variable names taken from the code. Never write a placeholder such as
   `<your value>` where a real name exists in the repo.

5. **Generate the architecture diagrams** with the `/mk-diagrams` skill. It diagrams the
   system as a whole and writes the PDFs to `docs/architectural-diagrams/`. Pass it a prompt
   that names what this branch adds or changes, so that it covers that work as well. Embed
   or link the PDFs from the markdown.

6. **Generate the setup PDF** as "Instructions to generate" describes below.

7. **Do not** add a "Co-authored-by" line, "Generated with Claude", or any AI attribution
   anywhere in the file, commit, or diagrams.

---

## Output document structure

Write `docs/instructions/<slug>.md` with these sections, in order:

1. **Title and summary.** Give the feature name, the branch, the base branch, and one
   paragraph on what the work does and why.
2. **Change inventory.** Give a table of the changed files grouped by area, with a one-line
   purpose for each.
3. **Prerequisites.** List the runtime versions (Node, pnpm), the services (such as MongoDB
   Atlas), the accounts and keys, and any global tooling. Derive them from the repo:
   `package.json`, the lockfile, `.nvmrc`, and the CI config.
4. **Environment setup.** List every new or changed environment variable with its name, its
   purpose, and where the code reads it, and say how to obtain its value. Reference
   `.env.example` if present.
5. **Setup steps.** Give exact, ordered commands that can be copied and pasted, taking a
   clean checkout to a running state: `pnpm install`, Prisma generate or db push, seed
   scripts, and the build.
6. **Run or reproduce.** Say how to start the app and exercise the feature. Include the
   routes, UI entry points, or scripts that trigger the new code paths, and the expected
   output.
7. **Verification.** Say how to confirm that it works: the tests to run (`pnpm test …`,
   Playwright shards), what a passing run looks like, and the key assertions.
8. **Teardown.** Say how to revert cleanly: stop services, drop or reset seeded data, remove
   environment variables, and delete generated artifacts.
9. **Architecture.** Describe the constructs and the data flow in prose, with the embedded
   diagram PDFs.
10. **Troubleshooting.** List the likely failures that the diff suggests, with their fixes.

---

## Instructions to generate

Generate Mermaid source for the setup and requirements instructions for this feature, then render it to PDF, not only as inline fences.

- **Write out the instructions** to a PDF using Mermaid. Detail the secrets, API keys, sign-ups, and other details needed to configure the feature to work with my deployed app. Include any commands I could run from the command line to set secrets and API keys. Link to each website where I need to take action manually.

```bash
  pnpm dlx @mermaid-js/mermaid-cli -i docs/instructions/<name>.mmd \
    -o docs/instructions/<name>.pdf -b transparent
```

  If `mermaid-cli` or its headless Chrome dependency is unavailable in the environment,
  render the `.mmd` to SVG first, then convert the SVG to PDF. If neither works, write the
  `.mmd` files, embed the diagrams as fenced ```mermaid blocks in the markdown, and tell the
  user that the PDF render step needs `@mermaid-js/mermaid-cli` installed locally.
- Keep each `.mmd` file to one concern. Reference the architecture diagrams that
  `/mk-diagrams` wrote from the Architecture section with relative links.

---

## Conventions

- Match the project's stack in commands and examples. The default stack is Next.js App
  Router with TypeScript, pnpm, Prisma v6 with MongoDB, Tailwind v4, Vitest and Playwright,
  React, and AWS S3, CloudFront, EC2, and Lambda. If the project's stack differs, use the
  project's.
- Commands must run as written in this repo. Verify script names against `package.json`
  instead of assuming `npm` or `yarn`.
- Where either would do, write a dense command block that is ready to copy instead of prose.
- Put no AI attribution in any output: file, commit, or diagram metadata.
- The created markdown file is the deliverable. Present the file paths, and do not paste the full guide back into chat.
