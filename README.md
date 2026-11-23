# AI-Powered Smart Face Attendance System

A web-based attendance system that uses facial recognition to identify registered
students and mark their attendance automatically.

**Current status:** Phase 1 (project setup). The backend health-check API and a
minimal frontend are working. The full README (features, API docs, mobile camera
setup, troubleshooting) is completed in later phases.

## Stack

- Frontend: React, Vite, React Router, Axios, Lucide icons
- Backend: Python, FastAPI, Uvicorn, Pydantic
- Database: MongoDB (Atlas or local) via PyMongo async API
- AI (later phases): OpenCV, InsightFace, ONNX Runtime

## Quick start (Windows PowerShell)

Backend, in the first terminal:

```powershell
cd backend
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend, in a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open http://localhost:5173 and check that the System status card is green.
API docs: http://127.0.0.1:8000/api/docs
