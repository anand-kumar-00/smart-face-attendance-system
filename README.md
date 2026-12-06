# Smart Face Attendance

A React and FastAPI application for managing classes, students, attendance
sessions, face enrollment, reports, and CSV exports.

## Technology

- Frontend: React 19, Vite, React Router, Axios, Lucide
- Backend: Python, FastAPI, Pydantic
- Data storage: process-local RAM (volatile; not MongoDB)
- Face recognition: OpenCV LBPH and Haar cascades
- Authentication: bcrypt password hashing and signed JWT access tokens

## Local development

Requirements: Node.js 20+ and Python 3.11+. The backend needs no database server.
Application records live in the backend process's RAM and are lost whenever it
stops or restarts. Keep the backend running on this PC; a separately hosted
frontend or backend cannot share this PC's RAM.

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
`http://127.0.0.1:8000/api`, which VS Code forwards to the backend in
Codespaces.
Override `VITE_API_BASE_URL` in `frontend/.env.live.local` if needed. If
automatic tasks are not running, run **Tasks: Run Task** and select **Start
FastAPI backend**.

## Environment

Backend variables are defined in `backend/.env.example`. Configure `JWT_SECRET`,
`FACE_TEMPLATE_DIR`, and the exact HTTPS frontend origin in `CLIENT_URL` for
production. Production mode also requires `ADMIN_EMAIL` and `ADMIN_PASSWORD`.
Set `ENABLE_FACE_ENROLLMENT=true` on the backend host to enable face enrollment,
after confirming `FACE_TEMPLATE_DIR` is private.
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
proxy. Vercel and Netlify fallback configuration is included. Configure an API
reverse proxy to route `/api/*` to FastAPI when using a same-origin API, or set
`VITE_API_BASE_URL` to the HTTPS API origin when frontend and backend are hosted
separately. The backend should be served over HTTPS behind a reverse proxy or
platform process manager. This application uses process-local RAM, so multiple
backend workers have separate data and restarting a worker clears its records.
Do not use this configuration for a hosted multi-worker deployment.

Public signup creates staff accounts only; it never grants admin privileges.
All user, student, class, and attendance records are volatile and are not backed
up. Face templates remain in `FACE_TEMPLATE_DIR` (default:
`backend/uploads/face_templates`) on the local filesystem and contain sensitive
biometric-derived data; they are not stored in RAM.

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
python -m unittest discover -s tests -v

cd ..\frontend
npm run build
npm audit
npm run test:e2e
```

Playwright tests cover protected routing, class CRUD, console errors, horizontal
overflow, and all nine requested viewport sizes. The HTML report and screenshots
are generated under `frontend/playwright-report` and `frontend/test-results`.
