---
name: error-handling-and-observability
description: Establishes robust error handling, structured logging, metrics, tracing, health checks, and alerting for backend and frontend apps. Use when adding error middleware, logging, monitoring, debugging production issues, setting up Sentry/OpenTelemetry/Prometheus, defining SLOs, or making an application resilient and diagnosable.
---

# Error Handling & Observability

## Error handling principles
1. **Fail fast on programmer errors, handle expected errors gracefully.** Distinguish *operational* errors (validation, not found, timeout, third-party down) from *bugs*.
2. Define a small error taxonomy: `ValidationError(422)`, `AuthenticationError(401)`, `ForbiddenError(403)`, `NotFoundError(404)`, `ConflictError(409)`, `RateLimitError(429)`, `ExternalServiceError(502/503)`, `InternalError(500)`.
3. **One central error handler/middleware** maps errors to the standard API error format (see `backend-api-development`). Never leak stack traces, SQL, or internals to clients; log them server-side with a `requestId`.
4. Don't swallow errors (`catch {}`), don't catch-and-rethrow without adding context. Wrap with cause preserved.
5. Handle async failures: unhandled promise rejections, worker crashes, process signals (graceful shutdown: stop accepting, finish in-flight, close DB, then exit).
6. **Resilience patterns** for dependencies: timeouts everywhere, retry with exponential backoff + jitter (idempotent calls only), circuit breaker, bulkheads, fallbacks/graceful degradation, dead-letter queues.
7. **Frontend:** React error boundaries per route/feature, friendly fallback UI with retry, global handlers for `window.onerror`/`unhandledrejection`, report to Sentry, never show raw errors to users.

## Logging
- **Structured JSON logs** with levels (`debug, info, warn, error`), timestamp, service, env, version, `requestId`/`traceId`, userId (id only), route, duration, status.
- Log at boundaries (request in/out, job start/finish, external calls), not in tight loops.
- **Never log** passwords, tokens, full card numbers, secrets, or unnecessary PII; add redaction in the logger config.
- One log per event; error logs include the stack and context; avoid noisy duplicate logging up the stack.
- Libraries: pino/winston (Node), structlog/loguru (Python), Logback/SLF4J (Java), zap/zerolog (Go).
- Propagate `X-Request-ID` (generate if missing) across services.

## Metrics, tracing, alerting
- **RED** for services: Rate, Errors, Duration (p50/p95/p99). **USE** for resources: Utilization, Saturation, Errors. Plus business metrics (signups, orders, payment failures).
- **OpenTelemetry** for traces/metrics/logs; export to Grafana/Tempo/Prometheus, Datadog, New Relic, or Honeycomb. Trace across HTTP, DB, queue calls.
- **Error tracking:** Sentry (frontend + backend) with release/version tagging and source maps.
- **Health:** `/healthz` (process up), `/readyz` (DB/cache reachable). Uptime monitor externally.
- **SLOs:** define (e.g., 99.9% requests < 500ms; error rate < 0.1%). Alert on symptoms/SLO burn rate, not every cause. Every alert must be actionable and link to a runbook; page only for user-impacting issues.

## Incident basics
Detect -> triage severity -> mitigate (rollback/feature-flag off first) -> communicate -> root cause -> blameless postmortem with action items.

## Checklist
- [ ] Central error handler; consistent client error payload with requestId
- [ ] Structured logs with redaction; request correlation
- [ ] Error tracking + release tagging in prod
- [ ] Health endpoints, metrics, dashboard, and at least basic alerts
- [ ] Graceful shutdown and timeouts configured
