---
name: frontend-development
description: Builds production-quality frontend code (React/Next.js/TypeScript, also applicable to Vue/Svelte) covering project structure, component architecture, state management, data fetching, forms, routing, styling, performance (Core Web Vitals), and SEO. Use for any task involving web UI implementation, components, pages, hooks, client-side state, API integration, responsive layouts, or frontend performance and bundle issues.
---

# Frontend Development

Default stack unless the project says otherwise: **TypeScript (strict), React + Next.js (App Router) or Vite, Tailwind CSS, TanStack Query, React Hook Form + Zod.** Detect and follow the existing stack/conventions first.

## Project structure (feature-based)
```
src/
├── app/ or pages/          # routes only: thin, compose features
├── features/<feature>/     # components, hooks, api, types, tests for one domain
├── components/ui/          # generic, reusable, design-system primitives
├── lib/                    # api client, utils, constants, config
├── hooks/                  # shared hooks
├── styles/                 # tokens, globals
└── types/
```
Colocate by feature, not by file type. A feature should not import from another feature's internals (use its public `index.ts`).

## Component rules
- Small, single-purpose, typed props (`interface Props`), no `any`. Prefer composition over prop drilling and over boolean-prop explosions.
- **Separate** presentational components from data/logic (custom hooks hold logic).
- Controlled inputs; derive state instead of duplicating it; keys are stable ids (never array index for dynamic lists).
- `useEffect` is for synchronizing with external systems only, not for deriving data or handling events.
- Accessible by default (see `accessibility-wcag`); apply tokens from `ui-design-system`.

## State management (choose the lowest level that works)
1. **Server state** (API data): TanStack Query / SWR / RSC fetching. Handles caching, dedupe, retries, invalidation. Do NOT copy it into Redux.
2. **URL state** (filters, pagination, tabs): search params, so views are shareable.
3. **Local UI state:** `useState`/`useReducer`.
4. **Shared client state** (theme, cart, auth user): Context for rarely changing, Zustand/Redux Toolkit for frequently updated or complex.
5. **Form state:** React Hook Form + schema validation (Zod), shared schema with backend when possible.

## Data fetching & API integration
- One typed API client (`lib/api.ts`) handling base URL, auth header, error normalization, timeouts. Generate types from OpenAPI where available.
- Always render **loading, empty, error, and success** states. Use skeletons over spinners for layout stability.
- Optimistic updates for low-risk mutations with rollback; invalidate related queries after mutation.
- Debounce search; cancel stale requests; paginate/infinite-scroll large lists; virtualize very long lists.
- Never trust the client: validation is duplicated on the server.

## Styling
Tailwind or CSS Modules with design tokens; mobile-first; no inline magic numbers; avoid global CSS leakage; use `clsx`/`cva` for variants. Support dark mode and reduced motion.

## Performance (target Core Web Vitals: LCP < 2.5s, INP < 200ms, CLS < 0.1)
- Ship less JS: code-split routes, `dynamic()`/lazy-load heavy components, audit bundle (`next build` analyzer / `vite-bundle-visualizer`), prefer tree-shakeable libs.
- Images: `next/image` or `<img>` with width/height, modern formats (AVIF/WebP), `loading="lazy"` below fold, responsive `srcset`; preload the LCP image.
- Fonts: `font-display: swap`, self-host, subset, preload critical font.
- Prefer Server Components / SSR / SSG / ISR where content allows; hydrate only what is interactive.
- Memoize (`useMemo`, `useCallback`, `React.memo`) only after profiling; fix re-render causes first.
- Cache aggressively (HTTP cache headers, CDN), avoid layout thrash, avoid long main-thread tasks.

## SEO & metadata
Semantic HTML, unique `<title>` and meta description per page, canonical URLs, Open Graph/Twitter tags, `sitemap.xml`, `robots.txt`, structured data (JSON-LD) when relevant, SSR/SSG for indexable pages.

## Security (frontend)
Never put secrets in client bundles (only public `NEXT_PUBLIC_*`/`VITE_*` vars). Avoid `dangerouslySetInnerHTML` (sanitize with DOMPurify if unavoidable). Store session in httpOnly, Secure, SameSite cookies rather than localStorage. Validate/encode any user content.

## Tooling & quality gates
ESLint + Prettier, `tsc --noEmit`, Husky/lint-staged pre-commit, Vitest/Jest + React Testing Library, Playwright for E2E (see `testing-strategy`), Storybook for shared components, environment config through `.env` with validated schema (e.g. `zod` env parser).

## Done checklist
- [ ] Responsive 320px -> desktop; all four data states handled
- [ ] Keyboard accessible, no axe violations
- [ ] No console errors/warnings; types strict
- [ ] Lighthouse perf/a11y/SEO >= 90 on key pages
- [ ] Tests for logic and critical flows
