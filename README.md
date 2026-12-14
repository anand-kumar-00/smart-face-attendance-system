# Smart Face Attendance

A React and FastAPI application for managing classes, students, attendance
sessions, face enrollment, reports, and CSV exports.

Administrator-managed classroom geofencing, API paths, proof lifetime, migration behavior, and verification limits are described in [docs/CLASSROOM_GEOFENCING.md](docs/CLASSROOM_GEOFENCING.md).

## Technology

- Frontend: React 19, Vite, React Router, Axios, Lucide
- Backend: Python, FastAPI, Pydantic
- Data storage: MongoDB Atlas (persistent)
- Face recognition: OpenCV LBPH and Haar cascades
- Authentication: bcrypt password hashing and signed JWT access tokens

## Local development

Requirements: Node.js 20+, Python 3.11+, and a MongoDB Atlas cluster.
Application records are stored in MongoDB; configure `MONGODB_URI` and
`MONGODB_DATABASE` in `backend/.env`.

Backend:

```powershell
cd backend
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. Signup creates a staff account. To bootstrap a
local administrator, set `ADMIN_EMAIL`, `ADMIN_NAME`, and `ADMIN_PASSWORD` in
`backend/.env` before starting the backend. The administrator is created on
startup; the password is stored as a hash. The API is available at
`http://127.0.0.1:8000/api`; interactive API documentation is at `/api/docs`
in development.

### Using VS Code Live Server

Live Server cannot run React source files because it does not provide Vite's
JavaScript transformation or `/api` proxy. The workspace builds a Live Server
bundle automatically when it opens and serves `frontend/dist` on port 5500.
The backend task creates its virtual environment, installs backend requirements
the first time, and starts FastAPI on port 8000. Install frontend dependencies
once, allow VS Code's automatic tasks when prompted, then click **Go Live**.

```powershell
cd frontend
npm ci
```

Live mode uses hash routing and connects to
`http://localhost:8000/api`, which VS Code forwards to the backend in
Codespaces. Keeping the frontend and API on the same hostname lets the local
SameSite=Lax cookie work across their different ports.
Override `VITE_API_BASE_URL` in `frontend/.env.live.local` if needed. If
automatic tasks are not running, run **Tasks: Run Task** and select **Start
FastAPI backend**.

## Environment

Backend variables are defined in `backend/.env.example`. Configure `MONGODB_URI`,
`MONGODB_DATABASE`, `JWT_SECRET`, and the exact HTTPS frontend origin in
`CLIENT_URL` for production. Production mode also requires
`ADMIN_EMAIL` and `ADMIN_PASSWORD`.
Set `ENABLE_FACE_ENROLLMENT=true` on the backend host to enable face enrollment,
only after confirming MongoDB access controls, protected backups, consent, and
the approved retention policy.
`CORS_ORIGINS` is used only outside production. Frontend variables are defined
in `frontend/.env.example`.

Never commit `.env` files or secrets. Generate a JWT secret with:

```powershell
py -c "from secrets import token_urlsafe; print(token_urlsafe(48))"
```

## Production build

```powershell
cd frontend
npm ci
npm run build
```

The static `frontend/dist` directory can be served by a static host or a reverse
proxy. Vercel and Netlify fallback configuration is included. Production must
route the same-origin `/api/*` path to FastAPI for browser cookie authentication;
production builds reject an absolute API URL. The backend should be served over
HTTPS behind a reverse proxy or platform process manager. MongoDB provides
shared persistent application data for multiple backend workers.

Browser authentication uses an HttpOnly, Secure-in-production, SameSite=Lax
session cookie with a matching signed double-submit CSRF token for write
requests. The frontend never stores the JWT in localStorage or sessionStorage.
`CLIENT_URL` remains the exact frontend origin for credentialed CORS.

Public signup creates staff accounts only; it never grants admin privileges.
All user, student, class, and attendance records are persisted in MongoDB.
Face templates are stored as sensitive biometric-derived data in MongoDB's
`face_templates` collection and loaded into the in-memory matcher at startup.
Include this collection in protected database backups and apply the retention
policy documented in [BIOMETRIC_DATA.md](docs/BIOMETRIC_DATA.md).

The sitemap and robots file use a build-time `SITE_URL` placeholder. Set it to
the actual HTTPS domain before
deployment; the production domain has not been supplied.

## Camera requirements

Camera access requires HTTPS in production or localhost during development.
The system uses LBPH face matching and should not be used as the sole basis
for disciplinary decisions. Obtain consent for face processing and review
recognition results manually.

## Testing

```powershell
cd backend
py -3.11 -m pytest -v
py -3.11 -m compileall -q app tests
py -3.11 -m pip check

cd ..\frontend
npm ci
$env:SITE_URL = "https://your-real-site.example"
npm run build
npm run test:e2e
```

Playwright tests cover protected routing, cookie auth, class CRUD, console errors,
horizontal overflow, and nine viewport sizes. They require the backend virtual
environment, a reachable MongoDB configured in `backend/.env`, and an installed
Playwright browser. Reports and screenshots are generated under
`frontend/playwright-report` and `frontend/test-results`.
