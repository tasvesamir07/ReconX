# ReconX Security Model

## Defense-in-Depth Controls

1. **Dual-Control Scope Governance**
   - Organizations/Analysts submit target domain scopes (`AuthorizationRequest`).
   - Compliance Moderators review and approve domains into `ApprovedAsset`.
   - Separation of Duties prevents Moderators and Super Admins from launching scans.

2. **Deterministic Policy & SSRF Guard (`backend/app/services/policy_engine.py`)**
   - Every target URL is canonicalized, DNS-resolved, and checked against RFC 1918, loopback, link-local, and cloud metadata (`169.254.169.254`) IP ranges before any network request is made.

3. **Authentication, Sessions & CSRF**
   - Argon2id password hashing (`argon2-cffi`).
   - Account lockout after `LOGIN_MAX_FAILED_ATTEMPTS` failed logins.
   - `HttpOnly` session cookies + `X-CSRF-Token` validation on state-changing requests.

4. **Production Startup Guardrails (`Settings.validate_production_config`)**
   - When `APP_ENV=production`, startup is refused if `APP_SECRET_KEY` is the development default, `SEED_DEMO_DATA=true`, or `SESSION_COOKIE_SECURE=false`.
