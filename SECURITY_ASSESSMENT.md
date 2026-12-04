# NetPulse security assessment

## Before Hands-on 9

| Area | Assessment before this lab |
| --- | --- |
| Authentication and authorization | Confirmed missing: device and analytics routes had no identity or role checks. |
| Validation | Already protected by Pydantic for device inputs; login required its own validation. |
| SQL queries | Already protected using SQLAlchemy bound queries. |
| XSS | React escapes rendered device values; continue to avoid unsafe HTML. |
| Error handling and logging | Existing handlers avoid exception details and sensitive request fields; login needed safe errors. |
| Secrets | Requires care: credentials and signing keys must remain local and uncommitted. |
| CORS | Requires review and restriction to the actual local frontend origins. |

## Controls added

- Separate user records hold unique usernames, Argon2 password hashes, active
  state and an `admin` or `viewer` role. Login and profile responses never
  return hashes. Seed passwords are supplied locally through ignored `.env`.
- Login issues signed HS256 JWTs that expire after 30 minutes. Protected routes
  validate signatures and required claims, then check the current user's role
  and active status in the database on each request. Failed authentication is
  generic; viewers receive 403 for admin-only writes.
- React keeps the token in memory, sends it in the Authorization header, hides
  admin controls from viewers and clears the session on logout or a 401.
- Local React origins are explicitly allowed by CORS. Responses have
  `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy` headers.
  Login validation does not echo supplied credentials. Request logging avoids
  bodies, credentials, tokens and query strings.
- Existing Pydantic input validation, SQLAlchemy bound queries and React's
  escaped rendering remain in use. Existing device and alert records are not
  replaced when the users table is created.

## Limitations

This is a local learning exercise, not a production security design. HTTP does
not protect credentials or tokens in transit; use HTTPS in deployment. Add
rate limiting/lockouts, MFA, password reset and an appropriate account-management
process before real use. Tokens are bearer credentials: logging out clears the
browser copy but does not revoke a copied token; it remains valid until expiry
unless the account is deactivated or the signing key changes. There are no
refresh tokens or token-revocation list. Manage production signing keys using
a secret manager and review origins, access logs, CSP and deployment security.
The separate Django demo has its own settings and authentication.

## Verification

The backend tests exercise anonymous, viewer and admin permissions, invalid,
expired and tampered tokens, disabled/deleted users, safe login responses,
security headers, CORS, seed idempotency and existing functionality. Frontend
production build and the independent Django tests also passed. Both roles,
registration, status change, logout, refresh and mobile login were checked
in a browser against a separate test database. Screenshot evidence and results
are in [evidence/hands-on-9/](./evidence/hands-on-9/). The learner must set
private passwords locally and seed the actual demo users; see the root README.
Do not include passwords, tokens or local databases in screenshots or submissions.
