# Changelog

All notable improvements made during the BriefReady build are documented below.

## Round 3

### Improvement 1: Client Reply (v2) with Scope Diff and Scope-Creep Detector
- **What:** Inside an existing analysis, the **Replies** tab accepts the client's follow-up message. Version 1 stays a locked baseline (original text and v1 findings are never modified; a pre-reply snapshot is stored and served at `GET /api/analyses/{id}/baseline`). The reply is analysed with the same evidence rules: a model call proposes which open questions it answers and quotes the sentence, and code verifies every quote is a verbatim span of the reply (`reply_engine.py`, `reply_pipeline.py`). Only verified quotes resolve a question, and the resolution stores the client's own words. A **Scope Diff Summary** reports new requirements added, values changed (budget/timeline with different numbers), questions answered or partly answered, and new contradictions, each side by side with the earlier quote; new confirmed items in scope-growth dimensions are flagged **Possible scope growth**.
- **Why:** After sending the questions, every freelancer asks "the client replied, now what?". The reply closes the discovery loop inside the app and gives quote-backed proof of scope creep before agreeing to extra work, without any email or WhatsApp integration.
- **Files:** backend `app/core/reply_engine.py`, `app/pipeline/reply_pipeline.py`, `app/models.py` (`analysis_replies`), `app/api/routes.py`, `app/schemas.py`, `app/pipeline/prompts.py`, `app/providers/mock_provider.py`, `tests/test_client_reply.py`; frontend `components/RepliesTab.tsx`, `utils/replyDiff.ts`, `AuditTab.tsx` (version badges), `OriginalTextPane.tsx` (v1 locked), `utils/highlights.ts` (version-aware).
- **Compatibility:** all new fields have defaults, so analyses saved before this change load unchanged; the new table is created automatically on startup.

### Improvement 2: Client Review and Sign-off Portal, Private by Default
- **What:** **Share client link** (workspace header) creates a non-guessable, revocable URL (`/share/{token}`) that needs no signup. The client sees only a clean brief, the explicit out-of-scope and deferred list, and the ticked questions in plain English; audit warnings, AI diagnostics and developer notes are never sent (the public response model is an allow-list). The client answers and presses **Submit answers and confirm scope**; the answers go through the Improvement 1 reply engine as the next client reply, each answer stored against the question it was typed under with its quote verified, and the resolved and confirmed items show a **Client-confirmed** badge. Every analysis is now owned by an unguessable key held in the browser, so History lists only your own briefs and every `/api/analyses/{id}/...` route returns 404 for anyone else.
- **Why:** It turns BriefReady into a two-sided workflow with no friction for the client and removes the email back-and-forth, while closing the gap that History was public.
- **Files:** backend `app/api/owner.py`, `app/api/share_routes.py`, `app/api/routes.py`, `app/pipeline/reply_pipeline.py`, `app/models.py`, `app/database.py`, `app/schemas.py`, `tests/test_share_portal.py`; frontend `components/ClientPortal.tsx`, `components/SharePanel.tsx`, `shareApi.ts`, `ownerKey.ts`, `api.ts`, `main.tsx`, `AuditTab.tsx`.
- **Compatibility:** the `owner_hash` column and `analysis_shares` table are added automatically on startup. Analyses saved before this change have no owner: they still open by their id but no longer appear in History.

### Optional Accounts: Password, Google and GitHub Sign-in with Guest Mode
- **What:** Users can create an account (username, email, name, date of birth, password) or continue with Google or GitHub. Signed-in users keep their brief history across devices. Guests can still create briefs without signing in: their briefs stay available in the open tab only and are deleted from the server after 24 hours without changes. Briefs a guest made in the current tab move into the account at sign-in. OAuth uses a signed `state` plus a one-time nonce, and a Google/GitHub sign-in never auto-links to an existing password account (password sign-up does not verify email).
- **Why:** History needs an owner that survives clearing the browser, without putting a login wall in front of first-time users.
- **Files:** backend `app/api/auth_routes.py`, `app/api/owner.py`, `app/core/guards.py`, `app/main.py`, `tests/test_auth.py`; frontend `auth.ts`, `token.ts`, `ownerKey.ts`, `components/AuthMenu.tsx`, `api.ts`, `main.tsx`.
- **Configuration:** `AUTH_SECRET`, `FRONTEND_URL`, `BACKEND_URL` and the `GOOGLE_*` / `GITHUB_*` client id and secret pairs (see `.env.example`). A provider button appears only when both of its values are set.
- **Compatibility:** the `users` table is created automatically. Briefs owned by a user are stored as `user:<id>`, so no further migration is needed.

### Improvement 3: Engineering Handoff Pack
- **What:** A **Handoff** tab turns verified scope into engineering work with no model calls. (1) **User stories** with Given/When/Then, built only from confirmed and client-confirmed items; budget and timeline constraints are listed separately. (2) **Blocked discovery spikes** list exactly the open (unclear, missing, conflicting) items. (3) **Estimate builder:** the developer enters hours, a rate and optional low/high ranges for open items; the app shows a **Confirmed base quote** and an **At-risk buffer** and never suggests a price or hour figure. (4) **Architecture advisor:** a rule table maps the client's own words (login, payments, admin, stored records, notifications) to the hidden components they imply and two options with trade-offs, labelled as suggestions. Export as Markdown or as a Jira-style CSV (cells that start with `=`, `+`, `-` or `@` are neutralised).
- **Why:** Teams go from a verified scope to ready and blocked tasks and a quote that shows its own risk, so junior developers do not underquote.
- **Files:** backend `app/core/handoff.py`, `app/api/handoff_routes.py`, `app/models.py` (`estimate`), `tests/test_handoff.py`; frontend `components/HandoffTab.tsx`.
- **Compatibility:** the `estimate` column is added automatically; nothing is stored until the developer saves an estimate.

### Frontend polish: phone layout and first-visit welcome page
- **Phone layout:** the workspace no longer stretches the page on small screens (Dev Diagram, project title, sample picker, checklist and share rows), form fields use 16px text so iOS does not zoom, and diagram blocks can be dragged by touch.
- **Welcome page:** first-time visitors see a short introduction with an animated example. It is remembered per browser and skipped for signed-in users, saved briefs and deep links; the **?** button in the header reopens it. Sign-in buttons show the Google and GitHub logos.

## Round 2: Three Named Improvements

### 1. Click-to-Highlight Evidence Trail (Bidirectional Quote Mapping)
- **What:** Backend computes exact character `(start, end)` offsets in the immutable original text after whitespace normalization (`quote_verifier.py`), and the frontend splits the original text into atomic non-overlapping segments that handle overlapping quotes (`highlights.ts`, `OriginalTextPane.tsx`). Clicking a finding card or quote chip scrolls and flashes the exact span on the left; clicking a highlight jumps to and focuses the linked finding on the right.
- **Why:** Developers reviewing long client emails or chat dumps should never have to hunt manually for where a constraint or contradiction appeared, nor rely on color alone (solid, dashed, and wavy underlines pair with text badges).

### 2. Client Question Composer (Client Message vs. Internal Modes)
- **What:** Groups open questions into `Critical (needed before quoting)`, `Important`, and `Optional`, lets the developer toggle inclusion and edit wording inline, and provides a live preview with two copy formats (`QuestionsTab.tsx`, `formatters.ts`): a fixed plain-English, jargon-free **Client message** template and an **Internal** format that retains verbatim quotes and dimension tags.
- **Why:** Sending a wall of technical jargon or unprioritized questions causes clients to delay or skip replies. Separating client-ready phrasing from internal audit context saves back-and-forth without introducing external integrations.

### 3. Resolve / Defer Workflow with Provenance Tracking
- **What:** Every non-confirmed finding exposes `Resolve with Client Answer` and `Defer / Out of Scope` actions without ever mutating the original AI `status` (`schemas.py`, `routes.py`, `AuditTab.tsx`). Resolved answers populate the Brief's `Developer-Confirmed Answers` and targeted sections (such as `Budget` or `Timeline`), replacing `"To be confirmed"` while tagging each Brief section with a provenance pill (`Quote-backed`, `Developer-confirmed`, `Edited by you`, or `To be confirmed`).
- **Why:** In real discovery, answers arrive incrementally over calls or follow-up messages. Tracking provenance ensures developers and clients always distinguish original client quotes from later developer-confirmed clarifications.

## Additional UX, Workflow & Deployment Polish

- **Saved Recent Briefs History Drawer (`GET /api/analyses`):** Reopen, search, and manage previously analyzed requests from any screen without requiring a login wall (`RecentBriefsDrawer.tsx`, `routes.py`).
- **Light / Dark Theme Toggle:** Switch seamlessly between Light and Dark mode (`tailwind.config.js`, `index.css`) without altering the existing layout or light color palette.
- **File Upload & Visual Pipeline Stepper (`POST /api/extract-text`):** Import `.txt`, `.md`, or `.docx` client requests, try one-click sample scenario chips, and track all 8 pipeline stages live with an elapsed timer (`PipelineStepper.tsx`, `file_extractor.py`).
- **Guided Open-Item Triage, Client Preview & Question Tracking:** Step through open issues sequentially in `AuditTab.tsx`, preview the Brief cleanly in `BriefTab.tsx`, track question statuses (`Not sent` / `Sent to client` / `Answered`) in `QuestionsTab.tsx`, confirm destructive deletes, and surface unapproved baseline items in exported PDF/DOCX Section 10 (`pdf_builder.py`).
- **CI, Containerization & Evaluation Benchmark:** Added `.github/workflows/ci.yml`, `backend/Dockerfile`, `.dockerignore`, and `backend/scripts/evaluate_dataset.py`.

## Evidence Engine V2, Ask-5-First & Free-Tier Reliability Integration

- **Evidence Engine V2 (`evidence_check.py`, `quote_verifier.py`, `AuditTab.tsx`, `StatusBadges.tsx`):** Tolerates curly/straight quotes, typographic apostrophes, dashes, ellipses, case differences, and chat/markdown markers while keeping exact original `(start, end)` offsets (`match: exact | folded`); flags unsupported numbers, dates, and strong wording (`evidence_strength: strong | review`, `evidence_flags`, `"Check wording"` badges), and preserves zero-verified claims as `missing` (`"Unverified: ..."`).
- **Ask-5-First Question Composer (`derived_signals.py`, `QuestionsTab.tsx`):** Deduplicates KB and missing-requirement questions, generates plain-English question wording, ranks by impact, preselects up to 5 new high-impact questions while preserving existing user edits/inclusions/statuses, and explains selection in a helper note.
- **Result Caching, Guards & Graceful Degradation (`result_cache.py`, `guards.py`, `gemini_provider.py`, `orchestrator.py`):** Added SHA-256 pipeline caching (`CACHE_TTL_DAYS`), per-IP rate limiting (`RATE_LIMIT_PER_10MIN`), daily capacity limits (`MAX_DAILY_ANALYSES`), stale-job recovery (`STALE_JOB_MINUTES`), old failed-row cleanup, `LLM_SECONDARY_MODEL` fallback, fail-fast `LLMQuotaError` handling, and reduced-quality `notices` banners.
- **Backend Warm-Up & Automatic Workspace Resume (`api.ts`, `App.tsx`):** Wakes sleeping hosts on load with a status banner and restores the active workspace from `#a=<id>` or `localStorage` (`briefready:lastAnalysisId`).
