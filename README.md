# BriefReady

BriefReady turns a pasted client project request (email, chat message or discovery notes) into an evidence-backed, editable draft project brief, deliverables checklist and prioritised client question list, while making sure assumptions are never presented as facts. Round 3 closes the loop: the client can answer through a private link, replies are checked against a locked baseline for scope changes, and verified scope becomes an engineering handoff.

**Team VorTex** · TKM College of Engineering, Kollam · TryHackingMe Hackathon · Round 3: The Finish

| | |
|---|---|
| Live product | https://brief-ready-lyart.vercel.app |
| Backend health check | https://briefready-7zyw.onrender.com/api/health |
| Source code | https://github.com/TryHackingMe-BriefReady/BriefReady |

> The backend runs on a free tier and sleeps after about 15 minutes without traffic. The first request can take up to a minute; the app shows a waking-up message.

---

## For judges: try it in two minutes

1. Open the live product. On the sign-in dialog press **Use the demo account (for judges)**, or continue as a guest with no sign-in.
   - Typed login, if you prefer: username `demo`, password `BriefReady-Demo-2026` (the deployment may override this with `DEMO_PASSWORD`; the one-click button always works).
   - The demo account is shared, so you may see other reviewers' briefs. Please do not enter confidential text.
2. Pick a sample request and press **Analyse**.
3. In **Audit**, click a finding to see its exact quote highlighted in the original text. Open **Brief** to see "To be confirmed" on unresolved fields.
4. In **Questions**, create a client link. Open it in a private window, answer and submit. Back in the workspace the answers appear as **Client-confirmed**.
5. In **Replies**, paste a follow-up that changes the budget or adds a feature, and read the Scope Diff beside the locked version 1.
6. In **Handoff**, see the stories and blocked spikes, enter an example estimate, and export Markdown or CSV.

---

## What changed in Round 3

At Round 2 we named three improvements. This table says what happened to each. The full detail is in `CHANGELOG.md`.

| Round 2 commitment | Round 3 status | Notes |
|---|---|---|
| **1. Accounts and private workspaces** | Delivered, with changes | Password, Google and GitHub sign-in; every analysis has an owner; History lists only the owner's briefs; a one-click judge demo account. Accounts are **optional** (guest mode, guest briefs deleted after 24 hours). **Per-user daily limits were not done**; limits are still per IP. |
| **2. Client clarification loop through a shareable link** | Delivered | Unguessable, revocable `/share/{token}` link with no signup; client-safe view; answers return as verified, Client-confirmed evidence. Answers merge automatically. One submission per link. |
| **3. Request versioning and scope-change detection** | Delivered in a different form | Version 1 is a locked baseline; a client follow-up reply is analysed against it and produces a Scope Diff. **Pasting a full second version, and a separate list of removed items, are not supported.** |
| *(not promised)* Engineering Handoff Pack | Extra | User stories, blocked spikes, estimate builder, architecture advisor, Markdown and CSV export. |

Other Round 3 work: plain-language error messages, client answers saved even when the AI service is down, a welcome page and quick tour, light and dark themes, phone layout fixes, Gmail/Outlook/WhatsApp question sending, and backend journey and browser end-to-end tests.

---

## Architecture

- **Frontend (`frontend/`)**: React 18, Vite, TypeScript and Tailwind CSS, deployed on Vercel. A split-pane workspace:
  - **Left (sticky)**: the immutable original request with verified character-offset highlights (`Confirmed`, `Unclear`, `Conflicting`), overlap handling and an `N/M quotes verified` indicator. Version 1 shows as locked once a reply exists.
  - **Right**: category and confidence header with override, readiness signal, Conflict Spotlight, and six tabs: `Audit`, `Brief`, `Checklist`, `Questions`, `Replies` and `Handoff`.
  - **Public client page** (`/share/{token}`) rendered by `ClientPortal.tsx`.
- **Backend (`backend/`)**: FastAPI, Pydantic v2 and SQLAlchemy, deployed on Render. SQLite is the local default; PostgreSQL is used in production through `DATABASE_URL`.
- **Knowledge base (`kb/`)**: six validated JSON catalogues (`ecommerce`, `booking_reservation`, `education_learning`, `inventory_management`, `business_portfolio_website`, `general`), 74 entries in total.
- **AI**: Google Gemini through the `google-genai` SDK, called only from the server. A mock provider makes tests offline and deterministic.
- **Evidence and rules in code**: quote verification, priorities, dependency hints, readiness, scope-diff rules, ownership checks and the handoff are deterministic Python.

### The 8-step analysis pipeline (`backend/app/pipeline/orchestrator.py`)

1. Validate input (1 to 5,000 characters) and store `original_text` unchanged.
2. Classify category, project type, objective, users and confidence (falls back to `general` below `LOW_CONFIDENCE_THRESHOLD`).
3. Load the category's knowledge-base candidates.
4. Extract and analyse across 20 dimensions (6 UI groups), flagging vague terms and contradictions. Client text is isolated as data (`<CLIENT_REQUEST_DATA>`) against prompt injection.
5. Compare each knowledge-base candidate: `addressed`, `partly_addressed` or `not_addressed`.
6. Verify every quote in Python (`quote_verifier.py`, `evidence_check.py`) as an exact or punctuation-folded substring, preserving `(start, end)` offsets. Audit statements for ungrounded numbers and strong wording. Unverified claims become `missing` (`"Unverified: ..."`).
7. Assign deterministic priorities (`priority_engine.py`) and dependency hints (`dependency_engine.py`); separate unmentioned baseline items as `Recommended, awaiting client approval`.
8. Generate "Ask 5 first" questions (`derived_signals.py`), the confirmed-only checklist and the 12-section brief where unresolved fields read `"To be confirmed"`.

### Sequence: analysis

```mermaid
sequenceDiagram
    actor Dev as Developer / User
    participant UI as React Split-Pane UI
    participant API as FastAPI Backend
    participant DB as SQLite / Postgres
    participant Pipe as 8-Step Pipeline
    participant LLM as Gemini / Mock Adapter
    participant Core as Verifier & Rule Engine

    Dev->>UI: Paste client request or import a file
    UI->>API: POST /api/analyses?background=true
    API->>DB: Store original_text unchanged (Step 1)
    API-->>UI: 201 Created (analysis_id)

    loop Poll real stage progress
        UI->>API: GET /api/analyses/{id}/progress
        API-->>UI: step 1..8 and stage name
    end

    Pipe->>LLM: Step 2 Classify
    Pipe->>Core: Step 3 Load /kb/{category}.json
    Pipe->>LLM: Step 4 Extract 20 dimensions, vague terms, conflicts
    Pipe->>LLM: Step 5 Compare KB candidates
    Pipe->>Core: Step 6 Verify quotes and compute offsets
    Pipe->>Core: Step 7 Priorities, dependency hints, Recommended
    Pipe->>Core: Step 8 Build brief, checklist, questions
    Pipe->>DB: Save verified analysis

    UI->>API: GET /api/analyses/{id}
    API-->>UI: Audit, Brief, Checklist, Questions
```

### Sequence: client link and scope diff

```mermaid
sequenceDiagram
    actor Dev as Developer
    actor Client as Client (no account)
    participant API as FastAPI Backend
    participant Rep as Reply pipeline
    participant LLM as Gemini / Mock
    participant Core as Quote verifier and diff rules

    Dev->>API: POST /api/analyses/{id}/share
    API-->>Dev: unguessable, revocable link
    Client->>API: GET /api/share/{token}
    API-->>Client: client-safe view (allow-list)
    Client->>API: POST /api/share/{token} (answers)
    API->>API: Save typed answers first
    API->>Rep: Apply as next client reply
    Rep->>LLM: Extract and match (best effort, 20 s cap)
    Rep->>Core: Verify each quote against the reply text
    Core-->>Rep: Resolved items, Scope Diff, conflicts
    API-->>Dev: Client-confirmed items, readiness updated
```

---

## Features by area

**Request and evidence.** Paste or import `.txt`, `.md`, `.csv`, `.log` or `.docx`. Original text preserved. Category classification with manual override. 20-dimension analysis with four labels. Verified quotes with click-through highlighting. Evidence-strength audit. Conflict Spotlight. Recommended items kept separate from client requirements.

**Brief, checklist and questions.** Editable 12-section brief with provenance labels. Confirmed-only checklist. Prioritised questions in client-message and internal formats, with copy, WhatsApp and email (Gmail, Outlook on the web, default mail app). Resolve or defer findings without changing the original AI label. Readiness signal. Developer plan export to PDF or DOCX, and dev flow diagram PDF.

**Client Reply (v2) and Scope Diff.** After you send the questions, paste the client's answer into **Replies**.
- **Version 1 is a locked baseline.** The original text and every v1 finding never change; a pre-reply snapshot is available at `GET /api/analyses/{id}/baseline`. Once a reply exists, "Edit & Re-run" is hidden.
- **Answers need verified evidence.** The model proposes which open questions the reply answers and quotes the sentence. Code verifies the quote is a verbatim span of the reply. An unverifiable quote is ignored and the question stays open.
- **Scope Diff Summary:** new requirements, changed budget or timeline values, questions answered or partly answered, and new contradictions, each beside the earlier quote. New confirmed items in scope-growth dimensions are flagged **Possible scope growth**.
- **Changed values become conflicts** to resolve before estimating, so a silent budget or deadline change cannot slip through.
- The brief, checklist, questions, readiness signal and dev flow are rebuilt; user edits are preserved. Up to 5 replies per analysis. Replies share the rate limit and daily AI cap.

**Client portal and privacy.**
- **Share client link** creates `/share/{token}`: unguessable, revocable, no signup. The client sees the clean brief, the out-of-scope list and the ticked questions only. Audit warnings, AI diagnostics and developer notes are never sent (the public response is an allow-list).
- Answers go through the reply engine, so every resolution carries a verified quote and a **Client-confirmed** badge. Each link takes one submission.
- Typed answers are saved **before** the optional AI step (20-second cap). If the AI service is busy, the answers are kept and the link is marked submitted only once they are stored. The Questions tab checks for new replies every 15 seconds.
- **Private by default:** every analysis is owned by a signed-in user or by a key held in the browser (`X-Owner-Key`). History and every `/api/analyses/{id}/...` route answer only the owner; anyone else gets 404.

**Accounts, guest mode and the judge demo.**
- Sign up with username, email, name, date of birth and password, or continue with Google or GitHub. Passwords are salted scrypt hashes; sessions are signed bearer tokens valid for 7 days.
- Google and GitHub use a signed `state` plus a one-time nonce and never auto-link to an existing password account. A provider button appears only when both its values are set; check `GET /api/auth/providers`.
- **Guest:** briefs stay in the open tab and are deleted after 24 hours without changes. Guest briefs made in the current tab move into the account at sign-in.
- **Demo account:** `POST /api/auth/demo` signs in a shared `demo` user, created on first use. `DEMO_ENABLED=false` turns it off; `DEMO_PASSWORD` sets the typed password. The username `demo` and email `demo@briefready.app` cannot be registered normally.

**Engineering Handoff Pack** (rule-based, no model calls). Given/When/Then stories from confirmed and client-confirmed items only; blocked discovery spikes for every open item; an estimate builder that shows a **Confirmed base quote** and an **At-risk buffer** from numbers you enter and never suggests a price or hours; an architecture advisor that maps the client's own words (login, payments, admin, stored records, notifications) to implied components and two trade-off options, labelled as suggestions. Export as Markdown or Jira-style CSV; cells beginning with `=`, `+`, `-` or `@` are neutralised.

**Reliability and design.** Live stage progress, result caching, per-IP rate limit, daily AI cap, stale-job recovery, backup model on overload, plain-language error messages, welcome page and tour, light and dark themes, 360 px phone layout.

---

## API endpoints

**Analyses**
- `GET /api/analyses` (list and search the owner's briefs)
- `POST /api/analyses` (`?background=true` for stage-by-stage progress)
- `GET /api/analyses/{id}` · `DELETE /api/analyses/{id}` (also removes replies and share link)
- `GET /api/analyses/{id}/progress` (JSON polling or `?stream=true` SSE)
- `PATCH /api/analyses/{id}` (edits, resolve or defer, category override re-running steps 5 to 8)
- `POST /api/extract-text` (`.txt`, `.md`, `.csv`, `.log`, `.docx`)
- `GET /api/categories` · `GET /api/health`

**Replies and baseline**
- `POST /api/analyses/{id}/replies` · `GET /api/analyses/{id}/baseline`

**Client link**
- `GET|POST|DELETE /api/analyses/{id}/share` (owner: read, create, turn off)
- `GET|POST /api/share/{token}` (public client view and submission)

**Handoff and exports**
- `GET /api/analyses/{id}/handoff` · `PUT /api/analyses/{id}/handoff/estimate` · `GET /api/analyses/{id}/handoff/export?fmt=md|csv`
- `GET /api/analyses/{id}/dev-plan` and `GET|POST .../dev-plan/pdf|docx` · `POST .../dev-diagram/pdf`

**Auth**
- `POST /api/auth/signup` · `POST /api/auth/signin` · `GET /api/auth/me` · `POST /api/auth/claim`
- `GET /api/auth/providers` · `GET /api/auth/{google|github}/start|callback`
- `GET|POST /api/auth/demo`

---

## Local setup

### 1. Environment variables
Copy `.env.example` to `.env` in the repository root (the backend also reads `backend/.env`).

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy URL (`sqlite:///...` or `postgresql+psycopg2://...`) | `sqlite:///./briefready.db` |
| `LLM_PROVIDER` | `gemini` or `mock` | `gemini` |
| `LLM_API_KEY` | Gemini key, server-side only | empty |
| `LLM_MODEL` | Gemini model name | `gemini-3.5-flash-lite` |
| `LLM_SECONDARY_MODEL` | Optional fallback model on overload | empty |
| `LLM_TEMPERATURE` | Clamped to 0.2 or below | `0.1` |
| `LLM_TIMEOUT_SECONDS` | Per-call timeout | `45` |
| `MAX_INPUT_CHARS` | Maximum request length | `5000` |
| `LOW_CONFIDENCE_THRESHOLD` | Below this, category falls back to `general` | `0.6` |
| `MAX_DAILY_ANALYSES` | Daily new-AI analysis cap (`0` disables; cache hits bypass) | `120` |
| `RATE_LIMIT_PER_10MIN` | Analyses per IP in 10 minutes (`0` disables) | `10` |
| `CACHE_TTL_DAYS` | Days to reuse identical-request results (`0` disables) | `14` |
| `STALE_JOB_MINUTES` | Minutes before an interrupted job is marked failed | `10` |
| `CORS_ORIGINS` | Allowed frontend origins, comma separated | `http://localhost:5173,http://127.0.0.1:5173` |
| `AUTH_SECRET` | Long random string for signing sessions (set it, or everyone is signed out on each restart) | random per start |
| `FRONTEND_URL` | Where OAuth sends people back | `http://localhost:5173` |
| `BACKEND_URL` | Public backend URL used in OAuth redirects | `http://localhost:8000` |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Enable Google sign-in (both required) | empty |
| `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | Enable GitHub sign-in (both required) | empty |
| `DEMO_ENABLED` | `false` switches the judge demo account off | `true` |
| `DEMO_PASSWORD` | Typed password for the `demo` user | `BriefReady-Demo-2026` |

OAuth callbacks to register: `<BACKEND_URL>/api/auth/google/callback` and `<BACKEND_URL>/api/auth/github/callback` (one OAuth app per environment). Use your stable Vercel production domain, not a per-deployment URL, for `FRONTEND_URL` and `CORS_ORIGINS`.

Frontend (`frontend/.env.example`): `VITE_API_BASE_URL` is empty in local development (Vite proxies `/api` to `http://127.0.0.1:8000`) and set to the Render backend URL in production.

### 2. Run the backend
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
For a run with no AI key, set `LLM_PROVIDER=mock`.

### 3. Run the frontend
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

---

## Testing

Latest run: backend 162 passed, frontend 24 passed, browser 45 passed.

There are three layers. `e2e/TESTING.md` explains them in detail.

| Layer | Where | What it checks |
|---|---|---|
| Backend tests (pytest) | `backend/tests/` | Evidence verification, schemas, rules, free-tier limits, accounts, private ownership, share portal, client replies and baseline, handoff, and a full API journey (`test_e2e_journey.py`) |
| Frontend tests (Vitest) and type check | `frontend/src/**/__tests__` | Highlight offsets, formatters, reply diff, guidance, welcome logic, Replies rendering |
| Browser tests (Playwright) | `e2e/` | The real site in a real browser: welcome and tour, full review journey, client portal in a separate browser, accounts, handoff, resilience, 360 px phone layout |

All tests use the mock AI provider and a throw-away database, never your real data or key.

One-time setup (from the repository root):
```bash
pip install -r backend/requirements.txt
pip install -r e2e/requirements.txt
python -m playwright install chromium
cd frontend && npm ci && cd ..
```

Run everything:
```bash
python e2e/run_all.py          # backend, type check, frontend, browser (about 4 to 5 minutes)
python e2e/run_all.py --fast   # skip the browser tests
```

Run one layer:
```bash
cd backend && python -m pytest
cd backend && python scripts/evaluate_dataset.py --provider mock    # 8 sample requests
cd frontend && npx tsc --noEmit && npm test && npm run build
cd e2e && python -m pytest -q
```

---

## Deployment (Vercel + Render + Postgres)

1. **Backend on Render** (`render.yaml`): connect the repository, or create a Web Service with build `pip install -r backend/requirements.txt` and start `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`. Set `LLM_PROVIDER`, `LLM_API_KEY`, `CORS_ORIGINS`, `DATABASE_URL` (PostgreSQL), `AUTH_SECRET`, `FRONTEND_URL`, `BACKEND_URL`, and the OAuth and demo variables above.
2. **Frontend on Vercel**: Root Directory `frontend`, preset `Vite`, build `npm run build`, output `dist`, and `VITE_API_BASE_URL` set to the Render URL. `frontend/vercel.json` handles SPA rewrites.
3. **Container and CI**: `backend/Dockerfile` builds a non-root image with a `/api/health` check (`docker build -f backend/Dockerfile -t briefready-api .`). `.github/workflows/ci.yml` runs the backend tests, the evaluation benchmark, the frontend tests and the build.

Before judging, open the site a few minutes early so the free-tier backend is awake, and raise `MAX_DAILY_ANALYSES` if heavy use is expected.

---

## APIs, models, libraries and AI assistance disclosure

- **Backend:** FastAPI, Pydantic v2, SQLAlchemy, Uvicorn, python-dotenv, httpx, google-genai, psycopg2, fpdf2, python-docx, Pillow, pytest.
- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS, Lucide React, Vitest. **Browser tests:** Playwright.
- **Model in the product:** `gemini-3.5-flash-lite` (optional secondary model) through the Google Gemini API, for classification, extraction, knowledge-base comparison, reply matching and question wording. `MockLLMProvider` for deterministic offline tests. No model was trained or fine-tuned.
- **AI-assisted development:** we used AI coding assistants (Claude from Anthropic) for scaffolding, refactoring, UI and dark-mode fixes, and test generation during the official build window. The team reviewed the code, and the evidence rules, schema constraints and regression tests were verified by running them.
- All libraries are used under their licences.

---

## Known limitations

- Reply matching depends on the language model. Code guarantees a quote is verbatim, not that the model's reading is right, so every resolution shows its evidence for the developer to check.
- Version comparison is between version 1 and follow-up replies. A full second version cannot be pasted and compared, there is no separate "removed" list, and subtle contradictions still need human judgement.
- Follow-up replies are pasted by hand (no email or WhatsApp integration); up to 5 replies per analysis. Each client link takes one submission.
- No per-user rate limits: limits are per IP, held in memory per instance, and the daily AI cap is shared by everyone.
- Password sign-up has no email verification and there is no password reset. Signing out does not revoke the token on the server (7-day expiry).
- Guest briefs are deleted after 24 hours without changes. The demo account is shared.
- The architecture advisor is a keyword table and can miss unusual wording. All hours and prices come from the developer.
- One primary category per request; 5,000-character limit; no PDF or image upload.
- Free-tier hosting: cold starts after idle time and a daily AI quota.
- SQLite is single-node; use PostgreSQL for multi-worker hosting.
- Evaluation is small (8 hand-written requests) and no user study has been carried out yet.

## Roadmap

- Email verification, password reset, per-user rate limits and a shared limiter.
- Compare a complete second version of a request, with a removed-items list; multi-round client links.
- Team workspaces with roles; notifications when a client replies.
- Push approved stories directly to GitHub Issues or Jira (today: Markdown and CSV).
- More knowledge-base packs (SaaS MVP, mobile apps, internal admin tools); multilingual requests.
- A user study with freelancers and a larger annotated evaluation set.