# Final presentation checklist

## Before presentation day

- [ ] Use a test account and fictional class/student details; do not put real student data on screen.
- [ ] Confirm backend `/api/health` returns HTTP 200 and `database: connected`.
- [ ] Sign in and reload a protected page to confirm the session survives refresh.
- [ ] Confirm the account owns at least one class and one student.
- [ ] Confirm face enrollment is enabled, consent is recorded, MongoDB access is restricted, and template backups and retention are configured.
- [ ] Ask the test participant for consent; test camera permission and lighting in the same room/device.
- [ ] Run through attendance, save, history/report, and logout once before presenting.
- [ ] Deploy the current backend to the verified Render service, then confirm `/api/auth/csrf` returns HTTP 200. Its health endpoint currently reports MongoDB connected, but its CSRF route currently returns 404.
- [ ] After deploying the backend, verify a CORS preflight from `https://smart-face-attendance-system.netlify.app` succeeds with credentials and `X-CSRF-Token`.
- [ ] Deploy the updated Netlify/Vercel proxy config and verify `/api/auth/csrf` through the public frontend before presenting.
- [ ] If using deployment, confirm the newest backend/frontend versions and required environment settings are live. Never put credentials in slides or source files.
- [ ] Keep a clearly labeled recording or screenshots only if you captured them from a real run; do not imply a recording is live.

## Live demonstration

- [ ] Introduce the manual attendance problem and the project scope.
- [ ] Explain React, FastAPI, MongoDB, and OpenCV LBPH accurately.
- [ ] Sign in with the authorized test account.
- [ ] Show dashboard, class, and student records.
- [ ] Show face enrollment only with participant permission.
- [ ] Start attendance, review any match, and use manual correction if needed.
- [ ] Stop and save the session; open history or reports to confirm it appears.
- [ ] Sign out and show protected-route behavior.
- [ ] State limitations: no liveness detection, possible recognition error, and persistent private face storage requirement.

## Backup checklist

- [ ] If camera matching fails, mark the consenting test participant manually and call it the manual fallback.
- [ ] If backend/database is down, do not claim data saved. Show a labeled recording or explain the architecture from source.
- [ ] If production Redis is down, do not bypass rate limiting; explain that the backend is configured to fail closed.
- [ ] If the network is down, use a pre-captured, clearly labeled recording or source walkthrough. Local frontend alone cannot prove MongoDB persistence.
- [ ] Keep the demo script and architecture explanation available offline.
