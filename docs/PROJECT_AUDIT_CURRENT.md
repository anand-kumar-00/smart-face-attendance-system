# Current repository audit

Audit date: 2026-12-14 (source review; no hosted service or production database accessed)

This document records the first-stage audit requested by the project audit PDF. The PDF is the source of the requested sequence and acceptance criteria; the user's instruction is to execute those tasks in this repository. Findings below are verified against the local source where possible. Deployment observations are not treated as current facts without a live check.

## Architecture map

| Area | Files | Responsibilities |
| --- | --- | --- |
| Application/configuration | `backend/app/main.py`, `backend/app/core/config.py`, `backend/start.py` | FastAPI lifespan, MongoDB connection/index setup, configured admin bootstrap, middleware and environment validation. |
| Authentication | `backend/app/api/auth.py`, `backend/app/schemas/auth.py`, `backend/app/middleware/csrf.py` | Staff-only public signup, password login, HttpOnly cookie, JWT current-user lookup and token-version/role checks, CSRF. |
| Attendance data | `backend/app/api/routes/attendance.py`, `backend/app/schemas/attendance.py` | Owner-scoped CRUD for classes, students, sessions and migration; session totals and student summaries are updated transactionally. |
| Face data | `backend/app/api/routes/faces.py`, `backend/app/services/face_recognition.py`, `docs/BIOMETRIC_DATA.md` | Consent-gated enrollment, local template loading, owner-scoped recognition and deletion. LBPH/Haar does not implement liveness. |
| Persistence/limits | `backend/app/core/database.py`, `backend/app/middleware/rate_limit.py` | Async MongoDB lifecycle and shared production rate limiting. Attendance indexes are created from the attendance route module. |
| Frontend | `frontend/src/context`, `frontend/src/pages`, `frontend/src/services`, `frontend/src/routes` | Cookie-based auth, API client/CSRF, class/student/session management, camera recognition and local session lifecycle. |
| Deployment | `DEPLOYMENT.md`, `backend/HOST_CONFIG.template.md`, `frontend/vercel.json`, `frontend/netlify.toml`, `frontend/vite.config.js` | Host configuration and same-origin API proxy documentation/configuration. |

## Confirmed findings

| Priority | Finding | Evidence |
| --- | --- | --- |
| High | No backend role policy exists beyond authenticating a current user; all attendance and face routes depend on `get_current_user`. | `backend/app/api/auth.py`; every handler in `backend/app/api/routes/attendance.py` and `faces.py`. |
| High | Public registration correctly hardcodes `role: staff`; configured admin bootstrap is server-side. Role changes are checked against MongoDB and `token_version`. | `backend/app/api/auth.py`; `backend/app/main.py`. |
| High | There is no location collection, class location reference, geofence endpoint, proof store, or location audit trail. | No matching code/schema/routes found in backend. |
| High | All four attendance write routes (POST/PUT/DELETE sessions and POST migrate-local-storage) authorize only via user auth and owner filters; POST session has no location proof. | `backend/app/api/routes/attendance.py`, route definitions around lines 446, 518, 586 and 617. |
| High | Recognition validates owner scope but not active class/session/location; results are not persisted server-side and the browser marks matched roster students locally. | `backend/app/api/routes/faces.py`; `frontend/src/pages/Attendance.jsx`. |
| High | Scheduled sessions auto-start in the open Attendance page and stop/save without any server verification. | `frontend/src/pages/Attendance.jsx`, `checkSchedule`, `startSession`, `stopSession`. |
| Medium | Session records are validated against the owner's roster, duplicate IDs are rejected, and student summary updates use transactions. | `_validate_session_students`, `SessionCreate`, POST/PUT/DELETE session handlers in `attendance.py`. |
| Medium | MongoDB unique indexes protect user email, owner-scoped student IDs/codes/email/roll numbers, class/session IDs, and schedule keys. No location/proof indexes exist. | `_ensure_indexes` in `attendance.py`; face indexes initialized in `main.py`. |
| Medium | Location-sensitive privacy controls cannot exist yet; staff/admin responses currently have no location fields to leak. | Current response schemas and absent location API. |
| Medium | Class assignment is based on each account's owner scope; no administrator workflow can assign a room to a staff-owned class. | Class CRUD in `attendance.py`; `ClassCreate/Update/Response` schemas. |
| Medium | Face matching has no liveness detection; confidence/threshold behavior is configurable in the browser and LBPH is not spoof-resistant by itself. | `faces.py`, `face_recognition.py`, `Attendance.jsx`. |
| Low | Repository source inspection cannot establish deployed commit, CSRF/CORS behavior, cookie attributes at the host, Mongo persistence, or E2E success. | Requires hosting access and production smoke tests; no production access used in this audit. |

## Write and authorization surface

- Session create, update and delete are the direct attendance record writers. The local-storage migration endpoint can also upsert sessions and attendance records.
- Face recognition returns matches but frontend code applies them to the current roster as local state before session save.
- Student/class CRUD and face enrollment/deletion are authenticated and owner-scoped; there are no admin-only routes.
- Auth role data is sourced from MongoDB when each token is checked; public signup cannot choose a role.
- There are no location routes to inspect. No frontend role flag is currently used as an authorization check because the app has no admin UI.

## Test/deployment baseline and unresolved checks

The repository has backend tests under `backend/tests` and a Playwright production smoke spec under `frontend/tests`. A prior project audit reports 79 passed and one skipped backend test, but those historical results need to be re-run. No `backend/tests/conftest.py` is present; test fixtures are defined within test modules. Live production CSRF/CORS observations in the source audit PDF are historical and require current host access to verify.

## Release risk register after implementation

| Priority | Status | Risk or limitation | Evidence / follow-up |
| --- | --- | --- | --- |
| High | Implemented; needs real DB integration verification | Location proof consumption, revision invalidation, and session ledger writes rely on MongoDB transaction support. | `backend/app/api/routes/attendance.py` session create/update/delete handlers and `backend/app/services/geofence.py`; E2E needs configured MongoDB. |
| High | Environment verification blocked | Current hosted commit, CSRF/CORS, cookie flags, proxy, shared JWT/rate-limit storage, and database persistence are unverified. | No hosting access used. Updated `scripts/smoke_test.py` and deployment checklist provide the staging/production procedure. |
| High | Residual | GPS does not establish physical presence and can drift or be spoofed. | `docs/CLASSROOM_GEOFENCING.md`; stronger second factor could use rotating QR or trusted campus Wi-Fi/BLE. |
| Medium | Residual | LBPH/Haar has no liveness and has not been calibrated on a consented representative dataset. | `docs/BIOMETRIC_DATA.md`, `SECURITY_NOTES.md`; matches now require human roster confirmation. |
| Medium | Residual | Institutional retention periods for attendance history, location audit, consent metadata, and backups are not known and must be approved before production. | `docs/CLASSROOM_GEOFENCING.md`; no unsupported retention period or legal-compliance claim is asserted. |
| Medium | Residual | Existing legacy browser sessions cannot be proven location-verified; they remain in browser storage and are not imported. Existing MongoDB historical sessions remain unchanged and are labeled legacy by missing verification metadata. | `AttendanceDataContext.jsx`, `/migrate-local-storage`, and `docs/CLASSROOM_GEOFENCING.md`. |
| Low | Residual | No consented test subjects, representative camera dataset, or liveness vendor/model was available to evaluate false acceptance/rejection or spoof resistance. | Add a consented test protocol and measured operating threshold before raising recognition assurance. |

## Route and flow trace

- Signup/login/current user/logout/CSRF: `backend/app/api/auth.py`; signup assigns staff only, admin bootstrap lives in `backend/app/main.py`, and `get_current_user` checks MongoDB role plus token version on every request.
- Student/class CRUD: `/api/attendance/students*` and `/api/attendance/classes*` in `backend/app/api/routes/attendance.py`; authenticated owner filters protect records. Staff cannot set class location through these schemas; administrators use the dedicated assignment route.
- Face enrollment/deletion: `/api/faces/register`, `/api/faces/my-data`, and `/api/faces/{student_id}` in `backend/app/api/routes/faces.py`; consent and owner checks remain. Recognition is `/api/faces/recognize`, which now requires a class and current proof.
- Recognition: `frontend/src/components/camera/FaceCamera.jsx` polls; `frontend/src/pages/Attendance.jsx` restricts matches to the current roster and requires manual roster confirmation. Results alone do not write attendance.
- Manual and scheduled sessions: `Attendance.jsx` routes both paths through browser geolocation and server verification. A class switch discards proof; long sessions reverify; a failed refresh pauses marking and prevents saving.
- Attendance record writes: staff must create a server-side active session using a single-use proof. The active session binds the user, class, location, and revisions; start, re-verification, save, edits/deletes, and recognition validate it and its three-minute location freshness. `/api/attendance/migrate-local-storage` rejects sessions and nonempty attendance aggregates, closing the legacy import bypass.
- Admin location management: `/api/admin/locations*` and `/api/admin/classes/{class_id}/location` in `backend/app/api/routes/locations.py`; all use `require_admin`. Exact coordinates are only in administrator response schemas. Staff class responses include only a building/room label.
- Indexes/transactions: attendance indexes are in `attendance.py`; location, proof TTL, and audit indexes are in `locations.py`; student/session summary writes and proof consumption share transactions.

## Remaining tests and deployment verification

Added unit coverage includes Haversine distance, schema coordinate/radius validation, inside/outside/accuracy/stale GPS, user binding, proof replay/expiry, class/location revision invalidation, inactive rooms, and direct HTTP staff denial on admin location endpoints. The existing session suite now uses a proof-service test double to preserve transaction/accounting regressions. Remaining release tests include a real MongoDB-backed end-to-end test spanning admin location creation, assignment, GPS proof, manual and scheduled attendance, recognition, finalization, revision invalidation, and denied-write non-mutation; Playwright admin workflows and mocked browser geolocation states; staging CSRF/CORS/cookie/proxy/database smoke tests; and a representative consented biometric accuracy/liveness evaluation.

The Playwright suite requires the backend virtual environment and a reachable test MongoDB (`MONGODB_URI`) plus any configured bootstrap credentials. `MONGODB_URI` was not configured in this environment. Production smoke tests require externally supplied `FRONTEND_URL`, `BACKEND_URL`, and a staging smoke account. No production deployment or data change was made.

## Implementation sequence

1. Preserve existing cookie, CSRF, token-version and owner-scope behavior while introducing explicit reusable role dependencies.
2. Add validated admin-only classroom location CRUD, safe staff class response fields, audit records and indexes.
3. Add administrator class-to-location assignment with active-location validation and safe legacy behavior.
4. Add fresh GPS validation, server-side distance checks, single-use proof records and rate limiting.
5. Enforce proof at every attendance persistence and recognition path, and gate manual/scheduled starts in the UI.
6. Add an admin location interface, staff-safe statuses, and document LBPH limitations and privacy/operations decisions.
7. Run backend/frontend checks and document deployment verification steps. Production changes remain outside this repository task unless separately authorized.
