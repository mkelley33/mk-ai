# Resolution patterns

These are detailed examples for each conflict type. The examples use TypeScript, React, Next.js, and Prisma, and the approach is the same in any language. **In every case, present the numbered options to the user and apply only their choice.** The combined version shown below is what Option 1 should produce for an additive conflict. The last two sections hold the regeneration commands for generated files and the special scenarios.

---

## Import conflicts

Import conflicts are almost always additive. The recommended Option 1 is to combine both sides.

```ts
<<<<<<< HEAD
import { useState, useEffect } from "react";
import { fetchUser } from "@/lib/api";
=======
import { useState, useMemo } from "react";
import { logEvent } from "@/lib/analytics";
>>>>>>> feature
```

Combined:

```ts
import { useEffect, useMemo, useState } from "react";

import { fetchUser } from "@/lib/api";
import { logEvent } from "@/lib/analytics";
```

Follow these steps. Collect all imports. Remove duplicates by merging named imports from the same module. Group the imports as builtins, then external, then `@/` internal. Apply the project's sort rule, `eslint-plugin-import` or `simple-import-sort`, if one is configured.

Present three options. Option 1, the recommended one, is to combine both. Option 2 is to keep current only. Option 3 is to keep incoming only.

---

## Test conflicts

The recommended Option 1 is to keep all cases and merge the fixtures.

```ts
<<<<<<< HEAD
it("returns the user when found", async () => { ... });
=======
it("throws when the user is missing", async () => { ... });
>>>>>>> feature
```

To combine, keep both `it` blocks and merge the shared `beforeEach` and fixtures once. If two tests share a name but assert different behavior, rename them to tell them apart, as in `returns user when found` and `throws when user missing`.

Present three options. Option 1, the recommended one, is to keep all tests. Option 2 is to keep the current suite. Option 3 is to keep the incoming suite.

---

## Configuration file conflicts

Keys are additive. A conflicting value is a real decision, so always show current and incoming.

```jsonc
// tsconfig.json
<<<<<<< HEAD
"target": "ES2021",
"strict": true,
=======
"target": "ES2022",
"moduleResolution": "Bundler",
>>>>>>> feature
```

The keys are combined, and the user chooses the value of `target`:

```jsonc
"target": "ES2022",          // Option chosen: incoming
"strict": true,
"moduleResolution": "Bundler"
```

For each conflicting key, present three options. Option 1 is the current value. Option 2 is the incoming value. Option 3 is a value the user specifies. Check `.env*`, `next.config.js`, `.eslintrc`, and CI configs for values specific to one environment, and do not assume the newer value is safer.

---

## Code logic conflicts

Never combine code logic automatically. Show the intent of each side, then offer options.

```ts
<<<<<<< HEAD
const price = item.basePrice * (1 + item.taxRate);
=======
const price = item.basePrice + item.taxAmount;
>>>>>>> feature
```

If the two sides are orthogonal, meaning they touch different concerns, offer an option to combine both. If they compute the same thing differently, no combination is safe. Offer to keep current, keep incoming, or parameterize, and ask for context if the requirement is unclear. Read the commit messages or pull request descriptions to inform the options:

```bash
git log --oneline -5 HEAD -- src/lib/pricing.ts
git log --oneline -5 MERGE_HEAD -- src/lib/pricing.ts
```

---

## Struct, type, and interface conflicts

Fields are additive. A conflicting field type is a decision.

```ts
<<<<<<< HEAD
interface User { id: string; createdAt: Date; }
=======
interface User { id: number; lastLogin: Date; }
>>>>>>> feature
```

The fields are combined, and the user chooses the type of `id`:

```ts
interface User {
  id: string;        // Option chosen: current
  createdAt: Date;
  lastLogin: Date;
}
```

In Prisma's `schema.prisma`, the same applies to model fields. Then run `npx prisma generate`, and create a migration if the schema changed. After resolving, fix type errors and update call sites and tests.

Present three options. Option 1, the recommended one, keeps all fields and uses the current type for conflicts. Option 2 keeps all fields and uses the incoming type. Option 3 lets the user choose for each field.

---

## Documentation conflicts

Documentation conflicts are usually additive. Option 1 is to combine all sections, remove repeated headings, and keep a single changelog ordering.

---

## Generated files

Regenerate a generated file from source with the command for it. The commands for this stack come first:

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

---

## Special scenarios

**Binary.** A binary file cannot be merged. Offer current or incoming: `git checkout --ours <path>` or `--theirs`.

**Mass rename or refactor against edits.** Offer two options. One accepts the structural rename and then reapplies the edits from the `handle-deleted-modified.sh` backups. The other keeps the edits in place. Let the user choose.

**Submodules.** Run `git submodule status` and offer the candidate commits. Then run `cd <sub> && git checkout <commit> && cd - && git add <sub>`.

**Both-added (AA).** Two files have the same name and different content. Offer to merge them if they have the same purpose, or to rename one if their purposes differ.

**Whitespace-only.** Offer `git merge -Xignore-space-change <branch>`.

**Persistent markers.** Run `git grep -n "<<<<<<< HEAD"`. Markers can be inside strings and comments, or be encoding artifacts.
