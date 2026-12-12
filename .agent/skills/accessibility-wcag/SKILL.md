---
name: accessibility-wcag
description: Ensures web interfaces meet WCAG 2.2 AA: semantic HTML, keyboard navigation, focus management, ARIA, color contrast, screen reader support, accessible forms and media. Use for any UI work, and always when building forms, modals, menus, tables, custom widgets, or when the user mentions accessibility, a11y, WCAG, screen readers, ADA, or compliance.
---

# Accessibility (WCAG 2.2 AA)

Build accessibility in from the start; retrofitting costs far more. Principles: **POUR** (Perceivable, Operable, Understandable, Robust).

## Rules
1. **Semantic HTML first.** `<button>` for actions, `<a href>` for navigation, `<nav> <main> <header> <footer> <section> <article>`, one `<h1>`, headings in order, lists for lists, `<table>` with `<th scope>` for data. ARIA is a last resort ("no ARIA is better than bad ARIA").
2. **Keyboard:** everything operable by keyboard; logical tab order (DOM order); visible `:focus-visible` outline (>= 3:1 contrast); no keyboard traps; "Skip to content" link; Esc closes overlays; arrow keys in composite widgets (tabs, menus, listbox).
3. **Names and labels:** every control has an accessible name. Inputs have a visible `<label for>`; icon buttons get `aria-label`; images get meaningful `alt` (empty `alt=""` for decorative).
4. **Color & contrast:** 4.5:1 normal text, 3:1 large text and UI parts; no color-only meaning; support 200% zoom and 320px reflow without horizontal scroll; respect `prefers-reduced-motion` and `prefers-color-scheme`.
5. **Targets:** minimum 24x24 CSS px (WCAG 2.2), aim for 44x44 on touch.
6. **Forms:** associate errors with fields (`aria-describedby`, `aria-invalid`), announce errors (`role="alert"` or focus the error summary), do not rely on placeholder, support autofill (`autocomplete`), do not block paste, avoid time limits or allow extension.
7. **Dynamic content:** use `aria-live="polite"` for status updates (toasts, async results); move focus to new content on route change; manage loading states with `aria-busy`.
8. **Modals/dialogs:** use `<dialog>` or a vetted primitive: focus moves in, is trapped, returns to the trigger on close, background inert, labelled via `aria-labelledby`.
9. **Media:** captions for video, transcripts for audio, no autoplay with sound, pause controls for motion over 5s.
10. **Language & title:** `<html lang>`, unique descriptive `<title>` per page.

## Accessible custom widgets: use known patterns
Follow the WAI-ARIA Authoring Practices for tabs, accordion, combobox, menu, dialog, tooltip. Prefer Radix UI / React Aria / Headless UI over hand-rolling.

## Testing workflow
- Automated (catches ~30-40%): eslint-plugin-jsx-a11y, axe-core/`jest-axe`/`@axe-core/playwright`, Lighthouse in CI.
- Manual: tab through the whole flow with keyboard only; zoom to 200%; test with a screen reader (NVDA/JAWS on Windows, VoiceOver on macOS/iOS, TalkBack on Android); test high-contrast and reduced-motion.
- Include a11y acceptance criteria in user stories.

## Quick PR checklist
- [ ] Can I complete the task with keyboard only?
- [ ] Is focus always visible and logically ordered?
- [ ] Do all inputs, buttons, links, and images have accessible names?
- [ ] Contrast passes; info not conveyed by color alone?
- [ ] Errors and status changes announced?
- [ ] axe reports zero violations?
