# TypeScript

Rules for any TypeScript code. `REACT.md` and `NEXTJS.md` build on this file.

**Defaults, not mandates:** the libraries named in this file, `REACT.md`, and `NEXTJS.md` are the defaults for a new
project. In an existing project, what `package.json` already installs decides, at the major version it installs —
follow that version's documented API.

## Compiler

- **Strict mode:** `"strict": true` in `tsconfig.json`; add `noUncheckedIndexedAccess` in a new project.
- **`unknown` instead of `any`:** a value of unknown shape is typed `unknown` and narrowed with a Zod schema or a type
  guard before use.
- **Narrow instead of asserting:** reach a type through control flow, `satisfies`, or a schema. `as const` is the one
  routine assertion; any other `as`, a non-null `!`, or a `@ts-expect-error` carries a comment saying why it is safe.

## Types

- **Explicit over clever:** prefer the longer, obvious form — named intermediate values and spelled-out conditions —
  to a dense one-liner.
- **Every parameter is typed.** An object parameter gets a named `interface`, declared beside the function that takes
  it.
- **Explicit return types on every named function:** hooks, utilities, repositories, services, and Server Actions.
  Inline callbacks are inferred, and React components are the one named exception (see `REACT.md`).
- **Leave out what the initializer already states:** `const retries = 3`, not `const retries: number = 3`
  (`no-inferrable-types`), and likewise for type arguments — `useState('')`, not `useState<string>('')`. Annotate only
  when the initializer says less than the truth: `useState<User | null>(null)`.
- **`interface` for object shapes, `type` for unions, intersections, and mapped types.**
- **Discriminated unions for variants:** give each case a literal tag, `switch` on it, and end with a `never` check so
  a new case fails to compile until it is handled.
- **Schema-first types:** where a Zod schema exists, derive the type with `z.infer` instead of writing it twice. When
  the schema transforms or coerces, `z.input` is what goes in and `z.output` is what comes out.

## Naming and modules

- **Case:** `camelCase` for functions, variables, and utilities; `PascalCase` for types and components.
- **Named exports.** A default export appears only where a framework requires one (see `NEXTJS.md`).

## Validation

- **Zod at every boundary:** user input, request bodies, URL parameters, environment variables, `JSON.parse` output,
  and third-party API responses are parsed by a schema before any other code reads them.
- **`safeParse`, then branch on `success`.** Turn the failure into field messages with the installed Zod version's
  formatter (`z.flattenError` in Zod 4).
- **One schema per shape, in its own module,** imported by every side that needs it — the form and the server both
  validate with the same schema.
- **Environment variables are parsed once,** in one module that exports the typed result; the rest of the code imports
  that module instead of reading `process.env`.

## Errors

- **Expected failures are return values.** Validation failures, missing records, conflicts, and denied permissions come
  back as a `Result`, so the caller must handle them and the compiler narrows `data` and `error`:

  ```typescript
  export type Result<T> =
    | { success: true; data: T }
    | { success: false; error: string; fieldErrors?: Record<string, string[]> };
  ```

  `error` is the message for the user; `fieldErrors` carries per-field validation messages back to a form.

- **`try`/`catch` belongs where the failure can be translated:** around I/O in a repository, service, Server Action, or
  route handler. There, return a failed `Result`, or rethrow with `{ cause: error }` and what was being attempted.
- **A caught error is `unknown`:** narrow it with `instanceof` before reading its fields.
- **Unexpected errors propagate to the outermost boundary** of the request or process — the framework's error
  boundary, a Server Action's final `catch`, the process handler — which logs them once and answers with a safe
  failure.
- **Every promise is awaited or returned.** One deliberately left running is marked `void` with a comment.

## Documentation

- **JSDoc on a module's public interface, and on any internal function whose logic is complex:** its purpose, the
  failures it returns or throws, and its side effects. The types already state the inputs and outputs.

## Data access

For code that talks to a database. Prisma is the default ORM, with MongoDB as the default database.

- **Repository pattern:** every Prisma call lives in a repository module (`user.repository.ts`), one per model or
  aggregate. Nothing outside a repository imports the Prisma client.
- **Business rules live apart from data access:** a repository only reads and writes. Rules go in a service that calls
  repositories; a caller with no rules to apply calls the repository directly.
- **Inject the client:** a repository receives its Prisma client as a parameter (`createUserRepository(prisma)`), so a
  test passes an in-memory fake.
- **Repositories return domain types** declared by the application, selecting only the fields the caller needs.
- **One Prisma client per process,** created in a single module.
- **MongoDB through Prisma:**
  - Prisma's MongoDB support changes sharply between majors — schema format, query API, and transactions all differ,
    and some majors have no MongoDB connector at all. Read the installed major's MongoDB guide before writing a
    schema, a query, or a transaction.
  - Validate that an incoming id is a well-formed ObjectId at the boundary, and treat a malformed one as invalid
    input.
  - MongoDB enforces no schema, so changing the Prisma schema leaves existing documents as they were. Plan the backfill
    as part of the change.
  - Multi-document transactions need a replica set.

## Linting

- **ESLint 9 or later, flat config** (`eslint.config.*`), with `typescript-eslint`, `eslint-plugin-import`, and
  `eslint-plugin-perfectionist`. `REACT.md` and `NEXTJS.md` say which plugins their projects add.
- **One rule sorts imports:** `import/order` owns import order and auto-fixes it. Perfectionist sorts everything else
  (object keys, union members, JSX props) with its own `sort-imports` rule off, so two sorters never fight.
- **A disabled rule carries its reason** on the same line as the disable comment.

## Testing

- **Vitest.**
- **Tests sit beside the source** as `<name>.test.ts`, or in a `__tests__` folder — whichever the project already uses.
