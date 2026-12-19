## Round 3

### Round 2 commitments: what was delivered

At Round 2 we committed to three improvements: (1) accounts and private workspaces, (2) a client clarification loop through a shareable link, (3) request versioning and scope-change detection. Status:

| Commitment | Status |
|---|---|
| 1. Accounts and private workspaces | Delivered, with changes: accounts are optional (guest mode); per-user daily limits were **not** done |
| 2. Client clarification loop through a shareable link | Delivered; answers merge automatically |
| 3. Request versioning and scope-change detection | Delivered in a different form: follow-up replies are compared with a locked version 1; full second versions and a "removed" list are **not** supported |

The Engineering Handoff Pack below was not one of the three commitments; it is additional work.

### Commitment 1: Accounts and private workspaces (optional accounts, guest mode, private ownership)
- **What:** Users can create an account (username, email, name, date of birth, password) or continue with Google or GitHub. Signed-in users keep their brief history across devices. Every analysis has an owner: `user:<id>` for signed-in users, or an unguessable key held in the browser (`X-Owner-Key`) for guests. History lists only the owner's briefs, and every `/api/analyses/{id}/...` route returns 404 for anyone else. Guests can still use the product without signing in; their briefs are deleted from the server after 24 hours without changes, and briefs made in the current tab move into the account at sign-in. OAuth uses a signed `state` plus a one-time nonce and never auto-links to an existing password account (password sign-up does not verify email). Passwords are salted scrypt hashes; sessions are signed bearer tokens valid for 7 days.
- **Judge demo account:** `POST /api/auth/demo` signs in a shared `demo` user (created on first use). `DEMO_ENABLED=false` turns it off and `DEMO_PASSWORD` sets the typed password. The username `demo` and email `demo@briefready.app` cannot be registered normally.
- **Why:** History needs an owner that survives clearing the browser, without a login wall in front of first-time users.
- **Not delivered:** per-user daily limits. Rate limits are still per IP and the daily AI cap is shared.
- **Files:** backend `app/api/auth_routes.py`, `app/api/owner.py`, `app/core/guards.py`, `app/main.py`, `tests/test_auth.py`; frontend `auth.ts`, `token.ts`, `ownerKey.ts`, `components/AuthMenu.tsx`, `api.ts`, `main.tsx`.
- **Configuration:** `AUTH_SECRET`, `FRONTEND_URL`, `BACKEND_URL`, the `GOOGLE_*` and `GITHUB_*` pairs, and `DEMO_ENABLED` / `DEMO_PASSWORD`. A provider button appears only when both its values are set. The provider list loads when the page loads and retries, so the buttons appear after a cold start.
- **Compatibility:** the `users` table and the `owner_hash` column are created automatically on startup. Analyses saved before owner keys existed still open by id but no longer appear in History.

### Commitment 2: Client clarification loop through a shareable link (Client Review and Sign-off Portal)
- **What:** **Share client link** creates a non-guessable, revocable URL (`/share/{token}`) that needs no signup. The client sees only a clean brief, the explicit out-of-scope and deferred list, and the ticked questions in plain English; audit warnings, AI diagnostics and developer notes are never sent (the public response model is an allow-list). The client answers and presses **Submit answers and confirm scope**. The answers go through the reply engine as the next client reply, each stored against its question with its quote verified, and resolved items show a **Client-confirmed** badge. Each link takes one submission.
- **Reliability (late Round 3):** typed answers are saved before the optional AI step, which has a 20-second limit. If the AI service is busy, the answers are kept exactly as typed with a note that extras may have been missed, and the link is marked submitted only once the answers are stored. The client page shows errors next to the Send button and keeps what was typed. The developer's Questions tab checks for new replies every 15 seconds and shows a **View replies** shortcut.
- **Why:** It removes the email back-and-forth and keeps internal reasoning private.
- **Files:** backend `app/api/share_routes.py`, `app/pipeline/reply_pipeline.py`, `app/api/routes.py`, `app/models.py` (`analysis_shares`), `app/schemas.py`, `tests/test_share_portal.py`; frontend `components/ClientPortal.tsx`, `components/SharePanel.tsx`, `components/QuestionsTab.tsx`, `shareApi.ts`, `api.ts`.
- **Compatibility:** the `analysis_shares` table is created automatically on startup.

### Commitment 3: Request versioning and scope-change detection (Client Reply v2 with Scope Diff)
- **What:** Inside an existing analysis, the **Replies** tab accepts the client's follow-up message. Version 1 stays a locked baseline (original text and v1 findings are never modified; a pre-reply snapshot is served at `GET /api/analyses/{id}/baseline`). A model call proposes which open questions the reply answers and quotes the sentence, and code verifies every quote is a verbatim span of the reply (`reply_engine.py`, `reply_pipeline.py`). Only verified quotes resolve a question, and the resolution stores the client's own words. A **Scope Diff Summary** reports new requirements, changed values (budget or timeline with different numbers), questions answered or partly answered, and new contradictions, each beside the earlier quote. New confirmed items in scope-growth dimensions are flagged **Possible scope growth**. A changed value becomes a conflict to resolve before estimating. Up to 5 replies per analysis.
- **Why:** After sending the questions, every freelancer asks "the client replied, now what?". The diff gives quote-backed proof of scope creep before agreeing to extra work.
- **Difference from the plan:** the plan compared two full versions of a request; the product compares a follow-up reply with version 1. Pasting a full second version and a separate "removed" list are not supported.
- **Files:** backend `app/core/reply_engine.py`, `app/pipeline/reply_pipeline.py`, `app/models.py` (`analysis_replies`), `app/api/routes.py`, `app/schemas.py`, `app/pipeline/prompts.py`, `app/providers/mock_provider.py`, `tests/test_client_reply.py`; frontend `components/RepliesTab.tsx`, `utils/replyDiff.ts`, `AuditTab.tsx` (version badges), `OriginalTextPane.tsx` (v1 locked), `utils/highlights.ts`.
- **Compatibility:** all new fields have defaults, so earlier analyses load unchanged; the new table is created automatically.

### Additional work: Engineering Handoff Pack (not one of the three commitments)
- **What:** A **Handoff** tab turns verified scope into engineering work with no model calls. (1) **User stories** in Given/When/Then, built only from confirmed and client-confirmed items; budget and timeline constraints are listed separately. (2) **Blocked discovery spikes** list exactly the open items. (3) **Estimate builder:** the developer enters hours, a rate and optional low and high ranges; the app shows a **Confirmed base quote** and an **At-risk buffer** and never suggests a price or hour figure. (4) **Architecture advisor:** a rule table maps the client's own words (login, payments, admin, stored records, notifications) to implied components and two options with trade-offs, labelled as suggestions. Export as Markdown or Jira-style CSV (cells starting with `=`, `+`, `-` or `@` are neutralised).
- **Why:** Teams go from verified scope to ready and blocked tasks and a quote that shows its own risk.
- **Files:** backend `app/core/handoff.py`, `app/api/handoff_routes.py`, `app/models.py` (`estimate`), `tests/test_handoff.py`; frontend `components/HandoffTab.tsx`.
- **Compatibility:** the `estimate` column is added automatically; nothing is stored until the developer saves an estimate.

### Readable errors and reliability
- Provider failures (busy, rate limit, key or setup problem, timeout, unreadable AI output, connection failure) now map to one plain sentence; technical detail goes to the server log (`providers/base.py`, `providers/gemini_provider.py`).
- The frontend rewrites server and network failures into plain language, for example "We can't reach the server right now" instead of "Failed to fetch" (`api.ts`).
- Fixed a stale test so it matches the friendly error message (`tests/test_provider_retry.py`).

### Frontend polish
- **Welcome page and tour:** first-time visitors see a short introduction with an animated example, remembered per browser; the **?** button reopens it. The welcome page has a light/dark switch, a "where it helps most" section, an FAQ, a closing call to action and a footer.
- **Dark mode:** neutral graphite palette defined as CSS variables, plus dark styles for panels, tags, coverage chips, the answer box, the export dialog and the message preview that were unreadable before.
- **Questions tab:** the email button became a menu with Gmail, Outlook on the web and the default mail app, beside Copy and WhatsApp.
- **Header:** request tools sit under the title, account and utility buttons are right-aligned, and a home icon returns to the welcome page.
- **Readiness card:** the next-step button is a solid, tone-matched button (red, amber or green).
- **Phone layout:** no sideways scrolling on a 360 px screen, 16 px form text so iOS does not zoom, and diagram blocks can be dragged by touch.
- **File import:** `.txt`, `.md`, `.csv`, `.log` and `.docx` are accepted.

### Testing
- Added backend API journey tests (`tests/test_e2e_journey.py`) covering paste, analyse, resolve, defer, delete, reply, share, handoff, estimate, export and accounts, plus bad-input and repeated-action cases.
- Added Playwright browser tests in `e2e/` (7 files) that run the real frontend and backend together with the mock AI; see `e2e/TESTING.md`. Run everything with `python e2e/run_all.py`.
- Added frontend tests for the reply diff, the Replies tab rendering, guidance and welcome logic.
- Updated the browser tests after the final UI changes (second welcome-page call to action, Email menu, answers-received bar, Home button replacing the help-menu entry).