# Next.js

These rules apply to Next.js App Router code. They build on `TYPESCRIPT.md` and `REACT.md`, so read both first.

**Check the installed version.** Next.js renames and redesigns features between major versions. Examples are caching,
`middleware` becoming `proxy`, and request APIs becoming asynchronous. Read the `next` version in `package.json`, and
confirm any version-specific API against that version's documentation before writing it.

## Server and Client Components

- **Components are Server Components by default.** Add `'use client'` only for state, Effects, event handlers, or
  browser APIs.
- **Place `'use client'` on the smallest interactive component,** and pass Server Components into it as `children`.
  Each `'use client'` boundary adds everything its module imports to the browser bundle.
- **Props passed from server to client are serializable,** and hold only the fields the client renders.
- **Server-only modules start with `import 'server-only'`:** repositories, services, the auth module, and the
  environment module.
- **A default export appears where a Next.js file convention requires one,** such as `page`, `layout`, `loading`,
  `error`, and `not-found`.
- **Only `NEXT_PUBLIC_` variables reach the browser,** so never give a secret that prefix.

## Data flow

- **Reads start in Server Components.** An async Server Component calls the service or repository directly.
  `TYPESCRIPT.md` describes those layers.
- **Route Handlers serve `GET` queries to callers outside the server render:** Client Components that fetch, external
  clients, and webhooks. A Server Component calls the function that a Route Handler calls instead of fetching the
  Route Handler's URL.
- **Server Actions perform mutations,** which means every create, update, and delete.
- **Start independent reads together** with `Promise.all`, and wrap a slow section in `<Suspense>` so the rest of the
  page streams first.

## Server Actions

A Server Action is a public HTTP endpoint, so anyone can call it with any arguments. Each one does these steps in
order:

1. **Authenticate and authorize,** as the Authentication section describes, and return a failed `Result` when the
   caller may not proceed. An action that is public by design, such as sign-in or a contact form, skips this step.
2. **Validate the input** with the Zod schema's `safeParse`, whatever the client already validated, and return the
   field messages as `fieldErrors`.
3. **Call the service or repository.**
4. **Revalidate** what the mutation changed, as the Caching section describes.
5. **Return `Promise<Result<T>>`** as its declared return type. The action returns an expected failure with a message
   for the user. The action is the outermost boundary of its request, so one final `catch` logs an unexpected error
   with its context and returns a generic failure.

Call `redirect()` and `notFound()` outside any `try` block. Both work by throwing, and a `catch` would intercept the
throw.

## Caching

- **From Next.js 15, caching is opt-in.** A `fetch`, a database read, or a `GET` Route Handler is uncached until the
  code opts in. Next.js 14 and earlier cache `fetch` by default.
- **Use the caching model the project is on.** With Cache Components enabled, from Next.js 16, that model is
  `'use cache'` with `cacheTag` and `cacheLife`. Otherwise it is `fetch` cache options and tags.
- **Cache the read, not the caller.** Put caching on the service or repository function, so a page and a Route Handler
  that share the function share one cache entry.
- **After a mutation, pick the invalidation by what the user should see:**
  - `updateTag(tag)`, from Next.js 16, shows the user their own change at once. It works only in Server Actions.
  - `revalidateTag(tag, profile)` serves stale content while fresh data loads. Next.js 16 added the `profile`
    argument. `revalidateTag` works in Route Handlers and webhooks.
  - `revalidatePath(path)` fits when one route changed and tagging is more than the change needs.
- **Per-user data is cached per user or not at all.** A shared cache entry never holds one user's data.
- **Deduplicate a read used several times in one render** by wrapping it in React's `cache`.

## Authentication

Auth.js is the default, configured in one `auth.ts` that exports `auth`, `handlers`, `signIn`, and `signOut`.

- **Verify the session where protected data is read or changed.** Each Server Action, Route Handler, and service that
  reads or changes protected data reads the session first, through one shared helper built on `auth()`.
- **A layout check protects nothing on its own,** because layouts do not re-render on navigation. Check in the page or
  in the data layer beneath it.
- **`proxy.ts`, named `middleware.ts` before Next.js 16, makes optimistic redirects only.** It reads the session
  cookie, makes no database call, and is never the only protection for a route.
- **Hiding a control is presentation, not authorization.** The server enforces every permission the UI implies.
- **Pass Client Components only the session fields they render.**

## Request APIs

- **`params`, `searchParams`, `cookies()`, `headers()`, and `draftMode()` are asynchronous** from Next.js 15. Type
  them as promises and `await` them.

## Route states

- **Each route segment that loads data has its states as files:** `loading.tsx` or a `<Suspense>` fallback for
  pending, `error.tsx` for unexpected failures, and `not-found.tsx` with `notFound()` for a missing record.

## Performance

- **Use `next/image` for every image,** with dimensions, or with `fill` and `sizes`.
- **Use `next/font` for fonts and `next/link` for internal navigation.**
- **`next/dynamic` is how a Next.js project lazy-loads a Client Component.** Next.js already splits routes and Server
  Components, so use `next/dynamic` only for client code.

## Linting

- **Enable Oxlint's built-in `nextjs` plugin,** beside the `react` and `jsx-a11y` plugins from `REACT.md`.
