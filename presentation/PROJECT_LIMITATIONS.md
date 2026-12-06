# Project limitations and verification status

## Known product limitations

- Face matching uses OpenCV Haar detection and LBPH, a classical computer-vision method. It is sensitive to lighting, pose, camera quality, and enrollment image quality; a wrong match is possible.
- There is no liveness or anti-spoofing detection. A face result is assistance, not proof of presence. Staff should review results.
- Enrollment accepts one detected face per submitted image and stores a normalized crop template. The project does not claim calibrated confidence or identity assurance.
- Face templates are files on backend storage, separate from MongoDB. A non-persistent host filesystem can lose them on restart or deploy. The private directory needs access controls, backup, and an approved retention policy.
- The frontend checks schedules while the Attendance page remains open. It is not a background scheduler when the browser is closed.
- Public signup creates staff accounts. A configured administrator is created on backend startup, but staff and admin currently receive the same application API permissions and there is no distinct admin UI.
- Deleting a student removes the student profile and face template, while saved attendance session records remain as historical records. A class with attendance history is now protected from deletion to avoid orphaning those records.
- MongoDB transactions require a deployment that supports transactions. Atlas is the documented target; a standalone local MongoDB setup may not support this session workflow.
- Production expects a same-origin `/api` proxy, an exact HTTPS `CLIENT_URL`, TLS Redis, MongoDB, and private persistent face storage.

## Verification performed on 2026-12-06

- Backend: `py -3.11 -m pytest -v` — 79 passed, 1 skipped. The skipped test checks private file permissions not available on this Windows filesystem. Tests use mocks for database and Redis behavior; this is not a live service integration test.
- Backend: `py -3.11 -m compileall -q app tests` — passed.
- Backend: `py -3.11 -m pip check` — no broken requirements.
- Frontend: `npm ci` — passed; npm reported 0 known vulnerabilities across 55 installed packages.
- Frontend: `npm run build` — passed with a temporary placeholder HTTPS `SITE_URL` used only for the build check. Set the real domain before deployment.
- Frontend: `npm run test:e2e` stopped at backend startup because `MONGODB_URI` is not configured in this workspace; no browser tests ran. Rerun after providing a reachable MongoDB URI and installing the Playwright browser.
- `git diff --check` — passed with Git line-ending conversion warnings only.
- The previous configured Render hostname returned HTTP 404 with `X-Render-Routing: no-server`. The verified active service URL is `https://smart-face-attendance-system-9uuj.onrender.com`; its `/api/health` returns HTTP 200 and reports MongoDB connected. Its `/api/auth/csrf` currently returns HTTP 404 from Uvicorn, so the deployed backend does not yet provide the login flow expected by the current frontend. A request from the supplied Netlify origin currently gets no `Access-Control-Allow-Origin` header and preflight returns HTTP 400, even after `CLIENT_URL` was updated. Netlify and Vercel config now target the active service, but this local proxy change has not been deployed or verified from the public frontend. Deploy the current backend before relying on login, then verify CSRF and CORS.

## Unverified features and deployment risks

- Live login, CRUD persistence, attendance writes, face enrollment/matching, and report retrieval against the actual deployed services.
- Production cookie/proxy behavior between the real frontend and backend domains.
- Redis connectivity, multi-worker rate-limit behavior, MongoDB backups, and persistent face-template storage on the selected host.
- Browser E2E flow after providing the required local MongoDB configuration.
- The production `SITE_URL`, deployed secret configuration, and test/admin accounts have not been supplied or verified.
- Biometric consent and retention rules need review for the jurisdiction and institution.
