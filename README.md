# Smart Face Attendance

A React and FastAPI application for managing classes, students, attendance
sessions, face enrollment, reports, and CSV exports.

## Technology

- Frontend: React 19, Vite, React Router, Axios, Lucide
- Backend: Python, FastAPI, Pydantic, PyMongo
- Database: MongoDB
- Face recognition: OpenCV LBPH and Haar cascades
- Authentication: bcrypt password hashing and signed JWT access tokens

## Local development

Requirements: Node.js 20+, Python 3.11+, and MongoDB.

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

Open `http://localhost:5173`. Create an account from the sign-in page. The API
is available at `http://127.0.0.1:8000/api`; interactive API documentation is
at `/api/docs`.

## Environment

Backend variables are defined in `backend/.env.example`. Set `APP_ENV=production`,
`JWT_SECRET` to a long random value, `MONGODB_URI`, `MONGODB_DB_NAME`, and the
exact HTTPS frontend origin(s), comma-separated, in `CLIENT_URL`. `CORS_ORIGINS`
is used only outside production. Frontend variables are defined in
`frontend/.env.example`.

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
platform process manager.

The first account created is the initial administrator; public registration
closes once an account exists. MongoDB network access, database credentials,
backups, and retention policy must be configured before production use. Face
templates are stored in `backend/uploads/face_templates` and contain sensitive
biometric-derived data.

The sitemap and robots file contain `YOUR-PRODUCTION-DOMAIN.example` as an
explicit placeholder. Replace both with the actual HTTPS domain before
deployment; the production domain has not been supplied.

For Atlas, create a production cluster and database user, restrict network
access to the deployed backend's outbound IP/CIDR, and set `MONGODB_URI` in
the hosting provider's secret environment configuration. Do not copy the URI
into the frontend or commit it.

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
