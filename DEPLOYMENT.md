# Local run guide

The backend uses process-local RAM instead of MongoDB. User accounts, students,
classes, sessions, and attendance are erased whenever the backend stops or
restarts. The backend must keep running on this PC; a cloud-hosted backend
cannot use this PC's RAM. Do not start multiple backend workers because each
worker would have a different empty store.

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

No MongoDB service or connection URI is required. The health endpoint is
`http://127.0.0.1:8000/api/health`; it reports the status of the in-process RAM
store in the existing `database` response field.

## 2. Start the frontend

Open a second PowerShell window:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. The frontend should use the local API at
`http://127.0.0.1:8000/api`.

## 3. Create an administrator

Before starting the backend, set `ADMIN_EMAIL`, `ADMIN_NAME`, and
`ADMIN_PASSWORD` in `backend/.env`. Use a unique password with at least 10
characters. The backend creates this admin on startup and stores only its
password hash. Public signup creates staff accounts only.

The admin CLI cannot create or reset users in a different running process;
configure the initial admin before startup. Restarting the backend clears all
other accounts and records, then recreates the configured admin.

## 4. Local storage and biometric files

Application records are RAM-only and cannot be backed up with database backup
tools. Face templates remain in `backend/uploads/face_templates` by default,
not in RAM. They are sensitive biometric-derived data; protect that directory
and review consent and retention requirements before enabling face enrollment.

## 5. Deploy the RAM backend with the frontend

A deployed frontend must use a reachable backend. The backend's RAM belongs to
the host machine, not your PC. Deploy this backend code and configure the
frontend's API URL to point to it; the RAM data remains volatile.

On the backend host, configure:

- `APP_ENV=production`
- `JWT_SECRET` with at least 32 random characters
- `CLIENT_URL` as the exact HTTPS frontend origin
- `ADMIN_EMAIL`, `ADMIN_NAME`, and `ADMIN_PASSWORD`
- `FACE_TEMPLATE_DIR` as an absolute private directory on the backend host
- `ENABLE_FACE_ENROLLMENT=true` to allow student face enrollment

The current backend release must be deployed for these settings to take effect.
Run one backend process with one worker and no replicas; each process has its
own independent RAM store. Restarts clear user, student, class, and attendance
records. Face templates are files in `FACE_TEMPLATE_DIR`; if the host's storage
is ephemeral, templates disappear on restart too. If templates persist while
RAM data is cleared, students must be recreated and re-enrolled before matching
can resume.

## 6. Verification

- Backend tests: `python -m unittest discover -s tests -v` from `backend/`.
- Frontend tests: `npm run test:e2e` from `frontend/`.
