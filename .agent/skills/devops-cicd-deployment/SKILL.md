---
name: devops-cicd-deployment
description: Sets up CI/CD pipelines, Docker containerization, environment configuration, infrastructure as code, deployment strategies (blue/green, canary, rollback), and production readiness. Use when the user wants to deploy, dockerize, set up GitHub Actions/GitLab CI, configure environments, hosting (Vercel, AWS, GCP, Azure, Fly, Render, Kubernetes), domains/SSL, or prepare an app for production.
---

# DevOps, CI/CD & Deployment

## Environments
`local` -> `preview/PR` (ephemeral) -> `staging` (prod-like, safe data) -> `production`. Same artifact promoted across environments; only configuration differs. Follow **12-factor**: config in env vars, stateless processes, logs to stdout, disposable processes, dev/prod parity, backing services as attached resources.

## Containerization (Docker)
- **Multi-stage builds**, small pinned base images (distroless/alpine/slim with version tags), run as **non-root**, `.dockerignore`, one process per container, `HEALTHCHECK`, no secrets baked into images, deterministic installs (`npm ci`, `pip install --require-hashes` or lockfiles).
- `docker-compose.yml` for local dev: app + Postgres + Redis (+ mailhog, minio) with volumes and healthchecks, so `docker compose up` is the one-command setup.

## CI pipeline (every PR)
Order for fast feedback: **install (cached) -> lint -> type-check -> unit tests -> build -> integration tests (service containers) -> e2e (on preview) -> security scans (deps, secrets, SAST, container) -> artifact build**. Fail fast, parallelize, cache dependencies, pin action versions/SHAs, least-privilege tokens (`permissions:` block), no secrets in logs, required status checks on `main`.

Example (GitHub Actions skeleton):
```yaml
name: ci
on: { pull_request: {}, push: { branches: [main] } }
permissions: { contents: read }
jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16
        env: { POSTGRES_PASSWORD: postgres }
        ports: ["5432:5432"]
        options: >-
          --health-cmd "pg_isready" --health-interval 5s --health-retries 10
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: npm }
      - run: npm ci
      - run: npm run lint && npm run typecheck
      - run: npm test -- --coverage
      - run: npm run build
```

## CD & deployment strategies
- Deploy from `main` automatically to staging; production via approval or automatic with strong gates.
- **Strategies:** rolling (default), **blue/green** (instant rollback), **canary** (1% -> 10% -> 100% with metric checks), feature flags to decouple deploy from release.
- Run DB migrations before new code (backward-compatible, see `database-migrations-and-queries`).
- **Always have a rollback** (previous image tag/release) and test it. Smoke tests post-deploy; auto-rollback on health/SLO regression.
- Immutable, versioned artifacts tagged with git SHA; deploy by tag, never "latest".

## Infrastructure as Code
Terraform/OpenTofu/Pulumi/CDK for cloud resources; state in remote backend with locking; modules per concern; code-reviewed and planned in CI (`terraform plan` on PR, apply on merge). Kubernetes only when scale/ops needs justify; otherwise managed PaaS (Vercel, Render, Fly.io, Railway, Cloud Run, App Runner, ECS Fargate) reduce toil.

## Hosting quick guide
Static/Next frontend -> Vercel/Netlify/Cloudflare Pages. API containers -> Cloud Run/ECS Fargate/Fly/Render. Managed DB (RDS/Cloud SQL/Neon/Supabase) with backups and PITR. Object storage + CDN for assets. Secrets in provider secret store. DNS + TLS (auto-renewed), WAF/CDN in front for public apps.

## Production readiness checklist
- [ ] Health checks, graceful shutdown, resource limits, autoscaling rules
- [ ] Logging, metrics, tracing, alerts, on-call/runbook (see `error-handling-and-observability`)
- [ ] Backups + tested restore; migration + rollback plan
- [ ] Secrets managed and rotated; least-privilege IAM; security headers/TLS
- [ ] Load tested for expected peak; rate limits; CDN caching configured
- [ ] Cost budget and alerts set
- [ ] Docs: README, architecture, runbook, env var reference
