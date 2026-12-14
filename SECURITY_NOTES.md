# Security notes

## Controls present in the current code

- Passwords are hashed with bcrypt. Access tokens are signed with HS256, expire, and are checked against the user's current role and token version in MongoDB.
- Browser login uses an HttpOnly `attendance_session` cookie. The frontend does not keep JWTs in localStorage or sessionStorage; old auth keys are removed during startup.
- State-changing browser requests use a signed double-submit CSRF token. Production cookies are Secure and SameSite=Lax; credentialed CORS is restricted to the configured production `CLIENT_URL`.
- Public signup always creates a `staff` account. The configured administrator is bootstrapped at backend startup. Admin-only classroom location CRUD, assignment, exact-coordinate responses, and audit APIs use a reusable backend role dependency that reads the current MongoDB user. The admin UI route guard is a usability control; backend RBAC remains authoritative.
- Student, class, and session endpoints filter records by the authenticated owner's ID. Unique MongoDB indexes protect owner-scoped student identifiers and scheduled session keys.
- MongoDB is required at startup. Production also requires a TLS Redis URL; when Redis rate limiting is unavailable, sensitive requests fail with HTTP 503 rather than switching to local memory.
- Face enrollment requires consent and can be disabled in production. Templates are private files outside the static frontend and are loaded by the backend face service.
- Each staff attendance write and recognition request is bound to a fresh server-validated classroom proof. Proofs are short-lived, hashed at rest, single-use for session persistence, and invalidated when a class assignment or location changes. Browser geofencing does not prove physical presence.
- Production API documentation is disabled unless explicitly enabled. Security response headers are added by the application.

## Verification performed for this project review

- `npm ci` completed and reported zero known vulnerabilities across the 55 installed frontend packages.
- Backend pytest, Python compilation, and `pip check` passed. These checks do not establish that a live Atlas, Redis service, or hosted deployment is correctly configured.
- No `pip-audit` run or live penetration test was performed as part of this review.

## Known security and operations limits

- The face matcher is OpenCV LBPH with a Haar cascade, not a liveness detector. A photo or spoofing attempt is not prevented by the current recognition flow; a person should review results. Confidence settings have not been calibrated against a consented representative dataset.
- Location is not liveness: indoor GPS may drift and browser coordinates can be manipulated on compromised devices. Consider a rotating, short-lived QR challenge or trusted campus Wi-Fi/BLE as an additional factor.
- Legacy browser attendance sessions and student attendance aggregates are not migrated into MongoDB because they cannot satisfy location verification. The browser keeps deferred session data for manual reconciliation; historical MongoDB records are left untouched.
- Attendance and location audit retention periods require an institutional decision before production use. No legal compliance claim is made. Consult institutional privacy/legal and IT owners about consent/notice, retention, backup controls, and incident response.
- Face templates are stored as files on the backend volume. Losing an ephemeral volume loses templates even if MongoDB records remain. Back up and restrict the volume, set a retention policy, and obtain appropriate consent.
- Development mode can use an in-process rate limiter and a generated per-process JWT secret. Use the production configuration and shared TLS Redis service for deployment.
- The production configuration validates required secret presence and URL shapes, but does not prove the MongoDB host is Atlas or test external network restrictions.
- TLS termination, proxy behavior, actual deployment environment variables, managed-service backups, and biometric legal requirements need separate operational verification.
- See `docs/BIOMETRIC_DATA.md` for biometric data handling notes.
