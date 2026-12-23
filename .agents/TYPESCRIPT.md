# TypeScript

These rules apply to any TypeScript code. `REACT.md` and `NEXTJS.md` build on this file.

**Defaults, not mandates.** The libraries named in this file, `REACT.md`, and `NEXTJS.md` are the defaults for a new
project. In an existing project, use what `package.json` already installs, at the major version it installs, and follow
that version's documented API.

## Compiler

- **Strict mode.** Set `"strict": true` in `tsconfig.json`, and add `noUncheckedIndexedAccess` in a new project.
- **Use `unknown` instead of `any`.** Type a value of unknown shape as `unknown` and narrow it with a Zod schema or a
  type guard before use.
- **Narrow instead of asserting.** Arrive at a type through control flow, `satisfies`, or a schema. `as const` is the
  one routine assertion. Any other `as`, a non-null `!`, or a `@ts-expect-error` has a comment saying why it is safe.

## Types

- **Explicit over clever.** Prefer the longer, obvious form, with named intermediate values and spelled-out conditions,
  to a dense one-liner.
- **Every parameter is typed.** An object parameter gets a named `interface`, declared beside the function that takes
  it.
- **Write an explicit return type on every named function:** hooks, utilities, repositories, services, and Server
  Actions. Inline callbacks are inferred. React components are the one named exception, which `REACT.md` explains.
- **Leave out what the initializer already states.** Write `const retries = 3`, not `const retries: number = 3`. That is
  the `no-inferrable-types` rule. The same holds for type arguments: write `useState('')`, not `useState<string>('')`.
  Annotate only when the initializer states less than the full type, as in `useState<User | null>(null)`.
- **Use `interface` for object shapes, and `type` for unions, intersections, and mapped types.**
- **Use a discriminated union for variants.** Give each case a literal tag, `switch` on it, and end with a `never` check
  so a new case fails to compile until it is handled.
- **Schema-first types.** Where a Zod schema exists, derive the type with `z.infer` instead of writing it twice. When
  the schema transforms or coerces, `z.input` is the type that goes in and `z.output` is the type that comes out.

## Naming and modules

- **Case.** Use `camelCase` for functions, variables, and utilities, and `PascalCase` for types and components.
- **Use named exports.** A default export appears only where a framework requires one, as `NEXTJS.md` describes.

## Validation

- **Zod validates at every boundary.** A schema parses user input, request bodies, URL parameters, environment
  variables, `JSON.parse` output, and third-party API responses before any other code reads them.
- **Call `safeParse`, then branch on `success`.** Turn the failure into field messages with the installed Zod version's
  formatter, which is `z.flattenError` in Zod 4.
- **Write one schema per shape, in its own module,** and import it on every side that needs it. The form and the server
  both validate with the same schema.
- **Parse environment variables once,** in one module that exports the typed result. The rest of the code imports that
  module instead of reading `process.env`.

## Errors

- **Expected failures are return values.** A function returns validation failures, missing records, conflicts, and
  denied permissions as a `Result`, so the caller must handle them and the compiler narrows `data` and `error`:

  ```typescript
  export type Result<T> =
    | { success: true; data: T }
    | { success: false; error: string; fieldErrors?: Record<string, string[]> };
  ```

  `error` is the message for the user, and `fieldErrors` holds the per-field validation messages for a form.

- **Put `try`/`catch` where the code can translate the failure.** That is around I/O in a repository, service, Server
  Action, or route handler. There, return a failed `Result`, or rethrow with `{ cause: error }` and a message saying
  what was being attempted.
- **A caught error is `unknown`.** Narrow it with `instanceof` before reading its fields.
- **Unexpected errors propagate to the outermost boundary** of the request or process. That boundary is the framework's
  error boundary, a Server Action's final `catch`, or the process handler. It logs the error once and responds with a
  safe failure.
- **Every promise is awaited or returned.** Mark a promise that is deliberately left running with `void` and a comment.

## Documentation

- **Write JSDoc on a module's public interface, and on any internal function whose logic is complex.** State its
  purpose, the failures it returns or throws, and its side effects. The types already state the inputs and outputs.

## Data access

These rules apply to code that queries a database. Prisma is the default ORM, and MongoDB is the default database.

- **Repository pattern.** Every Prisma call is in a repository module such as `user.repository.ts`, with one module per
  model or aggregate. Nothing outside a repository imports the Prisma client.
- **Business rules are separate from data access.** A repository only reads and writes. Business rules go in a service
  that calls repositories. A caller with no business rules to apply calls the repository directly.
- **Inject the client.** A repository receives its Prisma client as a parameter, as in `createUserRepository(prisma)`,
  so a test can pass an in-memory fake.
- **Repositories return domain types** declared by the application, selecting only the fields the caller needs.
- **One Prisma client per process,** created in a single module.
- **MongoDB through Prisma:**
  - Prisma's MongoDB support changes between major versions. The schema format, query API, and transactions all differ,
    and some major versions have no MongoDB connector. Read the installed major version's MongoDB guide before writing a
    schema, a query, or a transaction.
  - Validate that an incoming id is a well-formed ObjectId at the boundary, and treat a malformed one as invalid input.
  - MongoDB enforces no schema, so changing the Prisma schema leaves existing documents as they were. Plan the backfill
    as part of the change.
  - Multi-document transactions need a replica set.

## Linting and formatting

- **Oxlint lints the code, with eslint plugins.** `REACT.md` and `NEXTJS.md` say which plugins their projects add.
- **List every plugin when setting `plugins`.** The field replaces Oxlint's default set of `eslint`, `typescript`,
  `unicorn`, and `oxc` instead of adding to it.
- **Oxfmt formats the code and sorts its imports.** Set `sortImports` in `.oxfmtrc.json`, where it is off by default.
- **A disabled rule has its reason** on the same line as the disable comment.

## Testing

- **Vitest runs the tests.**
- **Tests go beside the source** as `<name>.test.ts`, or in a `__tests__` folder, whichever the project already uses.
