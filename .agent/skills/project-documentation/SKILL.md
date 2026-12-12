---
name: project-documentation
description: Writes clear technical documentation: README, setup guides, API docs (OpenAPI), architecture docs, ADRs, runbooks, code comments, changelogs, and onboarding docs. Use when the user asks for docs, a README, API documentation, handover, onboarding guide, or when finishing a feature or project that other developers must understand and run.
---

# Project Documentation

**Docs-as-code:** live in the repo, reviewed in PRs, updated with the change that makes them stale. Write for a new teammate with zero context.

## README.md (required, in this order)
1. **Name + one-line description + badges** (CI, version, license)
2. **Screenshot/GIF/demo link** (for UI)
3. **Features** (short)
4. **Tech stack**
5. **Quick start** (prerequisites with versions -> clone -> `cp .env.example .env` -> install -> migrate/seed -> run -> open URL). Must work copy-paste on a clean machine; verify it.
6. **Configuration:** table of env vars (name, description, required, example)
7. **Scripts/commands:** dev, build, test, lint, migrate
8. **Project structure** (tree with one-line explanations)
9. **Testing**, **Deployment**, **Contributing** (link to CONTRIBUTING.md), **License**, **Support/contacts**

## Other documents
- `docs/architecture.md`: context + container diagrams (Mermaid), data flow, key decisions (link ADRs).
- `docs/adr/NNNN-*.md`: decision records (see `system-architecture`).
- `docs/api/openapi.yaml`: source of truth for the API; include examples, error responses, auth scheme; render with Swagger UI/Redoc/Scalar.
- `docs/erd.md` + data dictionary (see `database-design`).
- `docs/runbook.md`: for each alert/incident: symptoms, impact, diagnosis steps, mitigation, rollback, owners/escalation.
- `CHANGELOG.md` (Keep a Changelog format: Added/Changed/Deprecated/Removed/Fixed/Security), generated from conventional commits where possible.
- `CONTRIBUTING.md`: workflow, branch/commit conventions, how to run tests, PR checklist, code style.
- `SECURITY.md`: how to report vulnerabilities.

## Code-level documentation
- Names and structure first; comments explain **why**, constraints, and non-obvious tradeoffs, not what the code literally does.
- Doc comments (JSDoc/TSDoc, docstrings, Javadoc) on public APIs, with params, returns, errors, and examples.
- Remove stale comments and commented-out code; `TODO(name, ticket)` instead of bare TODOs.

## Writing style
Active voice, short sentences, task-oriented headings, numbered steps for procedures, code blocks with language tags and runnable examples, consistent terminology, link instead of duplicating. Diagrams (Mermaid) where they replace paragraphs. Date or version-stamp anything that can rot.

## Checklist
- [ ] A new developer can run the project in < 15 minutes using only the README
- [ ] Every env var and external dependency documented
- [ ] API docs match actual behavior (validated in CI)
- [ ] Architecture decisions and runbooks exist and are linked from README
