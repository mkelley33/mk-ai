# React

These rules apply to React code. They build on `TYPESCRIPT.md`, so read it first. `NEXTJS.md` builds on this file.

## Components

- **Write function components,** named in `PascalCase`.
- **Props are an interface, destructured in the signature:**

  ```tsx
  interface UserCardProps {
    user: User;
    onSelect: (userId: string) => void;
  }

  export function UserCard({ user, onSelect }: UserCardProps) {
  ```

- **Components leave their return type to inference.** TypeScript infers it from the JSX, so `: ReactElement` or
  `: JSX.Element` adds nothing.
- **UI primitives go in `/components/ui`.** Buttons, inputs, and dialogs are UI primitives. Each one is presentational
  and reusable, and contains no data fetching or business rules. A feature component is kept with its feature and
  composes the primitives. Imports point one way. Features import `ui`, and `ui` imports no feature.
- **Compose with `children`** before adding a prop that only configures what a component renders inside itself.
- **List keys come from the data's identity,** such as a record id.

## State

Place each piece of state at the first level in this list that fits:

1. **Derived.** Compute it during render from props or other state.
2. **Local.** Keep it in `useState` or `useReducer` in the component that uses it.
3. **Lifted.** Keep it in the nearest common parent of the components that share it.
4. **URL.** Use search params for anything a link or a reload should preserve, such as filters, tabs, and pagination.
5. **Server data.** The framework's data layer or a fetching library owns it, and components read it from there.
6. **Global client store.** Use it only for client state that many distant components share.

For the global client store, use the library the project already installs. In a new project, Zustand suits a small app
and Redux Toolkit suits a large, complex one. Ask which to use when the size is unclear.

## Effects

- **An Effect synchronizes with something outside React:** a subscription, a timer, a browser API, or a third-party
  widget. Compute derived values during render, and respond to user actions in event handlers.
- **Every subscribing Effect returns its cleanup.**
- **Dependency arrays are complete.** When `react/exhaustive-deps` reports a problem, restructure the code until the
  rule passes, by moving the value inside the Effect or outside the component.

## Forms

React Hook Form holds form state and Zod validates it:

1. Define the Zod schema in its own module and infer the form's type from it.
2. Pass the schema to `useForm` through `zodResolver`.
3. Submit to a Server Action, which `NEXTJS.md` describes, or to an API call.
4. Show each field's error beside its field, both the resolver's errors and any `fieldErrors` the server returns. Tie
   the error to the input with `aria-invalid` and `aria-describedby`.
5. While submitting, disable the submit control and show progress.
6. Report the outcome. On success, show a message or navigate. On failure, show the failure's message and keep the
   entered values.

## Async UI

- **Every asynchronous operation renders four states:** pending, failed, empty, and loaded.
- **Size a loading placeholder like the content it replaces,** so the layout does not shift when the data arrives.

## Styling and UI libraries

- **Write Tailwind CSS utilities in the markup,** using the theme's tokens. Use an arbitrary value such as `w-[37px]`
  only when no token fits.
- **Write class names out whole.** Tailwind finds classes by scanning source text, so it never generates a name
  assembled at runtime, such as `` `bg-${color}-500` ``. Map each variant to a complete class string and merge
  conditionals with the project's `cn` or `clsx` helper.
- **Component library.** Use the one the project installs: shadcn/ui, Radix UI, or MUI. In a new project, ask which to
  use before generating component code.

## Accessibility

- **Use semantic HTML first:** `button` for actions, `a` for navigation, `label` for every form control, headings in
  order, and landmarks for page regions. Add ARIA only where no native element conveys the meaning.
- **Everything interactive works from the keyboard,** in a logical tab order, with a visible focus indicator.
- **Every image has `alt` text,** which is empty for a decorative image.
- **Fix a `jsx-a11y` finding in the markup.**

## Performance

- **Fix structure first.** Keep state close to where it is used and pass JSX as `children`. That removes most re-renders
  before any memoization.
- **With React Compiler enabled, write plain code** and let the compiler memoize. Use hand-written `useMemo`,
  `useCallback`, and `React.memo` only where you need precise control, such as keeping an Effect dependency stable.
  Leave existing manual memoization in place unless tests cover its removal.
- **Without the compiler, memoize for a reason you can name:** a render the profiler shows is slow, or a value whose
  identity a memoized child or a Hook dependency relies on.
- **Lazy-load heavy components the first paint does not need,** such as charts, editors, maps, and modals, with `lazy`
  and `Suspense`.
- **Virtualize long lists.**
- **Name an optimization you see and did not make,** with the measurement that would justify it.

## Linting

- **Enable Oxlint's built-in `react` and `jsx-a11y` plugins.** The `react` plugin includes the Hooks rules.
- **Turn `react/rules-of-hooks` on by name.** It is in the pedantic category, which is off by default.

## Testing

- **Test components through what a user perceives.** Render with React Testing Library, find elements by role, label, or
  text, and interact with them through `user-event`.
