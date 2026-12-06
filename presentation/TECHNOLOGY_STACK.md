# Technology stack

| Technology | Responsibility | Why it is used here |
|---|---|---|
| React 19 | Browser user interface | Builds reusable pages and components for the attendance workflows. |
| React Router | Frontend navigation | Maps URLs to pages and protects application routes until authentication is checked. |
| Vite | Development server and production bundler | Provides the local API proxy and builds the static frontend. |
| Axios | HTTP requests | Centralizes API base URL, cookies, CSRF headers, and authentication error handling. |
| Python 3.11 | Backend runtime | Runs the API and face processing code. |
| FastAPI | HTTP API | Provides asynchronous routes, dependency-based authentication, and request validation. |
| Pydantic | Data validation | Validates API request and response shapes. |
| PyMongo async client | Database access | Connects the asynchronous API to MongoDB and supports session transactions. |
| MongoDB | Persistent application records | Stores accounts, classes, students, and attendance sessions. |
| OpenCV | Face detection and matching | Uses a Haar cascade to detect faces and LBPH to compare normalized face crops. |
| NumPy | Image arrays | Represents grayscale face crops used by OpenCV. |
| bcrypt | Password hashing | Stores password hashes rather than plaintext passwords. |
| PyJWT | Signed access tokens | Creates and validates expiring HS256 session tokens. |
| Redis-compatible service | Shared rate limits in production | Shares login and face endpoint limits across backend workers. Local development can use an in-process limiter. |
| Playwright | Browser end-to-end tests | Exercises auth, protected routes, class UI, and layout checks when services are configured. |
| Netlify / Vercel configuration | Static hosting and API proxy examples | Supplies same-origin `/api` proxy and SPA fallback rules. |
| Render configuration guide | Backend hosting example | Documents a FastAPI web service using MongoDB for application and face-template storage. |

MongoDB, Redis, and the hosting providers are configuration targets. Their presence in the repository does not mean the corresponding remote service was reachable during this review.
