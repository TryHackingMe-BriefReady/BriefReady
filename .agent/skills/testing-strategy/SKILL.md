---
name: testing-strategy
description: Defines and writes automated tests following the testing pyramid: unit, integration, API/contract, end-to-end, performance, and accessibility tests, with TDD, mocking, fixtures, coverage targets, and CI integration. Use whenever implementing features that need tests, fixing bugs (write a regression test), setting up Jest/Vitest/Pytest/JUnit/Playwright/Cypress, or when asked about quality, coverage, or test design.
---

# Testing Strategy

## The pyramid (proportions, not dogma)
- **Unit (~70%)**: pure logic, services, utilities, components in isolation; fast (ms), no network/DB.
- **Integration (~20%)**: service + real DB (containerized with Testcontainers or a disposable test DB), API endpoints end-to-end through the HTTP layer, repository queries, message handlers.
- **E2E (~10%)**: critical user journeys in a real browser (Playwright preferred; Cypress alternative): signup/login, core purchase/create flow, payment. Keep few, stable, and deterministic.
- **Plus:** contract tests (OpenAPI/Pact) between frontend and backend, a11y (axe), visual regression (optional), load tests (k6/Locust) before launches, security scans (see `security-checklist`).

## Principles
1. Test **behavior, not implementation**: assert outputs/observable effects so refactors don't break tests.
2. **Arrange-Act-Assert**; one reason to fail per test; descriptive names: `returns 409 when email already exists`.
3. Tests are **independent, deterministic, and fast**: no shared mutable state, no real clocks/randomness (inject/freeze them), no sleeping (wait on conditions), no reliance on order.
4. **Mock only at the boundaries** (third-party APIs, email, payments, time). Prefer fakes/in-memory or real local dependencies over deep mocking of your own code. MSW for mocking HTTP in frontend tests.
5. **Bug fix = failing test first**, then fix (regression test).
6. Use factories/builders for test data, not giant fixtures. Roll back transactions or truncate between tests.
7. Cover: happy path, validation errors, auth (401/403/ownership), boundary values, empty states, concurrency/idempotency, failure of dependencies.

## TDD loop (use for business logic)
Red (write failing test) -> Green (minimal code) -> Refactor. For UI and exploratory work, write tests right after the behavior stabilizes.

## What to test where
| Layer | Tools | Focus |
|-------|-------|-------|
| Frontend components | Vitest/Jest + React Testing Library | render, user events, accessible queries (`getByRole`), states |
| Frontend E2E | Playwright | critical flows across browsers/viewports |
| Backend unit | Jest/Vitest, Pytest, JUnit | services, validators, domain rules |
| Backend integration | Supertest/httpx/RestAssured + Testcontainers | endpoints, DB, auth, transactions |
| Contracts | OpenAPI validators, Pact | request/response shape compatibility |
| Performance | k6, Lighthouse CI | p95 latency, throughput, Web Vitals budgets |

## Coverage & quality gates
- Aim for **80%+ line/branch coverage on business logic**, but treat coverage as a smoke alarm, not a goal; 100% of critical paths.
- CI blocks merges on: failing tests, type errors, lint errors, coverage drop on changed code, high-severity vulnerabilities.
- Quarantine and fix flaky tests promptly; track flake rate.
- Mutation testing (Stryker, mutmut) optionally to validate test strength.

## Test data & environments
Seed minimal realistic data; never use production data without anonymization; ephemeral environments per PR if feasible; staging mirrors production config.

## Checklist before declaring done
- [ ] New/changed behavior has tests at the right level
- [ ] Tests fail without the change and pass with it
- [ ] Whole suite green locally and in CI; no skipped/`.only` tests left
- [ ] Manual exploratory pass on the changed flow
