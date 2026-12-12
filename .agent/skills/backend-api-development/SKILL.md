---
name: backend-api-development
description: Designs and implements backend services and REST (or GraphQL/gRPC) APIs with clean layered architecture, input validation, consistent error format, pagination, idempotency, versioning, rate limiting, background jobs, and OpenAPI documentation. Use for any server-side work: endpoints, controllers, services, business logic, integrations, webhooks, queues, or when the user asks to "build an API/backend".
---

# Backend & API Development

Adapt to the project's language/framework (Node/NestJS/Express/Fastify, Python/FastAPI/Django, Java/Spring, Go, .NET). The principles are language-agnostic.

## Architecture (layered / clean)
```
Controller/Route  -> parse, authenticate, validate, call service, shape response
Service/UseCase   -> business rules, transactions, orchestration (framework-free)
Repository/DAL    -> all DB access, returns domain objects
Domain/Models     -> entities, value objects, invariants
Infra             -> external clients (email, payments, storage), config, queues
```
Rules: controllers contain no business logic; services never touch HTTP objects; repositories are the only place with SQL/ORM calls; inject dependencies (testability); config from environment (12-factor).

Suggested layout: `src/modules/<feature>/{controller,service,repository,dto,schema,tests}` plus `src/common` (middleware, errors, utils) and `src/config`.

## API design (REST)
- **Contract first:** write/update `openapi.yaml` before implementing; generate docs and client types from it.
- Resources are plural nouns: `GET /v1/orders`, `POST /v1/orders`, `GET /v1/orders/{id}`, `PATCH /v1/orders/{id}`, `DELETE /v1/orders/{id}`. Sub-resources: `/v1/orders/{id}/items`. Actions that don't fit CRUD: `POST /v1/orders/{id}/cancel`.
- **Status codes:** 200 OK, 201 Created (+`Location`), 202 Accepted (async), 204 No Content, 400 malformed, 401 unauthenticated, 403 forbidden, 404 not found, 409 conflict, 422 validation, 429 rate limited, 500/502/503 server side.
- **Versioning:** URL prefix `/v1`; additive changes are non-breaking; deprecate with `Sunset` header and a changelog.
- **Pagination:** cursor-based for large/changing sets (`?limit=50&cursor=...`), offset only for small/admin. Always cap `limit`. Return `nextCursor`.
- **Filtering/sorting:** `?status=active&sort=-createdAt`, whitelist allowed fields.
- **Idempotency:** `PUT`/`DELETE` idempotent by design; for `POST` payments/orders accept an `Idempotency-Key` header and store results.
- **Concurrency:** ETag/`If-Match` or a `version` column for optimistic locking.
- **Response shape:** consistent envelope or bare resources, but consistent. ISO-8601 UTC timestamps, string IDs (UUID/ULID), camelCase (or snake_case, one choice), no leaking internal fields (use DTOs).
- **Error format** (RFC 9457 problem details style):
```json
{ "type": "validation_error", "title": "Invalid request", "status": 422,
  "detail": "One or more fields are invalid",
  "errors": [{ "field": "email", "message": "must be a valid email" }],
  "requestId": "req_8f3a" }
```

## Validation & safety
- Validate **every** input at the boundary (body, query, params, headers) with a schema library (Zod, Joi, class-validator, Pydantic). Reject unknown fields, enforce types, lengths, ranges, enums.
- Never build SQL by string concatenation; use parameterized queries/ORM.
- Limit payload size; sanitize file uploads (type by content, size cap, random names, store in object storage, virus scan if needed).
- Rate limit per IP/user/API key; add timeouts to every outbound call; use retries with exponential backoff + jitter only for idempotent calls; circuit breakers for flaky dependencies.

## Business logic practices
- Wrap multi-step writes in **transactions**; keep them short; no network calls inside.
- Domain invariants enforced in services/domain, not only in the UI.
- Use **background jobs/queues** (BullMQ, Celery, Sidekiq, SQS) for email, reports, image processing, webhooks, anything > ~1s. Jobs must be idempotent and retryable with a dead-letter queue.
- **Webhooks (incoming):** verify signature, respond 2xx quickly, process async, dedupe by event id.
- Caching: Redis for hot reads; define TTL and an invalidation strategy; never cache user-specific data under a shared key.
- Feature flags for risky rollouts; soft delete only when needed (and index accordingly).

## Configuration & environments
Typed, validated config at startup (fail fast); `.env.example` committed, secrets in a manager (Vault, AWS/GCP Secret Manager, GitHub Secrets); separate dev/staging/prod; health endpoints `/healthz` (liveness) and `/readyz` (dependencies).

## Performance
Avoid N+1 queries (eager load/joins/dataloader), index for access patterns, select only needed columns, stream large responses, enable gzip/brotli, connection pooling, measure with realistic data volumes.

## Done checklist
- [ ] OpenAPI updated and matches behavior
- [ ] Validation, authN/Z, and error format on every endpoint
- [ ] Unit tests for services, integration tests for endpoints against a real test DB
- [ ] Logs include requestId; no secrets/PII in logs
- [ ] Migrations included and reversible
