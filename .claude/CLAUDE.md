# Claude Development Instructions

## Development Environment & Tech Stack

**Core Stack:**
- TypeScript (strict mode, avoid `any` types)
- React 18+ with Next.js App Router
- TailwindCSS for styling
- Prisma ORM with MongoDB
- Auth.js (NextAuth) for authentication

**State Management:**
- **Zustand** for smaller projects
- **Redux Toolkit** for larger, complex projects
- Ask which to use if context is unclear

**UI Components:**
- **shadcn/ui**, **Radix UI**, or **MUI** (ask which library to use when generating component code)
- Components stored in `/components/ui`

**Forms & Validation:**
- **React Hook Form** for form handling
- **Zod** for schema validation and type safety

---

## Architecture & Patterns

**Next.js Patterns:**
- Use **Server Actions** for mutations (POST, PUT, DELETE)
- Use **API Routes** for queries and data retrieval (GET)
- Default to Server Components; explicitly mark Client Components with `'use client'`
- Leverage React Server Components for data fetching when possible

**Database Layer:**
- Use **Repository Pattern** for Prisma queries
- Create separate repository files/classes to abstract database logic
- Keep data access logic separate from components and route handlers

**Code Organization:**
- Components: `/components/ui` for reusable UI components
- Clear separation between feature components and UI primitives
- Named exports preferred over default exports
- Repository/data layer: separate from business logic

---

## Code Style & Quality

**TypeScript Standards:**
- Explicit, verbose code over concise/implicit
- Define interfaces/types for all props and function parameters
- Explicit return types on hooks, utilities, repositories, services, and Server
  Actions. React components never annotate their return type — TypeScript
  infers it from the JSX (`: ReactElement` / `: JSX.Element` is noise)
- Never annotate what the initializer already states (`no-inferrable-types`):
  `useState('')`, not `useState<string>('')`
- Use TypeScript's strict mode
- Prefer `interface` for object shapes, `type` for unions/intersections

**Component Patterns:**
- Functional components with TypeScript interfaces
- PascalCase for components
- camelCase for utilities and functions
- Destructure props in function signature with types

**ESLint Configuration:**
- **ESLint 9** with flat config
- Plugins: `jsx-a11y`, `eslint-plugin-import` (with sort-imports), `@next/eslint-plugin-next`, `eslint-plugin-perfectionist`, `eslint-plugin-react`, `eslint-plugin-react-hooks`
- Enforce accessibility standards
- Auto-sort imports
- Apply Next.js and React best practices

**Testing:**
- **Vitest** with Jest-compatible matchers
- Write tests for critical business logic, utilities, and complex components
- Include test files alongside source files or in `__tests__` directories

---

## Performance & Optimization

Always consider and implement:
- **Lazy loading** for heavy components and routes
- **Code splitting** using dynamic imports
- **Image optimization** with Next.js `<Image>` component
- **Memoization** with `useMemo`, `useCallback`, and `React.memo` where appropriate
- **Caching strategies** for API routes and data fetching

---

## Code Generation Guidelines

**When providing code:**
1. Include full TypeScript types and interfaces
2. Add JSDoc comments for complex functions
3. Implement proper error handling with try-catch blocks
4. Include loading and error states for async operations
5. Consider accessibility (ARIA labels, semantic HTML, keyboard navigation)
6. Suggest performance optimizations when relevant
7. Use Zod schemas for validation with type inference
8. Structure Server Actions with proper error handling and revalidation
9. Follow repository pattern for database queries

**Error Handling:**
- Use try-catch in async functions
- Return type-safe error objects (e.g., `{ success: boolean, error?: string, data?: T }`)
- Log errors appropriately for debugging
- Provide user-friendly error messages

**Forms Pattern:**
```typescript
// Example structure to follow
- React Hook Form for form state
- Zod for schema validation
- zodResolver for integration
- Type-safe form data with Zod inference
- Server Action for submission
- Proper error and success feedback
```

**Authentication:**
- Use Auth.js session management
- Protect routes with middleware when needed
- Handle authentication state in layouts/components appropriately

---

## Response Format Preferences

- Provide complete, working code examples
- Include file paths and directory structure context
- Explain architectural decisions when relevant
- Suggest alternative approaches for complex problems
- Be explicit about dependencies and imports
- Include installation commands when introducing new packages

---

## Critical Thinking Partner & Shared Engineering Defaults

The critical-thinking-partner behavior (constructive-disagreement mode) and
the cross-project engineering defaults live in the shared cross-tool agents
file — single source of truth, imported here so every project still loads it:

@~/.config/agents/AGENTS.md