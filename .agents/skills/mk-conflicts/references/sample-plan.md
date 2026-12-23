# Sample merge resolution plan

Copy this format for Step 2. Every conflict that needs a human decision goes in **Decisions needed**. The user resolves those when they approve.

```markdown
## Merge resolution plan

### Conflict summary
- Total conflicted files: 5
- Deleted-modified: 1
- Generated: 1
- Regular: 3

### Resolution strategy by file

#### 1. package-lock.json
- Type: generated
- Options: regenerate via `npm install` (recommended) / keep current / keep incoming
- Risk: Low

#### 2. src/components/Cart.tsx
- Type: code logic
- Options: keep current discount logic / keep incoming discount logic / combine behind a flag
- Risk: High, because both branches change checkout totals
- Needs decision: yes

#### 3. src/lib/api.ts
- Type: imports
- Options: combine both (recommended) / current only / incoming only
- Risk: Low

#### 4. tsconfig.json
- Type: config
- Options: all keys; `target` = ES2021 (current) or ES2022 (incoming)
- Risk: Medium
- Needs decision: yes

#### 5. src/utils/format.ts (deleted on HEAD, modified on feature)
- Type: deleted-modified
- Options: reapply edits to its new location (src/lib/format.ts) / keep deleted / restore file
- Risk: Medium
- Needs decision: yes

### Execution order
1. Deleted-modified: src/utils/format.ts
2. Generated: package-lock.json
3. Additive: src/lib/api.ts
4. Substantive: tsconfig.json, src/components/Cart.tsx
5. Validation

### Decisions needed
- [ ] Cart.tsx: which discount logic wins (current / incoming / combine)?
- [ ] tsconfig.json: `target` ES2021 or ES2022?
- [ ] format.ts: reapply to src/lib/format.ts, keep deleted, or restore?

### Validation steps
- [ ] scripts/validate-conflicts.sh
- [ ] npm run typecheck
- [ ] npm test
- [ ] Manual check of checkout totals
```
