# React

Rules for React code. Builds on `TYPESCRIPT.md` — read it first. `NEXTJS.md` builds on this file.

## Components

- **Function components,** named in `PascalCase`.
- **Props are an interface, destructured in the signature:**

  ```tsx
  interface UserCardProps {
    user: User;
    onSelect: (userId: string) => void;
  }

  export function UserCard({ user, onSelect }: UserCardProps) {
  ```

- **Components leave their return type to inference.** TypeScript reads it from the JSX; `: ReactElement` or
  `: JSX.Element` is noise.
- **UI primitives live in `/components/ui`:** buttons, inputs, dialogs — presentational, reusable, and free of data
  fetching and business rules. Feature components live with their feature and compose the primitives. Imports point
  one way: features import `ui`, and `ui` imports no feature.
- **Compose with `children`** before adding a prop that only configures what a component renders inside itself.
- **List keys come from the data's identity,** such as a record id.

## State

Place each piece of state on the first rung that fits:

1. **Derived:** compute it during render from props or other state.
2. **Local:** `useState` or `useReducer` in the component that uses it.
3. **Lifted:** in the nearest common parent of the components that share it.
4. **URL:** search params for anything a link or a reload should preserve — filters, tabs, pagination.
5. **Server data:** owned by the framework's data layer or a fetching library, and read from there.
6. **Global client store:** only for client state that many distant components share.

For the global store, use the library the project already installs. In a new project, **Zustand** suits a small app
and **Redux Toolkit** a large, complex one; ask which when the size is unclear.

## Effects

- **An Effect synchronizes with something outside React:** a subscription, a timer, a browser API, a third-party
  widget. Derived values are computed during render, and responses to user actions go in event handlers.
- **Every subscribing Effect returns its cleanup.**
- **Dependency arrays are complete.** When `react/exhaustive-deps` complains, restructure the code — move the
  value inside the Effect or outside the component — until the rule passes.

## Forms

React Hook Form holds form state and Zod validates it:

1. Define the Zod schema in its own module and infer the form's type from it.
2. Pass the schema to `useForm` through `zodResolver`.
3. Submit to a Server Action (see `NEXTJS.md`) or an API call.
4. Show each field's error beside its field — the resolver's and any `fieldErrors` the server returns — tied to
   the input with `aria-invalid` and `aria-describedby`.
5. While submitting, disable the submit control and show progress.
6. Report the outcome: a success message or navigation, or the failure's message with the entered values kept.

## Async UI

- **Every asynchronous operation renders four states:** pending, failed, empty, and loaded.
- **Size a loading placeholder like the content it stands in for,** so the page holds still when the data arrives.

## Styling and UI libraries

- **Tailwind CSS utilities in the markup,** using the theme's tokens. Reach for an arbitrary value (`w-[37px]`) only
  when no token fits.
- **Write class names out whole.** Tailwind finds classes by scanning source text, so a name assembled at runtime
  (`` `bg-${color}-500` ``) is never generated. Map each variant to a complete class string and merge conditionals
  with the project's `cn` or `clsx` helper.
- **Component library:** use the one the project installs — **shadcn/ui**, **Radix UI**, or **MUI**. In a new project,
  ask which before generating component code.

## Accessibility

- **Semantic HTML first:** `button` for actions, `a` for navigation, `label` for every form control, headings in
  order, landmarks for page regions. Add ARIA only where no native element carries the meaning.
- **Everything interactive works from the keyboard,** in a sensible tab order, with a visible focus indicator.
- **Every image has `alt` text** — empty for decoration.
- **A `jsx-a11y` finding is fixed in the markup.**

## Performance

- **Fix structure first:** keep state close to where it is used and pass JSX as `children`, which removes most
  re-renders before any memoization.
- **With React Compiler enabled, write plain code** and let the compiler memoize. Hand-written `useMemo`, `useCallback`,
  and `React.memo` are an escape hatch for precise control, such as keeping an Effect dependency stable. Leave
  existing manual memoization in place unless tests cover its removal.
- **Without the compiler, memoize for a reason you can name:** a render the profiler shows is slow, or a value whose
  identity a memoized child or a Hook dependency relies on.
- **Lazy-load heavy components the first paint does not need** — charts, editors, maps, modals — with `lazy` and
  `Suspense`.
- **Virtualize long lists.**
- **Name an optimization you see and did not make,** with the measurement that would justify it.

## Linting

- **Enable Oxlint's built-in `react` and `jsx-a11y` plugins.** `react` carries the Hooks rules too.
- **Turn `react/rules-of-hooks` on by name:** it sits in the pedantic category, which is off by default.

## Testing

- **Test components through what a user perceives:** render with React Testing Library, find elements by role, label,
  or text, and drive them with `user-event`.
