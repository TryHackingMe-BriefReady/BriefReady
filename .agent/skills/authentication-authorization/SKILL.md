---
name: authentication-authorization
description: Implements secure authentication (passwords, sessions, JWT, OAuth2/OIDC, SSO, MFA) and authorization (RBAC/ABAC, ownership checks, multi-tenancy). Use when adding login, signup, password reset, social login, API keys, roles/permissions, protected routes, admin areas, or anything involving user identity and access control.
---

# Authentication & Authorization

**Prefer a proven provider/library** (Auth.js/NextAuth, Clerk, Auth0, Supabase Auth, Firebase Auth, Keycloak, Cognito, Passport, Django auth, Spring Security) over custom crypto. If building custom, follow everything below.

## Authentication
**Passwords**
- Hash with **Argon2id** (or bcrypt cost >= 12 / scrypt). Never MD5/SHA-1/plain SHA-256, never reversible encryption.
- Enforce minimum length 12 (NIST: length over complexity), check against breached-password lists (HIBP k-anonymity), allow paste/password managers, no forced periodic rotation.
- Uniform error "Invalid email or password" (no user enumeration); same for password-reset requests.
- Rate-limit and lock/slow down repeated failures; add CAPTCHA only after abuse signals.

**Sessions vs tokens**
- Web apps: **server-side sessions** or signed session cookies: `HttpOnly; Secure; SameSite=Lax/Strict`, rotate ID on login, expire idle + absolute, invalidate on logout/password change.
- APIs/mobile: short-lived **access token** (5-15 min JWT) + rotating **refresh token** (stored hashed server-side, revoke on reuse detection). Verify `alg`, `iss`, `aud`, `exp`; use asymmetric keys (RS256/EdDSA) when multiple services verify; never store JWTs in localStorage for browser apps.
- JWTs are not revocable by default; keep payload minimal (sub, roles/tenant), never secrets/PII.

**OAuth2 / OIDC**
- Use **Authorization Code + PKCE** for SPAs/mobile/web. Do not use implicit or password grant. Validate `state` and `nonce`; exact-match redirect URIs.
- Link social accounts by verified email carefully to avoid account takeover.

**MFA & recovery:** TOTP/WebAuthn (passkeys preferred) over SMS; one-time recovery codes (hashed); password reset tokens are random, single-use, short-lived (<= 1h), stored hashed; email verification before sensitive actions.

**CSRF:** required for cookie-based auth: SameSite + CSRF token (double submit or synchronizer) on state-changing requests.

**API keys / service-to-service:** random 32+ bytes, store hash only, show once, scoped permissions, rotation and revocation, prefix for identification. Use mTLS or signed tokens between services.

## Authorization
- **Deny by default.** Check authorization on the **server for every request**, never only in the UI.
- Model: **RBAC** for coarse roles (admin, editor, viewer); add **ABAC/policies** or relationship checks for fine-grained rules ("user can edit only their own project"). Libraries: CASL, Casbin, OPA, Cerbos, Oso.
- **Prevent IDOR/BOLA:** always scope queries by owner/tenant (`WHERE id = ? AND tenant_id = ?`); never trust IDs from the client.
- Centralize policy in one layer (middleware/guard/policy objects), not scattered `if` statements.
- **Multi-tenancy:** tenant id on every row (and enforced via repository defaults or Postgres Row-Level Security); include tenant in token/session; test cross-tenant access explicitly.
- Principle of least privilege for roles, DB users, cloud IAM, and API scopes.
- Audit log security-relevant events (login, failed login, role change, password reset, data export) with actor, time, IP, target.

## Frontend counterpart
Route guards and conditional UI are UX only. Handle 401 (redirect to login, refresh token once) and 403 (show forbidden page) distinctly. Don't expose roles logic that reveals sensitive internals.

## Test cases to always write
Unauthenticated -> 401; wrong role -> 403; other user's resource -> 404/403; expired/tampered token rejected; refresh token reuse revoked; brute-force throttled; logout invalidates session; password reset token single-use.
