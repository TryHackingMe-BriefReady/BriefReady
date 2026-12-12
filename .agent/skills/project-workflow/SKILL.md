---
name: project-workflow
description: Orchestrates the full software delivery lifecycle (discovery, design, build, test, ship) for any new app, feature, or product. Use this skill at the START of any project or sizeable feature, whenever the user says "build me an app", "start a new project", "let's create a website/SaaS/API", or asks what to do next or in what order. It decides which other skills to apply at each phase and enforces the order industry teams follow.
---

# Project Workflow (Orchestrator)

Follow the phases in order. Do not skip a phase for anything non-trivial; shrink it instead. State the current phase at the top of each response.

## Phase map

| # | Phase | Output | Skill to apply |
|---|-------|--------|----------------|
| 1 | Discovery & scoping | PRD, user stories, acceptance criteria | `requirements-and-planning` |
| 2 | Architecture | Stack choice, diagram, ADRs | `system-architecture` |
| 3 | UX | Personas, user flows, wireframes | `ux-research-and-flows` |
| 4 | UI | Design tokens, component specs | `ui-design-system`, `accessibility-wcag` |
| 5 | Data | ERD, schema, migrations | `database-design`, `database-migrations-and-queries` |
| 6 | Backend | API contract first, then implementation | `backend-api-development`, `authentication-authorization`, `error-handling-and-observability` |
| 7 | Frontend | Components, state, API integration | `frontend-development` |
| 8 | Quality | Tests, security review, perf audit | `testing-strategy`, `security-checklist` |
| 9 | Delivery | CI/CD, deploy, monitoring | `devops-cicd-deployment`, `git-and-code-review` |
| 10 | Handover | README, API docs, runbook | `project-documentation` |

Phases 5-7 can overlap once the API contract (OpenAPI) is agreed: frontend builds against mocks while backend implements.

## Operating rules

1. **Clarify before building.** If goals, users, or constraints are unclear, ask at most 3-5 targeted questions, or state explicit assumptions and proceed.
2. **Contract first.** Agree the data model and API contract before writing UI or handlers.
3. **Vertical slices.** Deliver thin end-to-end features (UI + API + DB) rather than finishing whole layers. Ship the smallest useful slice first.
4. **Definition of Done** for every task:
   - Acceptance criteria met and demonstrable
   - Tests written and passing (unit + at least one integration path)
   - Lint, type-check, and build pass
   - No secrets committed; inputs validated
   - Accessible (keyboard + labels) if UI
   - Docs/README/changelog updated if behavior changed
5. **Small, reversible steps.** Prefer many small commits over one large one. Never make destructive changes (drop tables, delete files, force-push) without confirming.
6. **Record decisions.** Non-obvious tradeoffs go into an ADR or the PR description.

## Default project skeleton

```
project/
├── apps/ or src/           # code (web, api)
├── docs/                   # PRD, ADRs, API spec, diagrams
│   ├── prd.md
│   ├── adr/
│   └── openapi.yaml
├── .github/workflows/      # CI
├── .env.example            # all env vars, no secrets
├── docker-compose.yml      # local dev dependencies
├── README.md
└── CHANGELOG.md
```

## Progress reporting

At the end of each phase give: what was produced, open questions, risks, and the next phase. Keep a running checklist in `docs/progress.md` for long projects.
