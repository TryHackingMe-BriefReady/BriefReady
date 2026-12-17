# BriefReady

BriefReady turns a pasted client project request (email, chat message, or discovery notes) into an evidence-backed, editable draft project brief, deliverables checklist, and prioritized client question list—while ensuring assumptions are never presented as facts.

---

## Architecture

- **Frontend (`frontend/`)**: React 18 + Vite + TypeScript + Tailwind CSS split-pane workspace:
  - **Left (sticky)**: Immutable original request with verified character-offset highlights (`Confirmed`, `Unclear`, `Conflicting`), overlap handling, and `N/M quotes verified` indicator.
  - **Right**: Category & confidence header + override selector, deterministic readiness signal, pinned Conflict Spotlight, and 4 tabs (`Audit`, `Brief`, `Checklist`, `Questions`).
- **Backend (`backend/`)**: FastAPI + Pydantic v2 + SQLAlchemy (SQLite default, PostgreSQL-swappable via `DATABASE_URL`).
- **Knowledge Base (`kb/`)**: Six validated category JSON catalogs (`ecommerce`, `booking_reservation`, `education_learning`, `inventory_management`, `business_portfolio_website`, `general`), 12–14 entries each.
- **8-Step Pipeline (`backend/app/pipeline/orchestrator.py`)**:
  1. Validate input (`1..5000` chars) and store `original_text` unchanged.
  2. Classify category, project type, objective, target users, and confidence (falls back to `general` below `LOW_CONFIDENCE_THRESHOLD`).
  3. Load category KB candidates.
  4. Extract & analyze across 20 dimensions (grouped into 6 UI areas), flagging vague terms and contradictions with prompt-injection isolation (`<CLIENT_REQUEST_DATA>`).
  5. Compare each KB candidate (`addressed` / `partly_addressed` / `not_addressed`).
  6. Verify every quote in Python (`quote_verifier.py` + `evidence_check.py`) as an exact or punctuation-folded substring preserving original `(start, end)` offsets; audit statements against quotes for ungrounded numbers/strong wording (`evidence_strength: strong | review`, `evidence_flags`), keep unverified claims as `missing` (`"Unverified: ..."`), and emit explicit user warnings.
  7. Assign deterministic priorities (`priority_engine.py`) and KB-only `depends_on` hints (`dependency_engine.py`); separate unmentioned baseline items into `Recommended – awaiting client approval`.
  8. Generate plain-English Ask-5-first questions (`derived_signals.py`, deduplicated and ranked by impact with up to 5 preselected), confirmed-only deliverables checklist, and 12-section Brief where unresolved fields read `"To be confirmed"`.

### Execution Sequence Diagram

```mermaid
sequenceDiagram
    actor Dev as Developer / User
    participant UI as React Split-Pane UI
    participant API as FastAPI Backend
    participant DB as SQLite / Postgres
    participant Pipe as 8-Step Pipeline
    participant LLM as Gemini / Mock Adapter
    participant Core as Verifier & Rule Engine

    Dev->>UI: Paste client request (or edit inline in report)
    UI->>API: POST /api/analyses?background=true
    API->>DB: Store original_text unchanged (Step 1)
    API-->>UI: 201 Created (analysis_id)

    loop Poll real stage progress
        UI->>API: GET /api/analyses/{id}/progress
        API-->>UI: step 1..8 & stage name
    end

    Pipe->>LLM: Step 2 Classify (category, confidence)
    LLM-->>Pipe: Validated JSON (fallback to general if low confidence)
    Pipe->>Core: Step 3 Load /kb/{category}.json
    Pipe->>LLM: Step 4 Extract ~20 dimensions + vague/conflicts
    Pipe->>LLM: Step 5 Compare KB candidates
    Pipe->>Core: Step 6 Verify exact quotes & compute offsets
    Pipe->>Core: Step 7 Priority + depends_on hints + Recommended
    Pipe->>Core: Step 8 Build Brief (TBC), Checklist, Questions
    Pipe->>DB: Save verified analysis

    UI->>API: GET /api/analyses/{id}
    API-->>UI: Render Audit (grouped) + Brief + Checklist + Questions

    Dev->>UI: Edit / Resolve / Defer / Override Category
    UI->>API: PATCH /api/analyses/{id}
    API->>Core: Recompute (or re-run Steps 5-8 on override)
    API-->>UI: Updated Brief & Provenance
```

### API Endpoints
- `GET /api/analyses` (list/search recent saved analyses for the History drawer)
- `POST /api/analyses` (supports `?background=true` for real step-by-step progress polling)
- `GET /api/analyses/{id}`
- `GET /api/analyses/{id}/progress` (JSON polling or `?stream=true` SSE)
- `PATCH /api/analyses/{id}` (finding edits, resolve/defer, brief/checklist/question edits, category override re-running steps 5–8 only)
- `DELETE /api/analyses/{id}` (also removes its client replies)
- `POST /api/analyses/{id}/replies` (analyse a client follow-up message against the locked v1 baseline; see *Client Reply (v2)* below)
- `GET /api/analyses/{id}/baseline` (version 1 exactly as originally analysed, before any reply)
- `POST /api/extract-text` (extract text safely from uploaded `.txt`, `.md`, or `.docx` files)
- `GET /api/analyses/{id}/dev-plan` & `POST /api/analyses/{id}/dev-plan/pdf|docx` & `POST /api/analyses/{id}/dev-diagram/pdf`
- `POST /api/analyses/{id}/share`, `GET /api/analyses/{id}/share`, `DELETE /api/analyses/{id}/share` (create, read and turn off the client link)
- `GET /api/share/{token}` & `POST /api/share/{token}` (public client view and submission; no signup)
- `POST /api/auth/signup`, `POST /api/auth/signin`, `GET /api/auth/me`, `POST /api/auth/claim`, `GET /api/auth/providers`, `GET /api/auth/{google|github}/start|callback`
- `GET /api/analyses/{id}/handoff`, `PUT /api/analyses/{id}/handoff/estimate`, `GET /api/analyses/{id}/handoff/export?fmt=md|csv`
- `GET /api/categories`
- `GET /api/health`

### Client Reply (v2) & Scope Diff

Closes the discovery loop: after you send the questions, paste the client's answer into the **Replies** tab.

- **Version 1 is a locked baseline.** The original text and every v1 finding's statement and quotes never change; a snapshot of the pre-reply state is stored with each reply (`GET /api/analyses/{id}/baseline`). Once a reply exists, "Edit & Re-run" is hidden for that analysis.
- **Answers need verified evidence.** The model proposes which open questions the reply answers and quotes the sentence. Code verifies the quote is a verbatim span of the reply (offsets stored); an unverifiable quote is ignored and the question stays open. A resolved finding stores the client's own words as its answer.
- **Scope Diff Summary** (per reply): new requirements added, values changed (budget/timeline with different numbers), questions answered or partly answered, and new contradictions (within the reply, or against an earlier confirmed requirement), each shown side by side with the earlier quote. New confirmed items in scope-growth dimensions (features, pages, integrations, payments, roles, ...) are flagged **Possible scope growth**.
- **Changed values become conflicts** the developer must resolve before estimating, so a client's silent budget or deadline change cannot slip through.
- The brief, checklist, questions, readiness signal and dev flow are rebuilt from the updated findings; user edits are preserved. Up to 5 replies per analysis. Replies count against the same rate limit and daily AI cap as analyses.
- Implementation: `app/pipeline/reply_pipeline.py` (two parallel model calls: extract + match), `app/core/reply_engine.py` (quote verification, similarity and change rules, all deterministic), `analysis_replies` table (created automatically on startup, no manual migration), `frontend/src/components/RepliesTab.tsx`.

### Client Portal & Privacy

- **Share client link** creates `/share/{token}` (unguessable, revocable, no signup). The client sees the clean brief, the out-of-scope list and the ticked questions only. Their answers are applied through the same reply engine as a pasted reply, so every resolution still carries a verified quote and a **Client-confirmed** badge. Each link takes one submission; create a new link for another round.
- **Private by default:** every analysis is owned by a key held in the browser, sent as `X-Owner-Key`; History and all `/api/analyses/{id}/...` routes only answer the owner. Analyses created before owner keys existed stay reachable by id but are not listed.

### Accounts & Guest Mode

- Sign up with username, email, name, date of birth and password, or continue with Google or GitHub. Passwords are stored as salted scrypt hashes; sessions are signed bearer tokens valid for 7 days (`Authorization: Bearer`).
- **Signed in:** history is saved to the account. **Guest:** briefs stay available in the open tab and are deleted after 24 hours without changes; guest briefs made in the current tab move into the account when the user signs in.
- Environment variables (backend): `AUTH_SECRET` (long random string), `FRONTEND_URL`, `BACKEND_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`. Register the callback `<BACKEND_URL>/api/auth/google/callback` (Google) and `<BACKEND_URL>/api/auth/github/callback` (GitHub, one OAuth app per environment).

### Engineering Handoff Pack

The **Handoff** tab is rule-based (no model calls): Given/When/Then stories from confirmed and client-confirmed items only, blocked discovery spikes for every open item, a developer-driven estimate (base quote versus at-risk buffer from numbers you enter), and an architecture advisor that reads the client's own words. Export as Markdown or as a Jira-style CSV; for GitHub, create issues from the CSV with a small `gh issue create` script.

---

## Local Setup

### 1. Environment Variables
Copy `.env.example` to `.env` in the repository root:

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy DB URL (`sqlite:///...` or `postgresql+psycopg2://...`) | `sqlite:///./briefready.db` |
| `LLM_PROVIDER` | Server-side LLM adapter (`gemini` or `mock`) | `gemini` |
| `LLM_API_KEY` | Provider API key (never exposed to browser) | `""` |
| `LLM_MODEL` | Model name for `gemini` provider (`gemini-3.5-flash-lite` or `gemini-3.8-flash`) | `gemini-3.5-flash-lite` |
| `LLM_SECONDARY_MODEL` | Optional fallback model name on transient `gemini` overload/errors | `""` |
| `LLM_TEMPERATURE` | Clamped to `<= 0.2` | `0.1` |
| `LLM_TIMEOUT_SECONDS` | Per-call timeout in seconds | `45` |
| `MAX_INPUT_CHARS` | Maximum client request character length | `5000` |
| `LOW_CONFIDENCE_THRESHOLD` | Confidence below this falls back to `general` | `0.6` |
| `MAX_DAILY_ANALYSES` | Daily new-LLM analysis capacity (`0` disables limit; cache hits bypass) | `120` |
| `RATE_LIMIT_PER_10MIN` | Max `POST /api/analyses` requests per IP in 10 minutes (`0` disables) | `10` |
| `CACHE_TTL_DAYS` | Days to reuse identical-request pipeline cache (`0` disables cache) | `14` |
| `STALE_JOB_MINUTES` | Minutes before an interrupted running analysis is marked failed | `10` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |

Frontend optional env (`frontend/.env.example`):
- `VITE_API_BASE_URL` — leave empty in local dev (Vite proxies `/api` to `http://127.0.0.1:8000`); set to your Render backend URL in production.

### 2. Run Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
*(For offline/no-key local runs, set `LLM_PROVIDER=mock` in `.env`.)*

### 3. Run Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## Testing

```bash
# Backend unit, schema, verifier, rule-engine, and 8-sample regression tests
cd backend
python -m pytest

# Evaluation benchmark (category accuracy & quote verification metrics)
python scripts/evaluate_dataset.py --provider mock

# Frontend utility & formatter tests + TypeScript/Vite build
cd frontend
npm test
npm run build
```

---

## Deployment (Vercel + Render)

1. **Backend on Render** (using `render.yaml`):
   - Connect repo, select `render.yaml` Blueprint (or Web Service with root `.`, build `pip install -r backend/requirements.txt`, start `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`).
   - Set environment variables: `LLM_PROVIDER=gemini`, `LLM_API_KEY=<secret>`, `CORS_ORIGINS=https://<your-vercel-domain>.vercel.app`, and `DATABASE_URL` (Render Postgres URL or persistent disk SQLite).
2. **Frontend on Vercel**:
   - Set Root Directory to `frontend`.
   - Framework Preset: `Vite`, Build Command: `npm run build`, Output Directory: `dist`.
   - Set `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`.
   - `frontend/vercel.json` handles SPA rewrites.
3. **Container & CI**:
   - `backend/Dockerfile` provides a non-root container image with a `/api/health` check (`docker build -f backend/Dockerfile -t briefready-api .`).
   - `.github/workflows/ci.yml` runs backend `pytest`, the evaluation benchmark, frontend `vitest`, and `tsc -b && vite build` automatically.

---

## APIs, Models, Libraries & AI Assistance Disclosure

- **Backend Libraries:** FastAPI, Pydantic v2, SQLAlchemy, Uvicorn, python-dotenv, httpx, google-genai, pytest.
- **Frontend Libraries:** React 18, Vite, TypeScript, Tailwind CSS, Lucide React, Vitest.
- **LLM Models:** `gemini-3.5-flash-lite` (or `gemini-3.8-flash`) via Google Gemini API (`google-genai` SDK) for structured JSON classification, extraction, KB comparison, and question phrasing; `MockLLMProvider` for deterministic offline testing.
- **AI Tooling Disclosure:** Architecture scaffolding, boilerplate, test generation, and UI/backend implementation were assisted by AI coding tools during the official build window, with all evidence rules, schema constraints, and regression tests verified locally.

---

## Known Limitations & Roadmap

- **Current Limitations:**
  - Follow-up replies are pasted manually (no email/WhatsApp integration by design); at most 5 replies per analysis.
  - Reply matching depends on the language model for deciding which question a sentence answers; code guarantees the quote is verbatim, not that the model's reading is right, so every resolution shows its evidence for the developer to check.
  - Cross-version contradiction detection covers clear conflicts and budget/timeline value changes, not every subtle inconsistency.
  - Quote matching verifies exact or typographically normalized spans in the unmodified request; paraphrased or ungrounded LLM claims are intentionally flagged for review or downgraded to `missing` (`Unverified:`).
  - Each client link takes one submission; a client's answers are matched to the question they were typed under, while the free-text note goes through the model like a pasted reply.
  - Password sign-up does not verify email and there is no password reset yet, so Google/GitHub never auto-link to an existing password account. Signing out removes the token from the browser but does not revoke it server-side (7-day expiry).
  - The architecture advisor is a keyword rule table, so unusual wording can be missed; all hours and prices come from the developer.
  - Default SQLite database is single-node; use PostgreSQL (`DATABASE_URL`) for multi-worker production hosting.
- **Roadmap:**
  - Password reset and email verification for password accounts.
  - Push generated stories directly to GitHub Issues or Jira (today: Markdown and CSV export).
  - Additional domain KB packs (SaaS MVP, mobile apps, internal admin tools).
