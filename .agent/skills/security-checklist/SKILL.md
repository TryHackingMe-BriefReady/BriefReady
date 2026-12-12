---
name: security-checklist
description: Applies secure-development practices based on OWASP Top 10 and ASVS: input validation, injection/XSS/CSRF/SSRF prevention, secrets management, security headers, dependency scanning, encryption, rate limiting, and security review before release. Use for any code touching user input, auth, files, payments, personal data, third-party integrations, or when asked to review, harden, or audit an application.
---

# Security Checklist (OWASP-aligned)

Security is a design property, not a final step: threat-model early, automate checks in CI, review before release.

## Threat model (lightweight STRIDE)
For each feature: assets, entry points, trust boundaries, and threats: Spoofing, Tampering, Repudiation, Information disclosure, Denial of service, Elevation of privilege. Record mitigations.

## OWASP Top 10 -> practical controls
1. **Broken access control:** deny by default; server-side checks on every request; scope data by owner/tenant; no trust in client-supplied IDs/roles (see `authentication-authorization`).
2. **Cryptographic failures:** TLS everywhere (HSTS); encrypt sensitive data at rest; use vetted libs (libsodium, platform crypto), AES-GCM/ChaCha20, never roll your own; no secrets in code; hash passwords with Argon2id.
3. **Injection (SQL/NoSQL/OS/LDAP):** parameterized queries only; never concatenate into shells; avoid `eval`; allow-list inputs for dynamic identifiers (sort columns, table names).
4. **Insecure design:** threat model, abuse cases, rate limits, secure defaults.
5. **Security misconfiguration:** no default creds, disable debug in prod, minimal permissions, harden containers (non-root, read-only FS, minimal base images), restrict CORS to explicit origins.
6. **Vulnerable/outdated components:** lockfiles, `npm audit`/`pip-audit`/`OSV-Scanner`, Dependabot/Renovate, SBOM, pin and review new dependencies, remove unused ones.
7. **Identification & authentication failures:** MFA option, secure sessions, throttling, safe recovery flows.
8. **Software & data integrity failures:** signed artifacts, protected CI/CD (least-privilege tokens, branch protection, required reviews), verify webhook signatures, avoid unsafe deserialization.
9. **Logging & monitoring failures:** log auth events and access denials; alert on anomalies; no sensitive data in logs.
10. **SSRF:** allow-list outbound hosts for user-supplied URLs, block internal/metadata IP ranges (169.254.169.254), disable redirects or revalidate.

## Web-specific
- **XSS:** contextual output encoding (frameworks do by default; avoid `innerHTML`/`dangerouslySetInnerHTML`), sanitize rich text with DOMPurify, strict **CSP** (no `unsafe-inline` if possible).
- **CSRF:** SameSite cookies + anti-CSRF tokens for cookie auth.
- **Headers:** `Content-Security-Policy`, `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, frame protections (`frame-ancestors`). Use `helmet` or equivalent.
- **CORS:** explicit origin allow-list; never `*` with credentials.
- **Uploads:** validate content type by magic bytes, cap size, store outside web root/in object storage with random names, serve from a separate domain/CDN with `Content-Disposition`.
- **Open redirects & clickjacking:** validate redirect targets; set `frame-ancestors`.
- **Rate limiting & abuse:** per IP/user/endpoint, stricter on login, signup, password reset, search; bot protection when needed.

## Secrets management
Never commit secrets (pre-commit scanning: gitleaks/trufflehog). Use env vars from a secret manager (Vault, AWS/GCP/Azure secret stores, GitHub Actions secrets); rotate regularly and on exposure; separate secrets per environment; least-privilege API keys. If a secret leaks, **rotate first**, then clean history.

## Data protection & privacy
Collect the minimum; classify data; encrypt PII; mask in logs and UIs; define retention and deletion; honor access/erasure requests (GDPR/CCPA); data processing agreements for vendors; PCI: use hosted payment fields (Stripe etc.) so card data never touches your servers.

## Automated security pipeline (CI)
SAST (CodeQL, Semgrep), dependency scan, secret scan, container/IaC scan (Trivy, Checkov), DAST on staging (OWASP ZAP), and periodic third-party pen test for sensitive products.

## Pre-release security review
- [ ] All inputs validated server-side; outputs encoded
- [ ] AuthN/AuthZ tested including negative cases and cross-tenant access
- [ ] Secrets absent from repo/logs/client bundles
- [ ] Dependencies scanned, no critical/high unresolved
- [ ] Security headers, TLS, CORS, cookie flags verified
- [ ] Rate limits and error messages reviewed (no enumeration, no stack traces)
- [ ] Backups, logging, alerting, and incident contact in place
