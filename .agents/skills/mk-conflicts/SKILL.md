---
name: mk-conflicts
description: Use immediately when the user mentions Git merge/rebase conflicts to resolve. Do not resolve conflicts directly — invoke this skill first. It runs a plan-first workflow and, for every conflict, presents the user with numbered options and lets them choose which side wins rather than silently merging. Handles imports, tests, lock/generated files (regeneration), config, structs, and deleted-modified files. Examples target TypeScript/React/Next.js/Prisma but apply to any stack.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-conflicts
---

# Git Conflict Resolution

Resolve Git merge conflicts by surfacing both sides clearly and letting the user decide. Plan first, get approval, then execute. **Never silently keep both sides** — present numbered options for every conflict and apply nothing until the user picks.

## Core Principles

1. **Plan before executing** — produce a resolution plan and get approval before changing anything.
2. **Ask, don't assume** — for every conflict, present numbered options and let the user choose the winner. "Combine both" is one option (and the recommended one for purely additive conflicts), never the silent default.
3. **Regenerate, don't hand-merge** — never manually merge generated files; regenerate from source.
4. **Back up deleted-modified files** — before resolving DU/UD/DD conflicts.
5. **Validate** — run the checks and the test suite after resolving.
6. **One-line explanations** — for each resolution, state the strategy in a single line. Keep all prose terse.
7. **Track decisions** — remember the user's choices within the session and apply the same reasoning to similar conflicts (and say so).

## Workflow

### Step 1 — Assess

```bash
git status
```

Categorize every conflicted file and note, per file: type/purpose, conflict nature (content, deletion, type change), scope, and whether it's generated or hand-written.

Conflict categories: regular (both modified), deleted-modified (DU/UD/DD/UA/AU), generated (lock files, Prisma client, codegen output, build artifacts), tests, imports/config, binary.

### Step 2 — Plan

Build the plan before touching any file. Use the format in `references/sample-plan.md`. It must contain: a conflict summary count by category, a per-file strategy block (type, proposed options, risk), an execution order, every decision that needs the user, and the validation steps.

**Present the plan and wait for approval.** List every conflict that needs a decision in the "Decisions Needed" section — the user resolves these as part of approving the plan.

Execution order:

1. Deleted-modified files (backups first)
2. Generated files (regenerate from source)
3. Additive merges (imports, tests, docs) — still confirmed via options
4. Substantive merges (code logic, config, structs)
5. Validation (markers, compile, test)

### Step 3 — Handle deleted-modified files

Only after approval. For DU/UD/DD/UA/AU:

```bash
scripts/handle-deleted-modified.sh
```

It backs up modified content with timestamps, finds likely relocation targets, writes a per-file analysis report, and clears the deletion state. Review the backups/reports to know where the changes belong.

### Step 4 — Execute

Follow the plan's order. **For every conflict, present numbered options and apply the user's choice — do not merge silently.**

#### How to present a conflict

1. Show both sides labeled (HEAD / current vs. incoming).
2. List numbered options with what each does.
3. For additive conflicts (imports, tests, new fields), make **Option 1 = "Combine both"** and mark it recommended — but still require the user to pick.
4. Apply the choice, give the one-line explanation, and reuse that reasoning for similar later conflicts.

Example:

```
Conflict in src/lib/pricing.ts — both branches changed calculatePrice():

<<<<<<< HEAD (current)
return item.basePrice * (1 + item.taxRate);
=======
return item.basePrice + item.taxAmount;
>>>>>>> feature (incoming)

Option 1: Keep current — multiply basePrice by taxRate
Option 2: Keep incoming — add taxAmount to basePrice
Option 3: Keep both behind a new parameter
Option 4: I'll give you more context

Reply 1–4 (or add context).
```

#### Per-type guidance

For detailed examples see `references/patterns.md`. Summary in the Quick Reference below. In all cases the resolution is chosen by the user from options; the notes below describe what the recommended/combine option should produce.

- **Imports/dependencies** — recommended option combines unique imports from both sides, dedupes, groups (std/external/internal), and follows the project's import-sort config.
- **Tests** — recommended option keeps all test cases from both sides and merges fixtures/setup; rename clashing test names that cover different behavior.
- **Config** (`tsconfig.json`, `.eslintrc`, `next.config.js`, `.env*`) — recommended option includes all keys; for a conflicting value, present current vs. incoming and let the user pick.
- **Code logic** — present each branch's intent. Offer: keep current, keep incoming, or combine if orthogonal. Never guess when behavior differs.
- **Structs/types/interfaces** — recommended option includes all fields; for a conflicting field type, present the options. Fix resulting type errors and update usages.
- **Docs** — recommended option combines all sections.

#### Generated files

Recognize a generated file by: produced by a tool/codegen, has a defining source, carries an auto-generated header, or is flagged generated in `.gitattributes`. Common cases: lock files, `@prisma/client` output, GraphQL codegen, compiled/bundled assets.

Don't hand-merge — pick either side, then regenerate:

```bash
git checkout --ours <file>   # or --theirs; doesn't matter
```

Regenerate from source (this stack first):

```bash
# Lock files
npm install                  # package-lock.json
pnpm install                 # pnpm-lock.yaml
yarn install                 # yarn.lock

# Codegen / build
npx prisma generate          # Prisma client
npm run codegen              # GraphQL / other codegen
npm run build                # bundled assets / .next

# Other ecosystems
cargo update                 # Cargo.lock
bundle install               # Gemfile.lock
poetry lock --no-update      # poetry.lock
protoc ...                   # protobuf
```

```bash
git add <file>
```

If unsure whether a file is generated, check its header or ask the user before regenerating vs. hand-merging.

### Step 5 — Validate markers

```bash
scripts/validate-conflicts.sh
```

Checks for leftover markers (`<<<<<<<`, `=======`, `>>>>>>>`), unmerged paths, deleted-modified state, and merge-state files.

### Step 6 — Compile and test

```bash
npm run typecheck && npm test     # or: tsc --noEmit; vitest; jest; cargo test; pytest
```

If tests fail: confirm each branch passes alone, then fix the interaction between the merged changes (not the individual changes). Re-run until green.

### Step 7 — Finalize

```bash
git diff --cached
git commit -m "Resolve merge conflicts: <key decisions>

- <phase summaries / chosen winners per file>

Co-Authored-By: Claude <noreply@anthropic.com>"
```

## Quick Reference

For every row, present the options to the user; apply only their choice.

| Conflict type    | Recommended (combine) option           | One-line explanation template                                                       |
| ---------------- | --------------------------------------- | ------------------------------------------------------------------------------------ |
| Imports          | Combine unique, dedupe, group           | "Combined unique imports from both branches, grouped by module"                      |
| Tests            | Keep all cases, merge fixtures          | "Kept all test cases from both branches; merged fixtures"                            |
| Generated files  | Regenerate from source                  | "Regenerated <file> from source to include both branches' changes"                   |
| Config           | All keys; pick value per conflict       | "Kept all keys; used <current/incoming> for <key>"                                   |
| Code logic       | Combine if orthogonal, else pick one    | "Combined (different concerns)" OR "Chose <current/incoming> approach for <reason>"  |
| Structs/types    | Include all fields; pick conflicting    | "Included all fields; used <type> for <field>"                                       |
| Docs             | Combine all sections                    | "Combined documentation from both branches"                                          |
| Deleted-modified | Reapply to new location                 | "Reapplied modifications after the file was moved/renamed"                           |
| Binary           | Pick one version                        | "Kept <current/incoming> version"                                                    |

## Special Scenarios

**Binary** — can't merge; offer current vs. incoming: `git checkout --ours <path>` / `--theirs`.

**Mass rename/refactor vs. edits** — offer: accept the structural rename then reapply edits (use `handle-deleted-modified.sh` backups), or keep the edits in place. Let the user choose.

**Submodules** — `git submodule status`; offer the candidate commits, then `cd <sub> && git checkout <commit> && cd - && git add <sub>`.

**Both-added (AA)** — same name, different content. Offer: merge if same purpose, or rename one if different purposes.

**Whitespace-only** — offer `git merge -Xignore-space-change <branch>`.

**Persistent markers** — `git grep -n "<<<<<<< HEAD"`; markers can hide in strings/comments or be encoding artifacts.

## References

- `references/patterns.md` — detailed per-type examples (stack-specific).
- `references/sample-plan.md` — full sample resolution plan.
- `scripts/handle-deleted-modified.sh`, `scripts/validate-conflicts.sh` — helpers.

> Paths are relative to this skill's directory. Adjust if your runner expects an absolute path (e.g. `.forge/skills/resolve-conflicts/...`).
