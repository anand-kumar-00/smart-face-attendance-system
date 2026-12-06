# System architecture

## Main parts

- **Frontend:** React 19, React Router, and Vite. Pages and components handle the dashboard, classes, students, attendance, reports, and settings.
- **Backend:** FastAPI exposes JSON endpoints under `/api`. Pydantic schemas validate request and response data.
- **Database:** MongoDB stores users, classes, students, attendance sessions, and face templates. Records include an `owner_id`; data routes query by the authenticated owner's ID. Attendance and biometric enrollment changes use MongoDB transactions.
- **Face service:** OpenCV Haar cascade detection and LBPH matching run in the backend. Normalized face crops are stored in the protected `face_templates` collection, then loaded to rebuild the in-memory matcher when the service starts.
- **Rate limiter:** Development can use a process-local limiter. Production requires a shared TLS Redis-compatible service and fails closed if Redis is unavailable.

## Authentication flow

1. The browser requests `/api/auth/csrf` and receives a signed CSRF token cookie and token value.
2. Login or signup sends that token in `X-CSRF-Token`.
3. FastAPI verifies credentials, creates a signed expiring JWT, and returns it in the HttpOnly `attendance_session` cookie. The token is not returned in JSON.
4. Later API requests include the cookie automatically. The backend checks the JWT and confirms the user's role and token version against MongoDB.
5. Browser write requests send the CSRF header. Logout deletes the session cookie.

In production, the frontend is expected to use a same-origin `/api` proxy so cookies work with the browser. CORS is restricted to the configured frontend origin.

## Face recognition flow

1. A staff user captures an image in the browser and confirms biometric consent.
2. The frontend sends a JPEG data URL to `/api/faces/register`.
3. The backend validates the image, confirms the student belongs to that user, requires exactly one detected face, normalizes the crop, and transactionally stores the template and consent fields in MongoDB.
4. During an active attendance session, the browser periodically sends camera frames to `/api/faces/recognize`.
5. The backend returns detected faces and possible student IDs. The frontend only accepts matches for enrolled students in the selected class roster; accepted matches mark students present.
6. A staff member can edit roster statuses. Stopping the session saves one MongoDB session with detailed records and totals; unmarked students are saved as absent.

The matcher is LBPH and reports a distance-derived confidence value. That value is not a calibrated probability or a guarantee of identity.

## API communication

Axios calls the `/api` endpoints with credentials enabled. The Vite development server proxies `/api` to the backend. Netlify and Vercel proxy rules target the verified Render service at `https://smart-face-attendance-system-9uuj.onrender.com`. The live health route reports MongoDB connected, but its CSRF endpoint currently returns 404; the current backend release and updated frontend proxy still need deployment and verification.

Typical routes include `/api/auth/*`, `/api/attendance/students`, `/api/attendance/classes`, `/api/attendance/sessions`, and `/api/faces/*`. `/api/health` reports whether the backend can ping MongoDB.

## Deployment shape described by repository configuration

The repository documents a static frontend host such as Netlify, a FastAPI backend such as Render, MongoDB Atlas for application records and face templates, and a managed Redis-compatible limiter. This is the configured target architecture, not proof that the services are currently deployed or connected.
