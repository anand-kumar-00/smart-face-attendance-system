# Final project audit

Review date: 2026-12-07. Existing uncommitted repository changes were present before this review and were preserved. No secrets or `.env` contents were read into the report.

## Health assessment

The application code has a coherent React/FastAPI/MongoDB structure. Authentication, owner-scoped CRUD, attendance consistency, face processing, and rate-limit behavior have meaningful automated backend coverage. The frontend production build succeeds. The verified Render service reports MongoDB connected, but it does not currently expose the CSRF endpoint required for login. The repository proxy config now points to this service; that config has not been deployed to Netlify or Vercel.

## Findings by severity

### CRITICAL

None confirmed in the repository checks performed.

### HIGH

- **Login is blocked by the deployed backend version.** The configured Render hostname returned HTTP 404 with `X-Render-Routing: no-server`. The active service URL was obtained from Render and verified: `/api/health` returns HTTP 200 with `database: connected`, while `/api/auth/csrf` returns HTTP 404 from Uvicorn. A request from the supplied Netlify origin still receives no `Access-Control-Allow-Origin`, and preflight returns HTTP 400 even after `CLIENT_URL` was updated. The Netlify and Vercel proxy targets now point to the active service, but the latest backend release must be deployed before login can work; recheck CSRF and CORS afterward.
- **Browser end-to-end verification is blocked by missing local database configuration.** Playwright started the backend process, but startup stopped because `MONGODB_URI` is not configured in this workspace. The browser tests did not run. Use a reachable test database and the required services to complete them.

### MEDIUM

- **Fixed: biometric data deletion route ordering.** `/faces/my-data` was declared after `/faces/{student_id}` and could be treated as a student ID. The static route now comes first, with a regression test.
- **Fixed: class deletion could orphan attendance history.** Class deletion now returns HTTP 409 when saved sessions refer to that class. A regression test protects the historical records.
- **Fixed: Windows Playwright backend launch.** The backend interpreter path now uses Windows separators. The suite proceeds to the expected missing-Mongo startup limitation.
- **Face recognition has no liveness detection.** LBPH may make false matches and does not prevent photo spoofing. Human review is needed.
- **Admin and staff do not have separate application permissions.** Both roles can use the same protected API operations; the configured admin is not a distinct management console.
- **Face templates are sensitive MongoDB records.** Protect database access and backups, and enforce the approved retention and consent policies.

### LOW

- **Test warnings remain.** pytest reports an unset `pytest-asyncio` fixture loop scope and a dependency deprecation warning. They did not fail the suite.
- **Git reports line-ending conversion warnings** for two already modified files; `git diff --check` passes.

## Verification evidence

- Backend: 79 passed, 1 skipped; compilation passed; `pip check` reports no broken requirements.
- Frontend: `npm ci` passed and npm reported zero known vulnerabilities among 55 installed packages. Production build passed with a temporary build-only `SITE_URL`.
- Frontend E2E: not completed because backend startup requires `MONGODB_URI`; no browser tests ran.
- Live Render health check: HTTP 200, application reports production and MongoDB connected. Live CSRF check: HTTP 404. CORS preflight from the supplied frontend origin: HTTP 400, with no `Access-Control-Allow-Origin`.
- Live Redis, camera, authentication cookies, frontend proxy after deployment, and persistence across a backend restart were not verified.

## Presentation recommendation

Use a dedicated test account and fictional records. Before presenting, verify `/api/health`, login, one class/student, face enrollment with consent, one attendance save, and history display. If the hosted service is unavailable, use an honestly labeled recording or source walkthrough and do not claim that a database write or face match happened live.
