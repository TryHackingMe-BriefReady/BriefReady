# Changelog

All notable improvements made during the BriefReady build are documented below.

## Three Named Improvements

### 1. Click-to-Highlight Evidence Trail (Bidirectional Quote Mapping)
- **What:** Backend computes exact character `(start, end)` offsets in the immutable original text after whitespace normalization (`quote_verifier.py`), and the frontend splits the original text into atomic non-overlapping segments that handle overlapping quotes (`highlights.ts`, `OriginalTextPane.tsx`). Clicking a finding card or quote chip scrolls and flashes the exact span on the left; clicking a highlight jumps to and focuses the linked finding on the right.
- **Why:** Developers reviewing long client emails or chat dumps should never have to hunt manually for where a constraint or contradiction appeared, nor rely on color alone (solid, dashed, and wavy underlines pair with text badges).

### 2. Client Question Composer (Client Message vs. Internal Modes)
- **What:** Groups open questions into `Critical (needed before quoting)`, `Important`, and `Optional`, lets the developer toggle inclusion and edit wording inline, and provides a live preview with two copy formats (`QuestionsTab.tsx`, `formatters.ts`): a fixed plain-English, jargon-free **Client message** template and an **Internal** format that retains verbatim quotes and dimension tags.
- **Why:** Sending a wall of technical jargon or unprioritized questions causes clients to delay or skip replies. Separating client-ready phrasing from internal audit context saves back-and-forth without introducing external integrations.

### 3. Resolve / Defer Workflow with Provenance Tracking
- **What:** Every non-confirmed finding exposes `Resolve with Client Answer` and `Defer / Out of Scope` actions without ever mutating the original AI `status` (`schemas.py`, `routes.py`, `AuditTab.tsx`). Resolved answers populate the Brief's `Developer-Confirmed Answers` and targeted sections (such as `Budget` or `Timeline`), replacing `"To be confirmed"` while tagging each Brief section with a provenance pill (`Quote-backed`, `Developer-confirmed`, `Edited by you`, or `To be confirmed`).
- **Why:** In real discovery, answers arrive incrementally over calls or follow-up messages. Tracking provenance ensures developers and clients always distinguish original client quotes from later developer-confirmed clarifications.
