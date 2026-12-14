# Local run guide

The backend uses MongoDB Atlas for persistent application records. Configure
network access and database credentials in MongoDB Atlas before starting the
backend. Never commit the MongoDB credentials or URI.

## 1. Start the backend on Windows

From the repository root in PowerShell:

```powershell
cd backend
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Set `MONGODB_URI` and `MONGODB_DATABASE` in `backend/.env`. The health endpoint
is `http://127.0.0.1:8000/api/health`; it performs a live MongoDB ping.

## 2. Start the frontend

Open a second PowerShell window:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. Vite forwards the same-origin `/api` path to
`http://127.0.0.1:8000/api`, so browser cookies work without exposing a JWT to
frontend JavaScript.

## 3. Create an administrator

Before starting the backend, set `ADMIN_EMAIL`, `ADMIN_NAME`, and
`ADMIN_PASSWORD` in `backend/.env`. Use a unique password with at least 10
characters. The backend creates this admin on startup and stores only its
password hash. Public signup creates staff accounts only.

The admin CLI cannot create or reset users directly. Configure the initial
admin before startup; the backend synchronizes that account in MongoDB.

## 4. Database and biometric storage

Application records persist in MongoDB and should be covered by Atlas backup
and restore procedures. Face templates are sensitive biometric-derived data
stored in the MongoDB `face_templates` collection. Restrict database access,
include this collection in protected backups, and review consent and retention
requirements before enabling face enrollment.

## 5. Deploy the MongoDB backend with the frontend

A deployed frontend must use a reachable backend. Deploy this backend code,
configure MongoDB Atlas, and proxy the frontend's same-origin `/api` path to the
backend. Production builds reject absolute API URLs because cross-site cookie
behavior is blocked by some browsers and hosting configurations.

On the backend host, configure:

- `APP_ENV=production`
- `MONGODB_URI` with the Atlas SRV URI
- `MONGODB_DATABASE=smart_face_attendance`
- `JWT_SECRET` with at least 32 random characters
- `CLIENT_URL` as the exact HTTPS frontend origin
- `ADMIN_EMAIL`, `ADMIN_NAME`, and `ADMIN_PASSWORD`
- `ENABLE_FACE_ENROLLMENT=true` to allow student face enrollment
- Optional `RATE_LIMIT_REDIS_URL` as a TLS `rediss://` URL stored in the host's secret manager
- `RATE_LIMIT_LOGIN` and `RATE_LIMIT_SENSITIVE` as count/period values

Authentication uses a host-only `attendance_session` cookie scoped to `/api`.
`APP_ENV=production` makes it Secure; it is always HttpOnly and SameSite=Lax,
with expiration matching `JWT_ACCESS_TOKEN_MINUTES`. No cookie domain setting is
used, so the browser binds it to the API host. `CLIENT_URL` must be the one exact
HTTPS frontend origin, and that frontend must proxy `/api/*` to this backend.
The API issues a signed, JavaScript-readable CSRF cookie and requires its value
in `X-CSRF-Token` on login, signup, logout, and authenticated state-changing API
requests. The frontend sends credentials automatically. There are no new
authentication environment variables; cookie security follows `APP_ENV` and
expiration follows `JWT_ACCESS_TOKEN_MINUTES`.

When `RATE_LIMIT_REDIS_URL` is configured, production uses that shared Redis
service and requires its TLS endpoint (`rediss://`) to respond to a ping.
Otherwise, production uses an atomic MongoDB sliding-window limiter in the
existing database. Both backends are shared across service replicas and fail
closed: a storage failure prevents startup or returns HTTP 503 for protected
requests. Production never falls back to process-local rate limits. Local
development can omit `RATE_LIMIT_REDIS_URL` and uses the process-local limiter
for that single development process. Every backend replica must use the same
`JWT_SECRET`; the limiter uses it to create stable, non-reversible keys from
client address and route. Do not commit the secret or print it in startup logs.

The current backend release must be deployed for these settings to take effect.
Use the normal platform worker and replica configuration; all workers share the
MongoDB database. At startup each worker loads the normalized face templates
from the `face_templates` collection into its in-memory matcher. Face data
therefore survives backend restarts without a persistent application disk.
The deployment does not import old filesystem templates. On startup, students
marked registered without a MongoDB template are reset to unregistered and
their old consent markers are cleared; obtain consent and enroll them again.
Keep `ENABLE_FACE_ENROLLMENT` disabled until this backend release is deployed
and MongoDB persistence and backups have been verified.

## 6. Verification

- Backend tests: `python -m unittest discover -s tests -v` from `backend/`.
- Frontend tests: `npm run test:e2e` from `frontend/`.

## 7. Render backend configuration

Create a Render **Web Service** from this repository with:

- Root directory: `backend`
- Runtime: Python 3.11
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/api/health`

Set the production environment variables listed above in the Render dashboard;
do not put credentials in this repository. Face templates are persisted in
MongoDB Atlas, so no Render persistent disk is required. Before enabling
enrollment, verify database access controls, backups, and the approved consent
and retention policies.

## 8. Netlify frontend configuration

Create a Netlify **Static Site** from this repository with:

- Base directory: `frontend`
- Build command: `npm run build`
- Publish directory: `dist`
- Build environment: `SITE_URL` set to the deployed HTTPS frontend origin and
  `VITE_API_BASE_URL=/api`

The checked-in Netlify redirect proxies `/api/*` to
`https://smart-face-attendance-system-9uuj.onrender.com/api/:splat` and sends
other paths to `index.html`. The Vercel rewrite uses the same verified Render
service. If the Render service URL changes, update both proxy targets before
building and deploying. The proxy provides the same-origin API path, so the
backend `CLIENT_URL` must still match the exact frontend origin.

Historical live check on 2026-12-07 (not re-verified during the 2026-12-14 source change): this Render service returned HTTP 200 from
`/api/health` and reports `database: connected`. However,
`/api/auth/csrf` returns HTTP 404 from the running Uvicorn service. The current
repository backend defines this route, so the deployed backend does not yet
serve the login flow expected by this frontend. Deploy the current backend
release, then verify `/api/auth/csrf`, authentication, and the frontend proxy
before presenting. A request from the supplied Netlify origin also currently
gets no `Access-Control-Allow-Origin` header and its preflight returns HTTP 400;
verify CORS after the current backend release loads the configured
`CLIENT_URL`. The proxy target update in this repository has not itself been
deployed or verified through the public frontend. No hosting-provider session,
production credentials, or production database access was available during
this source change, so this is not evidence of the current deployment state.

## 9. Production verification checklist

- [ ] Render startup logs show a successful MongoDB ping and configured
  database name, with no connection URI or credentials in logs.
- [ ] `/api/health` returns HTTP 200 with `database: "connected"`; stopping or
  denying Atlas connectivity makes it return HTTP 503.
- [ ] Startup creates the configured admin once, stores a password hash, and
  public signup creates only staff accounts.
- [ ] Login, logout, protected routes, and invalid or expired token handling
  work from the deployed Netlify origin.
- [ ] Create a class, student, and attendance session; verify the matching
  documents in MongoDB Atlas and confirm they remain after a backend restart.
- [ ] Enroll a consenting student, verify a template exists in the protected
  `face_templates` collection, restart the backend, and verify recognition
  still works.
- [ ] Verify CORS and the Netlify `/api/*` proxy from the production origin.
- [ ] Configure a staging smoke-test account and run `scripts/smoke_test.py`
  with `FRONTEND_URL`, `BACKEND_URL`, `SMOKE_TEST_EMAIL`, and
  `SMOKE_TEST_PASSWORD`; never pass credentials on a command line or print them.
- [ ] Configure an administrator test account in staging and verify location
  CRUD, staff 403 behavior, assigned-class GPS verification, proof replay/expiry,
  and location revision invalidation against an isolated database.
- [ ] Verify the session cookie has Secure, HttpOnly, SameSite=Lax, and Path=/api;
  verify the CSRF cookie is Secure and the browser sends `X-CSRF-Token` on writes.
- [ ] Inspect built frontend assets, public responses, and deployment logs for
  secrets. Do not use this checklist as evidence until each live check has been
  run against the deployed services.
