# Resolution Patterns

Detailed examples per conflict type. Examples use TypeScript/React/Next.js/Prisma; the approach is the same in any language. **In every case, present the numbered options to the user and apply only their choice.** The "combine" version shown below is what Option 1 should produce for additive conflicts.

---

## Import Conflicts

Almost always additive. Recommended Option 1 = combine.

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

Steps: collect all imports → dedupe (merge named imports from the same module) → group (builtins → external → `@/` internal) → apply the project's sort rule (`eslint-plugin-import` / `simple-import-sort` if configured).

Present: **Option 1 — combine both (recommended)**, Option 2 — keep current only, Option 3 — keep incoming only.

---

## Test Conflicts

Recommended Option 1 = keep all cases, merge fixtures.

```ts
<<<<<<< HEAD
it("returns the user when found", async () => { ... });
=======
it("throws when the user is missing", async () => { ... });
>>>>>>> feature
```

Combined: keep both `it` blocks; merge shared `beforeEach`/fixtures once. If two tests share a name but assert different behavior, rename to disambiguate (`returns user when found` / `throws when user missing`).

Present: **Option 1 — keep all tests (recommended)**, Option 2 — keep current suite, Option 3 — keep incoming suite.

---

## Configuration File Conflicts

Keys are additive; conflicting values are a real decision — always surface current vs. incoming.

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

Combined keys, value of `target` chosen by the user:

```jsonc
"target": "ES2022",          // Option chosen: incoming
"strict": true,
"moduleResolution": "Bundler"
```

Present per conflicting key: Option 1 — current value, Option 2 — incoming value, Option 3 — a value you specify. Watch `.env*`, `next.config.js`, `.eslintrc`, and CI configs for env-specific values (don't assume newer is safer).

---

## Code Logic Conflicts

Never auto-combine. Show intent, then offer.

```ts
<<<<<<< HEAD
const price = item.basePrice * (1 + item.taxRate);
=======
const price = item.basePrice + item.taxAmount;
>>>>>>> feature
```

If orthogonal (touching different concerns) → Option to combine both. If they compute the same thing differently → no safe combine; offer keep current / keep incoming / parameterize, and ask for context if the requirement is unclear. Pull commit messages or PR descriptions to inform the options:

```bash
git log --oneline -5 HEAD -- src/lib/pricing.ts
git log --oneline -5 MERGE_HEAD -- src/lib/pricing.ts
```

---

## Struct / Type / Interface Conflicts

Fields are additive; conflicting field types are a decision.

```ts
<<<<<<< HEAD
interface User { id: string; createdAt: Date; }
=======
interface User { id: number; lastLogin: Date; }
>>>>>>> feature
```

Combined, `id` type chosen by user:

```ts
interface User {
  id: string;        // Option chosen: current
  createdAt: Date;
  lastLogin: Date;
}
```

For Prisma `schema.prisma`, the same applies to model fields — then run `npx prisma generate` (and create a migration if the schema changed). After resolving, fix type errors and update call sites and tests.

Present: Option 1 — all fields, current type for conflicts (recommended); Option 2 — all fields, incoming type; Option 3 — per-field choice.

---

## Documentation Conflicts

Usually additive. Option 1 = combine all sections, dedupe repeated headings, keep a single changelog ordering.
