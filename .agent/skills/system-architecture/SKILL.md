---
name: system-architecture
description: Designs software architecture, selects the tech stack, defines service boundaries, and documents decisions with ADRs and diagrams. Use when choosing frameworks/languages/databases/hosting, deciding monolith vs microservices, designing system structure, scalability, caching, queues, or when the user asks "what stack should I use" or "how should I structure this".
---

# System Architecture

## Principles (industry defaults)
1. **Start with a modular monolith.** Split into services only when there is a proven need (independent scaling, team autonomy, differing tech needs). Premature microservices are the most common architectural mistake.
2. **Boring technology wins.** Choose mature, well-documented tools the team already knows. Spend "innovation tokens" sparingly.
3. **Design for the requirements you have**, with seams for the ones you may have (clean module boundaries, interfaces around third parties).
4. **Separate concerns:** presentation -> application/service -> domain -> data access. Dependencies point inward.
5. **Statelessness:** keep app servers stateless; push state to DB, cache, or object storage so you can scale horizontally.

## Stack selection process
Score options against: team familiarity, ecosystem/community, hiring pool, performance needs, hosting cost, security track record, long-term maintenance. Present 2-3 options with a recommendation and tradeoffs, never a single unexplained pick.

Common sensible defaults:
- **Web app:** TypeScript + React/Next.js, Node (NestJS/Express/Fastify) or Python (FastAPI/Django), PostgreSQL, Redis for cache/queues
- **Content/marketing site:** Astro/Next static + headless CMS
- **Mobile:** React Native/Flutter (cross-platform) or native when platform features demand
- **Data-heavy/ML:** Python, Postgres + warehouse (BigQuery/Snowflake), job orchestration

## Deliverables
1. **Context diagram** (users, system, external services) and **container diagram** (web, API, DB, cache, queue). Use Mermaid in `docs/architecture.md`.
2. **ADRs** in `docs/adr/NNNN-title.md`:
```
# NNNN. Title
Status: Proposed | Accepted | Superseded by NNNN
Context: forces and constraints
Decision: what we chose
Consequences: positive, negative, risks
Alternatives considered:
```
3. **NFR mapping:** for each non-functional requirement, state how the architecture satisfies it.

## Scalability toolkit (apply only when needed)
Caching (CDN -> app cache -> DB), read replicas, connection pooling, async jobs/queues for slow work, pagination, rate limiting, idempotency, horizontal scaling behind a load balancer, database indexing before sharding.

## Integration patterns
- Sync request/response (REST/gRPC) for queries and commands needing an immediate answer
- Async events/queues (SQS, RabbitMQ, Kafka, BullMQ) for decoupling, retries, spikes
- Webhooks for third-party notifications (verify signatures, make handlers idempotent)
- Outbox pattern when you must update the DB and publish an event atomically

## Review checklist
- [ ] Single points of failure identified
- [ ] Failure modes: what happens if DB/cache/3rd-party is down? (timeouts, retries with backoff, circuit breaker, graceful degradation)
- [ ] Data ownership clear (one source of truth per entity)
- [ ] Security boundaries and secrets management defined
- [ ] Environments: local, staging, production parity
- [ ] Cost estimate and monitoring plan
