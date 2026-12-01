"""Post-deploy checks. Set FRONTEND_URL and BACKEND_URL before running."""
import os
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

frontend = os.environ["FRONTEND_URL"].rstrip("/")
backend = os.environ["BACKEND_URL"].rstrip("/")
origin = frontend

def request(url, method="GET", headers=None):
    try:
        with urlopen(Request(url, method=method, headers=headers or {}), timeout=15) as response:
            return response.status, response.headers
    except HTTPError as error:
        return error.code, error.headers

checks = []
checks.append(("backend health", request(f"{backend}/api/health")[0] == 200))
checks.append(("frontend loads", request(frontend)[0] == 200))
checks.append(("API route reachable", request(f"{backend}/api/health")[0] == 200))
cors_status, cors_headers = request(f"{backend}/api/health", "OPTIONS", {
    "Origin": origin, "Access-Control-Request-Method": "GET"})
checks.append(("CORS allows frontend origin", cors_headers.get("access-control-allow-origin") == origin))
checks.append(("protected route returns 401", request(f"{backend}/api/attendance/students")[0] == 401))
for name, ok in checks:
    print(f"{'PASS' if ok else 'FAIL'} {name}")
sys.exit(0 if all(ok for _, ok in checks) else 1)
