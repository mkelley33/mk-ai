# Next.js

Rules for Next.js App Router code. Builds on `TYPESCRIPT.md` and `REACT.md` — read both first.

**Check the installed version.** Next.js renames and re-models between majors: caching, `middleware` becoming `proxy`,
request APIs turning async. Read the `next` version in `package.json` and confirm any version-specific API against
that version's documentation before writing it.

## Server and Client Components

- **Server Components by default.** Add `'use client'` only for state, Effects, event handlers, or browser APIs.
- **Place `'use client'` at the leaf:** on the smallest interactive component, with Server Components passed into it
  as `children`. Each boundary pulls its whole import graph into the browser bundle.
- **Props crossing from server to client are serializable,** and carry only the fields the client renders.
- **Server-only modules start with `import 'server-only'`:** repositories, services, the auth module, and the
  environment module.
- **A default export appears where a Next.js file convention requires one,** such as `page`, `layout`, `loading`,
  `error`, and `not-found`.
- **Only `NEXT_PUBLIC_` variables reach the browser,** so a secret never takes that prefix.

## Data flow

- **Reads start in Server Components:** an async Server Component calls the service or repository directly (the
  layers are in `TYPESCRIPT.md`).
- **Route Handlers serve `GET` queries to callers outside the server render:** Client Components that fetch, external
  clients, and webhooks. A Server Component calls the function behind a Route Handler instead of fetching its URL.
- **Server Actions perform mutations** — every create, update, and delete.
- **Start independent reads together** with `Promise.all`, and wrap a slow section in `<Suspense>` so the rest of the
  page streams first.

## Server Actions

A Server Action is a public HTTP endpoint: anyone can call it with any arguments. Each one does these in order:

1. **Authenticate and authorize** (see Authentication), and return a failed `Result` when the caller may not
   proceed. An action that is public by design, such as sign-in or a contact form, skips this step.
2. **Validate the input** with the Zod schema's `safeParse`, whatever the client already validated, and return the
   field messages as `fieldErrors`.
3. **Call the service or repository.**
4. **Revalidate** what the mutation changed (see Caching).
5. **Return `Promise<Result<T>>`** as its declared return type. Expected failures are returned with a message for the
   user. The action is the outermost boundary of its request, so one final `catch` logs an unexpected error with
   its context and returns a generic failure.

Call `redirect()` and `notFound()` outside any `try` block: both work by throwing, and a `catch` would swallow them.

## Caching

- **From Next.js 15, caching is opt-in:** a `fetch`, a database read, or a `GET` Route Handler is uncached until the
  code says otherwise. Next.js 14 and earlier cache `fetch` by default.
- **Use the model the project is on.** With Cache Components enabled (Next.js 16), that is `'use cache'` with
  `cacheTag` and `cacheLife`; before it, `fetch` cache options and tags.
- **Cache the read, not the caller:** put caching on the service or repository function, so a page and a Route
  Handler that share it share one cache entry.
- **After a mutation, pick the invalidation by what the user should see:**
  - `updateTag(tag)` (Next.js 16) — the user sees their own change at once. Server Actions only.
  - `revalidateTag(tag, profile)` (the profile argument is Next.js 16) — stale content is served while fresh data
    loads. Works in Route Handlers and webhooks.
  - `revalidatePath(path)` — one route changed and tagging is more than it needs.
- **Per-user data is cached per user or not at all:** a shared cache entry never holds one user's data.
- **Deduplicate a read used several times in one render** by wrapping it in React's `cache`.

## Authentication

Auth.js is the default, configured in one `auth.ts` that exports `auth`, `handlers`, `signIn`, and `signOut`.

- **Verify the session where protected data is read or changed:** each Server Action, Route Handler, and service
  that touches it reads the session first, through one shared helper built on `auth()`.
- **A layout check protects nothing on its own,** because layouts do not re-render on navigation. Check in the page or
  in the data layer beneath it.
- **`proxy.ts` (`middleware.ts` before Next.js 16) makes optimistic redirects only:** it reads the session cookie,
  makes no database call, and never stands as the only protection for a route.
- **Hiding a control is presentation, not authorization:** the server enforces every permission the UI implies.
- **Pass Client Components only the session fields they render.**

## Request APIs

- **`params`, `searchParams`, `cookies()`, `headers()`, and `draftMode()` are asynchronous** from Next.js 15: type
  them as promises and `await` them.

## Route states

- **Each route segment that loads data has its states as files:** `loading.tsx` or a `<Suspense>` fallback for
  pending, `error.tsx` for unexpected failures, and `not-found.tsx` with `notFound()` for a missing record.

## Performance

- **`next/image` for every image,** with dimensions or `fill` plus `sizes`.
- **`next/font` for fonts and `next/link` for internal navigation.**
- **`next/dynamic` is how a Next.js project lazy-loads a Client Component.** Routes and Server Components are
  already split, so reserve it for client code.

## Linting

- **`eslint-config-next` supplies the plugins:** its flat config, with the Core Web Vitals rules, registers
  `@next/eslint-plugin-next` together with the React, React Hooks, `jsx-a11y`, and import plugins. Add it to the
  flat config from `TYPESCRIPT.md` and configure those plugins' rules without registering any of them a second
  time, which flat config rejects.
