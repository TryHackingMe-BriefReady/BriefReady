---
name: git-and-code-review
description: Defines the team workflow for version control and code review: branching strategy, Conventional Commits, small PRs, PR templates, review checklists, semantic versioning, and changelogs. Use whenever committing, creating branches or pull requests, reviewing code or a diff, writing commit messages, resolving conflicts, releasing, or asked how to collaborate with git.
---

# Git & Code Review

## Branching
- Default: **trunk-based development** with short-lived branches (< 2 days) merged to `main` via PR; use feature flags for unfinished work. For scheduled releases use Git Flow-lite (`main` + `release/x.y`) only if needed.
- `main` is always deployable and protected: required reviews, required passing CI, no force-push, linear history (squash or rebase merge).
- Branch names: `feat/<ticket>-short-desc`, `fix/<ticket>-...`, `chore/...`, `docs/...`, `refactor/...`.

## Commits (Conventional Commits)
```
<type>(<scope>): <imperative summary, <= 72 chars>

<body: what and why, not how>

BREAKING CHANGE: <description>   # when applicable
Refs: #123
```
Types: `feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert`. One logical change per commit; commit early and often locally, tidy before PR (`rebase -i`). Never commit secrets, build outputs, or large binaries; keep a solid `.gitignore`.

## Pull requests
- **Small** (aim < 400 changed lines), focused, and self-reviewed first.
- Template:
```
## What & why
## How (key decisions, tradeoffs)
## Screenshots / recordings (UI)
## Testing done (automated + manual)
## Risks / rollout / rollback
## Checklist: tests, docs, migrations, a11y, security
Closes #ticket
```
- Draft PRs for early feedback. CI must be green before requesting review. Link the issue.

## Reviewing code (as reviewer)
Review in this order:
1. **Correctness & requirements:** does it do what the ticket says, edge cases, concurrency?
2. **Design:** fits architecture, appropriate abstractions, no duplication, no over-engineering.
3. **Security & privacy:** validation, authZ, secrets, injection (see `security-checklist`).
4. **Tests:** meaningful, cover failure paths.
5. **Performance & data:** N+1, indexes, migrations safe, unbounded loops/results.
6. **Readability & maintainability:** naming, small functions, comments explain *why*, dead code removed.
7. **Operability:** logging, metrics, config, feature flag, rollback.
8. **Style:** leave to linters/formatters; do not bikeshed.

Feedback etiquette: critique code, not people; ask questions; explain reasoning; label severity (`blocker`, `suggestion`, `nit`); approve when only nits remain; respond within one business day.

## As author
Respond to every comment (fix or discuss); don't force-push over reviewed history without noting it; re-request review; keep scope creep out (open follow-up issues).

## Releases & versioning
**SemVer:** MAJOR (breaking), MINOR (feature), PATCH (fix). Tag releases (`v1.4.2`), generate `CHANGELOG.md` from conventional commits (release-please, semantic-release, changesets), keep release notes user-facing, and know the rollback procedure.

## Handy practices
`git pull --rebase`, `git commit --fixup` + `rebase --autosquash`, `git bisect` to find regressions, `git stash`, `git revert` (not reset) for shared history, pre-commit hooks (Husky/lefthook: lint, format, secret scan, commit-msg lint).
