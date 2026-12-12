---
name: mk-instructions
description: >
  Generates a comprehensive, runnable developer guide from the current session's branch
  changes — covering setup, reproduction, teardown, and architecture — written to
  docs/instructions/ as markdown plus Mermaid-derived PDFs. Invoke ONLY when the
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

Produce a thorough developer guide for the work on the current branch: how to set it up,
run/reproduce it, tear it down, and understand its architecture. Output is a markdown file
under `docs/instructions/` accompanied by PDF architecture diagrams rendered from Mermaid.

---

## Arguments

| # | Name | Required | Default | Example |
|---|------|----------|---------|---------|
| 1 | `baseBranch` | no | `main` | `develop`, `staging`, `release/2.4` |

If the user names a base branch, use it. Otherwise default to `main`. Do not prompt for it.

---

## Steps (follow in order)

1. **Resolve the base branch.** Use arg 1 if supplied, else `main`. Store as `BASE`.

2. **Gather the change set** against the base branch's merge-base (`...` for accurate
   branch-relative diffs):

```bash
   BASE="${1:-main}"
   git rev-parse --abbrev-ref HEAD                          # current branch name
   git log --oneline "origin/$BASE"...HEAD                  # commits on this branch
   git diff "origin/$BASE"...HEAD --stat                    # changed files + churn
   git diff "origin/$BASE"...HEAD --name-only               # file list for grouping
```

   If `origin/$BASE` does not exist, fall back to the local ref `$BASE` and note it.
   If the branch is even with base (no commits), tell the user there is nothing to document
   and stop.

3. **Read the changed files** to understand the actual constructs (components, hooks, server
   actions, routes, Prisma models, env vars, scripts). Group by area: data layer
   (Prisma/MongoDB schema + migrations), server actions / API routes, React components/hooks,
   config/env, infra/scripts, tests. Don't document from the diff stat alone — open the files.

4. **Write the guide** to `docs/instructions/<branch-or-feature-slug>.md` with the section
   structure below. Be thorough and concrete: real commands, real file paths, real env-var
   names pulled from the code — never placeholders like `<your value>` where an actual name
   exists in the repo.

5. **Generate Mermaid diagrams** for the wired-up architecture, then render each to PDF in
   the same `docs/instructions/` directory (see "Diagrams" below). Embed/link the PDFs from
   the markdown.

6. **Do not** add a "Co-authored-by" line, "Generated with Claude", or any AI attribution
   anywhere in the file, commit, or diagrams.

---

## Output document structure

Write `docs/instructions/<slug>.md` with these sections, in order:

1. **Title & summary** — feature name, branch, base branch, one-paragraph what-and-why.
2. **Change inventory** — table of changed files grouped by area, with a one-line purpose each.
3. **Prerequisites** — runtime versions (Node, pnpm), services (MongoDB Atlas, etc.),
   accounts/keys, and any global tooling, derived from the repo (`package.json`, lockfile,
   `.nvmrc`, CI config).
4. **Environment setup** — every new/changed env var (name, purpose, where it's read), and
   how to obtain values. Reference `.env.example` if present.
5. **Setup steps** — exact, ordered, copy-pasteable commands to get from clean checkout to a
   running state (`pnpm install`, prisma generate/db push, seed scripts, build).
6. **Run / reproduce** — how to start the app and exercise the feature; include the routes,
   UI entry points, or scripts that trigger the new code paths, and expected output.
7. **Verification** — how to confirm it works: tests to run (`pnpm test …`, Playwright
   shards), what passing looks like, key assertions.
8. **Teardown** — how to cleanly revert: stop services, drop/reset seeded data, remove env
   vars, delete generated artifacts.
9. **Architecture** — prose walkthrough of the constructs and data flow, with the embedded
   diagram PDFs.
10. **Troubleshooting** — likely failure modes surfaced by the diff and their fixes.

---

## Instructions to generate

Generate Mermaid source for the setup and requirements instructions for this feature, then render to PDF (not just inline fences).

- **Write out the instructions** to a PDF using Mermaid detailing what secrets, api keys, sign up, and other pertinent details to configuring the feature to work correctly with my deployed app. Include any commands I could run from the command line to set secrets, api keys, etc. Provide links to websites where I need to manually take action.

```bash
  pnpm dlx @mermaid-js/mermaid-cli -i docs/instructions/<name>.mmd \
    -o docs/instructions/<name>.pdf -b transparent
```

  If `mermaid-cli` / a headless-Chrome dependency is unavailable in the environment, render
  the `.mmd` to SVG first, then convert to PDF; if neither path works, write the `.mmd`
  files, embed the diagrams as fenced ```mermaid blocks in the markdown, and tell the user
  the PDF render step needs `@mermaid-js/mermaid-cli` locally.
- Keep each diagram focused (one concern per file). Reference them from the Architecture
  section with relative links.

---

## Conventions

- Match the project stack in commands and examples: Next.js App Router + TypeScript, pnpm,
  Prisma v6 + MongoDB, Tailwind v4, Vitest/Playwright, AWS s3, AWS cloudfront, AWS ec2, AWS lambda, and React
  or whatever the project stack is.
- Commands must be runnable as written for this repo — verify script names against
  `package.json` rather than assuming `npm`/`yarn`.
- Prefer dense, copy-ready command blocks over prose.
- No AI attribution in any output (file, commit, or diagram metadata).
- The created markdown file is deliverable — present the file paths; do not paste the full guide back into chat.
