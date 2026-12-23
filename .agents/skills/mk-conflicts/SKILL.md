---
name: mk-conflicts
description: Use immediately when the user mentions Git merge or rebase conflicts to resolve. Do not resolve conflicts directly. Invoke this skill first. It runs a plan-first workflow and, for every conflict, presents the user with numbered options and lets them choose which side wins instead of silently merging. Handles imports, tests, lock and generated files (by regeneration), config, structs, and deleted-modified files. The examples target TypeScript, React, Next.js, and Prisma but apply to any stack.
metadata:
  slash-command: /mk-conflicts
---

# Git conflict resolution

Resolve Git merge conflicts by showing both sides and letting the user decide. Plan first, get approval, then execute. **Never silently keep both sides.** Present numbered options for every conflict, and apply nothing until the user picks.

## Core principles

1. **Plan before executing.** Produce a resolution plan and get approval before changing anything.
2. **Ask, don't assume.** For every conflict, present numbered options and let the user choose the winner. "Combine both" is one option, and the recommended one for purely additive conflicts, but never the silent default.
3. **Regenerate, don't hand-merge.** Never merge generated files by hand. Regenerate them from source.
4. **Back up deleted-modified files** before resolving DU, UD, or DD conflicts.
5. **Validate.** Run the checks and the test suite after resolving.
6. **One-line explanations.** For each resolution, state the strategy in a single line. Keep all prose terse.
7. **Track decisions.** Remember the user's choices within the session, apply the same reasoning to similar conflicts, and say that you did.

## Workflow

### Step 1: Assess

```bash
git status
```

Categorize every conflicted file. For each file, note its type and purpose, the nature of the conflict (content, deletion, or type change), its scope, and whether it is generated or hand-written.

The conflict categories are regular (both modified), deleted-modified (DU, UD, DD, UA, AU), generated (lock files, Prisma client, codegen output, build artifacts), tests, imports and config, and binary.

### Step 2: Plan

Build the plan before touching any file. Use the format in `references/sample-plan.md`. The plan must contain a count of conflicts by category, a strategy block for each file (type, proposed options, risk), an execution order, every decision that needs the user, and the validation steps.

**Present the plan and wait for approval.** List every conflict that needs a decision in the "Decisions needed" section. The user resolves these as part of approving the plan.

Execution order:

1. Deleted-modified files (backups first)
2. Generated files (regenerate from source)
3. Additive merges (imports, tests, docs), still confirmed through options
4. Substantive merges (code logic, config, structs)
5. Validation (markers, compile, test)

### Step 3: Handle deleted-modified files

Do this step only after approval. For DU, UD, DD, UA, and AU conflicts, run:

```bash
scripts/handle-deleted-modified.sh
```

The script backs up modified content with timestamps, finds likely relocation targets, writes an analysis report for each file, and clears the deletion state. Review the backups and reports to learn where the changes belong.

### Step 4: Execute

Follow the plan's order. **For every conflict, present numbered options and apply the user's choice. Do not merge silently.**

#### How to present a conflict

1. Show both sides with labels: HEAD (current) and incoming.
2. List numbered options with what each does.
3. For additive conflicts (imports, tests, new fields), make **Option 1 "Combine both"** and mark it recommended, but still require the user to pick.
4. Apply the choice, give the one-line explanation, and reuse that reasoning for similar later conflicts.

Example:

```
Conflict in src/lib/pricing.ts. Both branches changed calculatePrice():

<<<<<<< HEAD (current)
return item.basePrice * (1 + item.taxRate);
=======
return item.basePrice + item.taxAmount;
>>>>>>> feature (incoming)

Option 1: Keep current, which multiplies basePrice by taxRate
Option 2: Keep incoming, which adds taxAmount to basePrice
Option 3: Keep both behind a new parameter
Option 4: I'll give you more context

Reply 1 to 4, or add context.
```

#### Per-type guidance

For detailed examples, see `references/patterns.md`. The Quick reference below summarizes them. In every case the user chooses the resolution from the options. The notes below describe what the recommended option, the one that combines both sides, should produce.

- **Imports and dependencies.** The recommended option combines the unique imports from both sides, removes duplicates, groups them (standard library, external, internal), and follows the project's import-sort config.
- **Tests.** The recommended option keeps all test cases from both sides and merges fixtures and setup. Rename clashing test names that cover different behavior.
- **Config** (`tsconfig.json`, `.eslintrc`, `next.config.js`, `.env*`). The recommended option includes all keys. For a conflicting value, present current and incoming and let the user pick.
- **Code logic.** Present each branch's intent. Offer to keep current, keep incoming, or combine if the changes are orthogonal. Never guess when behavior differs.
- **Structs, types, and interfaces.** The recommended option includes all fields. For a conflicting field type, present the options. Fix the resulting type errors and update usages.
- **Docs.** The recommended option combines all sections.

#### Generated files

A file is generated if a tool or codegen produces it, it has a defining source, it has an auto-generated header, or `.gitattributes` flags it as generated. Common cases are lock files, `@prisma/client` output, GraphQL codegen, and compiled or bundled assets.

Do not merge a generated file by hand. Pick either side, then regenerate:

```bash
git checkout --ours <file>   # or --theirs; doesn't matter
```

Regenerate from source. The commands for this stack come first:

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

If you are unsure whether a file is generated, check its header or ask the user before choosing between regenerating and merging by hand.

### Step 5: Validate markers

```bash
scripts/validate-conflicts.sh
```

The script checks for leftover markers (`<<<<<<<`, `=======`, `>>>>>>>`), unmerged paths, deleted-modified state, and merge-state files.

### Step 6: Compile and test

```bash
npm run typecheck && npm test     # or: tsc --noEmit; vitest; jest; cargo test; pytest
```

If tests fail, confirm that each branch passes alone. Then fix the interaction between the merged changes, not the individual changes. Re-run the tests until they pass.

### Step 7: Finalize

```bash
git diff --cached
git commit -m "Resolve merge conflicts: <key decisions>

- <phase summaries / chosen winners per file>"
```

## Quick reference

For every row, present the options to the user; apply only their choice.

| Conflict type    | Recommended (combine) option           | One-line explanation template                                                       |
| ---------------- | --------------------------------------- | ------------------------------------------------------------------------------------ |
| Imports          | Combine, remove duplicates, group       | "Combined unique imports from both branches, grouped by module"                      |
| Tests            | Keep all cases, merge fixtures          | "Kept all test cases from both branches; merged fixtures"                            |
| Generated files  | Regenerate from source                  | "Regenerated <file> from source to include both branches' changes"                   |
| Config           | All keys; pick value per conflict       | "Kept all keys; used <current/incoming> for <key>"                                   |
| Code logic       | Combine if orthogonal, else pick one    | "Combined (different concerns)" OR "Chose <current/incoming> approach for <reason>"  |
| Structs, types   | Include all fields; pick conflicting    | "Included all fields; used <type> for <field>"                                       |
| Docs             | Combine all sections                    | "Combined documentation from both branches"                                          |
| Deleted-modified | Reapply to new location                 | "Reapplied modifications after the file was moved or renamed"                        |
| Binary           | Pick one version                        | "Kept <current/incoming> version"                                                    |

## Special scenarios

**Binary.** A binary file cannot be merged. Offer current or incoming: `git checkout --ours <path>` or `--theirs`.

**Mass rename or refactor against edits.** Offer two options. One accepts the structural rename and then reapplies the edits from the `handle-deleted-modified.sh` backups. The other keeps the edits in place. Let the user choose.

**Submodules.** Run `git submodule status` and offer the candidate commits. Then run `cd <sub> && git checkout <commit> && cd - && git add <sub>`.

**Both-added (AA).** Two files have the same name and different content. Offer to merge them if they have the same purpose, or to rename one if their purposes differ.

**Whitespace-only.** Offer `git merge -Xignore-space-change <branch>`.

**Persistent markers.** Run `git grep -n "<<<<<<< HEAD"`. Markers can be inside strings and comments, or be encoding artifacts.

## References

- `references/patterns.md` has detailed examples for each conflict type, specific to this stack.
- `references/sample-plan.md` has a full sample resolution plan.
- `scripts/handle-deleted-modified.sh` and `scripts/validate-conflicts.sh` are the helper scripts.

> Paths are relative to this skill's directory. Adjust them if your runner expects an absolute path, such as `.forge/skills/resolve-conflicts/...`.
