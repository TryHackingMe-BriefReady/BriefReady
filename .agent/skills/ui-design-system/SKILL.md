---
name: ui-design-system
description: Creates and applies a consistent visual design system: design tokens (color, typography, spacing, radius, elevation, motion), layout grids, component specifications, dark mode, and visual hierarchy. Use whenever the user wants a UI designed, styled, themed, redesigned, polished, wants a landing page, dashboard, or component library, or asks about colors, fonts, spacing, layout, or "make it look better/professional".
---

# UI Design System

Design in **tokens -> primitives -> components -> patterns -> pages**. Never hard-code one-off values in components.

## 1. Design tokens
Define once (CSS variables / Tailwind theme / theme object):

**Spacing:** 4px base scale: 4, 8, 12, 16, 24, 32, 48, 64, 96.
**Type scale** (ratio ~1.2-1.25): 12, 14, 16 (body), 20, 24, 30, 36, 48. Body line-height 1.5, headings 1.1-1.3. Max line length 60-75 characters.
**Fonts:** at most 2 families (one for UI/body, optional one for display). System or variable fonts for performance; weights 400/500/600/700.
**Radius:** 4, 8, 12, 16, full. Pick one personality (sharp vs soft) and stay consistent.
**Elevation:** 3-4 shadow levels (sm/md/lg/xl); prefer subtle shadows plus borders.
**Motion:** 100-150ms micro-interactions, 200-300ms transitions, ease-out for entering, ease-in for exiting. Honor `prefers-reduced-motion`.
**Breakpoints:** 640, 768, 1024, 1280, 1536. Design mobile-first.

## 2. Color
- Build: **brand/primary** (50-900 scale), **neutral/gray** (50-950), **semantic** (success, warning, danger, info), each with hover/active/disabled states.
- Use 60-30-10: 60% neutrals, 30% secondary surfaces, 10% accent.
- **Contrast:** text >= 4.5:1 (large text >= 3:1), UI components and focus indicators >= 3:1. Never rely on color alone to convey meaning.
- Semantic naming in code (`--color-text-primary`, `--color-surface`, `--color-border`), not raw names (`--blue-500`) in components.
- **Dark mode:** define a second token set; do not simply invert. Use dark gray surfaces (not pure black), reduce saturation, raise elevation with lighter surfaces.

## 3. Layout & hierarchy
- Establish hierarchy through size, weight, contrast, and spacing (in that order), not decoration.
- 12-column grid, consistent gutters, max container widths (~1200-1280px for content).
- Proximity: related items closer than unrelated ones; use whitespace generously.
- Align to a grid; consistent left edges. Group with spacing before borders/boxes.
- F/Z reading patterns for content pages; place primary CTA above the fold.

## 4. Component specification
For each component document: anatomy, variants (size, emphasis), **all states** (default, hover, focus-visible, active, disabled, loading, error, selected), responsive behavior, accessibility (role, keyboard, ARIA), and usage do/don't.

Core set: Button, Input, Textarea, Select, Checkbox, Radio, Switch, Label/Help/Error text, Card, Modal/Dialog, Drawer, Dropdown/Menu, Tabs, Table, Pagination, Toast, Tooltip, Badge, Avatar, Skeleton, Spinner, Breadcrumb, Navbar, Sidebar, Empty state.

## 5. Common patterns
Dashboard (KPI cards, filters, charts, table), Auth screens, Settings, CRUD list/detail/form, Search with filters, Checkout, Onboarding wizard, Marketing landing (hero, social proof, features, pricing, FAQ, CTA).

## 6. Handoff to code
Prefer Tailwind CSS + a headless/accessible primitive library (Radix UI, shadcn/ui, Headless UI) or the team's existing library (MUI, Chakra, Ant). Map tokens into the Tailwind config or CSS variables. Use Storybook for component documentation when the project is large.

## Anti-patterns to avoid
Too many font sizes/colors, low-contrast gray text, inconsistent spacing, centered long paragraphs, tiny tap targets, placeholder-as-label, icon-only buttons without labels, heavy shadows/gradients, unstyled focus states, layout shift from images without dimensions.

## Self-review checklist
- [ ] Every value comes from a token
- [ ] Contrast verified; focus visible
- [ ] All states and breakpoints designed (320px up to desktop)
- [ ] Consistent spacing rhythm and alignment
- [ ] Real content used (not lorem ipsum) including long/short extremes
