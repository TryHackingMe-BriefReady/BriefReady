# Testing BriefReady end to end

There are three layers. Each one catches a different kind of mistake.

| Layer | What it checks | Where | Time |
|---|---|---|---|
| Backend tests | Every API rule, plus whole user journeys through the real HTTP layer | `backend/tests/` (the new file is `test_e2e_journey.py`) | about 10 s |
| Frontend tests | Type check and the small logic pieces | `frontend/src/**/__tests__` | about 10 s |
| Browser tests | The real website in a real browser, talking to the real backend | `e2e/` | about 80 s |

None of them uses your real database or your AI key. The backend runs with the mock AI and a throw-away database, and the browser tests start (and stop) their own copies of the backend and the frontend.

## One-time setup

Run these from the project root (the folder that contains `backend`, `frontend` and `kb`):

```
pip install -r e2e/requirements.txt
python -m playwright install chromium
cd frontend
npm ci
cd ..
```

Your normal backend packages must also be installed (`pip install -r backend/requirements.txt`).

## Run everything

```
python e2e/run_all.py
```

It runs the four steps in order and ends with a summary like this:

```
PASS  Backend: all unit and API tests
PASS  Frontend: type check
PASS  Frontend: unit tests
PASS  Browser: full journeys (backend + frontend together)
```

Use `python e2e/run_all.py --fast` to skip the browser tests.

## Run one piece

```
cd backend && python -m pytest tests/test_e2e_journey.py -v     # API journeys only
cd e2e && python -m pytest test_03_client_portal.py -v           # one browser file
cd e2e && python -m pytest -k "undo" -v                          # tests with "undo" in the name
cd e2e && E2E_HEADED=1 python -m pytest test_01_welcome_and_tour.py   # watch the browser
```

On Windows PowerShell, set the variable first: `$env:E2E_HEADED=1`.

## What the browser tests cover

| File | Journey |
|---|---|
| `test_01_welcome_and_tour.py` | The welcome page shows once and can be reopened; the three tips show once and can be replayed; the sample request works |
| `test_02_review_journey.py` | Analyse a request; plain tab names; progress path and next step; label help and "Why?"; resolve, edit and delete with Undo; questions; client reply keeps the original locked; checklist; export dialog; project flow; history; Delete My Data; refresh |
| `test_03_client_portal.py` | The share link in a separate browser with no login; nothing internal leaks; answer and confirm; refresh and double submit; developer sees "Client-confirmed"; turning the link off; made-up links |
| `test_04_accounts.py` | Google and GitHub logos; sign up; guest briefs move into the account; second device; sign out; wrong password; duplicate account; guest privacy |
| `test_05_handoff.py` | Stories, blocked spikes, advisor, estimate arithmetic saved across refresh, Markdown and CSV downloads |
| `test_06_resilience.py` | Empty, blank and over-long input; odd characters; double click; server error and network down; missing brief; unknown address; keyboard use |
| `test_07_phone.py` | A 360 px phone: no sideways scrolling on any tab, dialogs and the client page fit, tips work |

Any uncaught JavaScript error in the page fails the test that caused it.

## What the backend journey tests cover

`test_e2e_journey.py` runs a whole story in one test: paste, analyse, resolve, defer, delete, reopen, edit the checklist and questions, add a client reply (and prove version 1 never changes), share, client answers, handoff, estimate, exports (Markdown, CSV, Word, PDF), delete. A second journey covers accounts. The rest checks bad input (empty, blank, over-long, wrong types, odd text), unknown ids, repeated actions, forged and expired tokens, rate limiting on sign-in, and that CSV exports cannot run spreadsheet formulas.

## If something fails

| You see | Do this |
|---|---|
| `Run npm ci inside the frontend folder first` | `cd frontend && npm ci` |
| `Executable doesn't exist` (Playwright) | `python -m playwright install chromium` |
| `The frontend did not start within 120s` | Run `cd frontend && npm run dev` once to see the error, then retry |
| A test fails only on your slow computer | Run that file alone; the tests wait up to 15 s for each screen |
| `ModuleNotFoundError: app` | Run the backend tests from inside `backend` |

The browser tests use random free ports, so they never clash with a backend or frontend you already have running.
