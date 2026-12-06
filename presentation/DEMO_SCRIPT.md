# 5–7 minute demonstration script

Use an authorized test participant and a test account. Ask the participant for permission before capturing a face. Do not use real student information or claim that a step succeeded unless the screen and API confirm it.

## Before the demonstration

- Confirm `/api/health` is healthy and shows the database as connected.
- Confirm login works, the session cookie is issued, and the account can open the dashboard.
- Confirm face enrollment is enabled in the current backend environment and private template storage persists.
- Prepare one test class and one consenting test student, or create them live if time permits.
- Check camera permission, lighting, browser HTTPS/localhost requirements, and that an enrolled face is visible.
- Keep the attendance history and report pages ready after recording a session.

## Live sequence and speaking notes

### 0:00–0:40 — Introduce the problem

**Say:** “Manual attendance takes time and its records can be difficult to review. This project organizes classes and attendance in one web application and uses face matching to assist with marking. A person can still review and correct every roster status.”

### 0:40–1:15 — Explain the design

**Say:** “The browser is built with React. It sends API requests to a FastAPI backend. MongoDB stores application records. OpenCV detects and compares faces using a Haar cascade and LBPH. The face template files stay on the backend's private storage.”

### 1:15–1:50 — Sign in and dashboard

1. Open the application URL and sign in with the prepared test account.
2. Show the dashboard and briefly point out the summary and system health card.

**Say:** “The browser uses an HttpOnly session cookie. Protected pages ask the backend for the current user; the JWT is not kept in browser storage.”

### 1:50–2:35 — Class and student management

1. Open **Classes** and show the prepared class, subject, and schedule.
2. Open **Students** and show the consenting test participant.
3. If no prepared data exists, create one class and student using clearly fictional demo details.

**Say:** “Class and student records are saved through the API and each record is scoped to the signed-in account.”

### 2:35–4:20 — Face-assisted attendance

1. Open **Attendance** and choose the class, subject, and lecture.
2. Start a session and allow camera access.
3. Ask the authorized test participant to face the camera in good lighting. Wait for a match, then show the recognition panel and roster status.
4. Review the roster. If recognition does not return a result, mark the test participant manually and state that you are using the manual control.

**Say:** “The backend compares this frame to the enrolled template. This is a classical LBPH matcher, not a liveness check, so I review the result. Manual marking is available if the match is uncertain.”

### 4:20–5:10 — Save and review

1. Stop the session and wait for the save confirmation.
2. Open **Reports** or the attendance history and show the saved session and summary.
3. If useful, show the CSV export action without exposing personal data.

**Say:** “The saved session includes per-student statuses and totals. The backend updates student summaries together with the session in a MongoDB transaction.”

### 5:10–5:45 — Security and logout

1. Sign out.
2. Navigate to a protected page and show that it redirects to login.

**Say:** “Passwords are hashed. Browser writes include a CSRF token. Backend routes check account ownership before returning or changing attendance data.”

### 5:45–6:10 — Close

**Say:** “The system reduces repetitive attendance work while keeping staff review in the loop. Current limitations include recognition errors, no liveness detection, and the need for private persistent storage for face templates.”

## Honest fallback plan

- **Camera permission denied or recognition fails:** Keep the active session and mark the test participant manually. Explain that this verifies the existing manual attendance workflow, not a successful face match.
- **Render is sleeping or unavailable:** Wait briefly and retry `/api/health`. If the service stays unavailable, show a previously captured recording only if it is clearly labeled as a recording; otherwise walk through the source and architecture. Do not claim a live database write.
- **MongoDB fails:** The app cannot start or save records because MongoDB is required. Show the error/health result and explain the database dependency. Do not present unsaved UI data as persisted.
- **Redis is unavailable in production:** The backend fails closed and sensitive requests may return 503 or startup may fail. Explain the service dependency; do not bypass it for the demonstration.
- **Internet fails:** A local frontend/backend is useful only if MongoDB and required services remain reachable. If they do not, switch to an explicitly labeled recording or code walkthrough; do not claim live persistence.
- **No demo account is available:** Use the public staff signup only if the database is healthy and signup is enabled. Otherwise do not attempt to invent credentials or use another person's account.
