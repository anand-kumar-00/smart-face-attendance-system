# Security notes

## Implemented controls

- bcrypt password hashes; JWTs use HS256 signature validation and expiry, with `token_version` for password-reset revocation.
- Generic login failure text; public signup always assigns the `staff` role. Admin creation and password recovery are server-side commands.
- Production startup checks enforce a long non-placeholder JWT secret, non-local Mongo host, one exact HTTPS `CLIENT_URL`, and explicit `FACE_TEMPLATE_DIR`.
- Production CORS returns only the exact configured client origin; API docs are off unless `ENABLE_API_DOCS=true`.
- Configurable in-memory rate limits cover login, public signup, face enrollment, and recognition. Limits are per process and reset on restart; use a shared gateway/limiter for multi-instance deployments.
- Face templates are outside static routing, access is authenticated, and enrollment requires a recorded consent flag.
- JWT remains in browser `localStorage` (`authToken` and `authUser`), which is exposed to same-origin script execution. An HttpOnly cookie migration is deferred; it needs coordinated cookie CSRF protections, CORS credentials, login/logout changes, and frontend auth bootstrap changes.

## Dependency audit status

`npm audit` reported **0 vulnerabilities across 86 frontend dependencies**. `pip-audit` reported **no known vulnerabilities** for the pinned direct backend requirements and the installed backend environment. The environment audit initially found advisories against `setuptools==65.5.0`; the local venv was upgraded to `setuptools==84.2.1`, then re-audited clean. Backend runtime direct dependencies and frontend manifest dependencies are pinned to exact versions.

## Remaining risks and review items

- Rate limiting is process-local; deploy a shared limiter or gateway policy for multiple workers/instances.
- The encrypted face archive passphrase must be managed and rotated outside this repository. Restore scripts replace files in the destination directory; rehearse only in an isolated target.
- Retention cleanup currently uses template file modification time because the existing template format has no enrollment timestamp. Review policy before scheduling.
- Server-side admin commands accept passwords of at least 10 characters; choose a longer, unique passphrase for production administrators.
- Biometric legal basis and consent language require jurisdiction-specific review; see `docs/BIOMETRIC_DATA.md`.
- Host storage, TLS, Atlas network restrictions, DNS, and post-deploy checks remain infrastructure tasks.
