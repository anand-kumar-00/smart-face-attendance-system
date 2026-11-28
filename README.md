# AI-Powered Smart Face Attendance System

A web-based attendance system that uses facial recognition to identify registered
students and mark their attendance automatically.

The app includes student and class management, webcam face enrollment, live
recognition during attendance sessions, roster corrections, dashboard reports,
CSV export, and settings. The initial student and class lists are sample data;
changes and attendance sessions are saved in the current browser's local
storage. Face templates are saved as normalised face crops under
`backend/uploads/face_templates/` and are restored when the API restarts.
MongoDB health reporting is available, but student/session data is not yet
shared between browsers or devices. Login is a preview and the system is not
production-ready.

## Stack

- Frontend: React, Vite, React Router, Axios, Lucide icons
- Backend: Python, FastAPI, Uvicorn, Pydantic
- Database: MongoDB (Atlas or local) via PyMongo async API
- AI: OpenCV LBPH and Haar cascades (experimental; not production-grade)

## Quick start (Windows PowerShell)

### Open with VS Code Live Server

Open the repository root in VS Code and allow the **Start FastAPI backend** and
**Start Vite frontend** automatic tasks when prompted. The backend task requires
the `backend/venv` environment and installed backend requirements below. Then
click **Go Live**. Live Server serves on http://127.0.0.1:5500 and proxies the
app to Vite on port 5173.

If automatic tasks are disabled, run **Tasks: Run Task** from the Command
Palette and start both backend and frontend tasks before clicking **Go Live**.
The Live Server extension is required.

Set up the backend once in the first terminal:

```powershell
cd backend
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

After setup, VS Code starts the backend automatically with the workspace task.
The API health endpoint is http://127.0.0.1:8000/api/health; the frontend
proxies `/api` requests to it.

Frontend, in a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open http://localhost:5173 to use the dashboard. The System status card shows
the backend API and MongoDB connection separately; MongoDB can be configured
with `MONGODB_URI` in `backend/.env`. Phase 2 changes use sample data and reset
when the page is refreshed.

API docs: http://127.0.0.1:8000/api/docs

## Mobile camera and face registration

Open the site in the phone's browser while the phone and development computer
are on the same Wi-Fi. Vite already listens on the network; find the computer's
LAN IPv4 address with `ipconfig` and browse to `http://<computer-ip>:5173`.
Allow the app through Windows Firewall for private networks. The Vite proxy
forwards API calls to the backend on the computer.

Browsers require a secure context (HTTPS, or localhost) for live camera access.
For attendance scanning on a phone, use a trusted HTTPS setup on your local
network or deploy the app and API behind HTTPS; plain LAN HTTP may show the UI
but block live camera access. Do not expose this unauthenticated demo API to the
public internet.

In **Students**, choose **Add student**, enable **Register a face for
attendance**, confirm consent, and take a clear front-facing photo. The backend
detects one face and stores only its normalised face crop locally. In **Classes**,
set each class's weekday, start time, end time, and subject. Keep the **Attendance**
page open during scheduled classes: sessions start at the scheduled time, scan
faces every 2.5 seconds, and save at the scheduled end. Recognised students are
automatically marked Present once per session; students still unmarked at the end
are marked Absent. Camera permission and backend connectivity are required.
Attendance can also be started manually. Review/correct the roster while a
session is running.

Automatic scheduling uses the browser's local time and runs only while the
Attendance page is open. If multiple classes overlap, the app skips automatic
start and displays a warning.

This is a demo only: LBPH is sensitive to lighting and pose, its displayed
score is not calibrated, and there is no liveness detection or authentication.
Templates on disk are sensitive biometric data. Restrict access to the backend
host, apply retention and backup policies, and obtain appropriate consent.
Never use recognition as the sole attendance decision or expose this
unauthenticated demo API publicly.
