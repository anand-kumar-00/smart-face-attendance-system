"""Read-only post-deploy checks. Credentials are read only from environment variables."""

import json
import os
import sys
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener


frontend = os.environ.get("FRONTEND_URL", "").rstrip("/")
backend = os.environ.get("BACKEND_URL", "").rstrip("/")
email = os.environ.get("SMOKE_TEST_EMAIL", "")
password = os.environ.get("SMOKE_TEST_PASSWORD", "")
if not frontend or not backend:
    raise SystemExit("Set FRONTEND_URL and BACKEND_URL before running deployment smoke checks.")

cookies = CookieJar()
opener = build_opener(HTTPCookieProcessor(cookies))


def request(url, method="GET", headers=None, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request_headers = dict(headers or {})
    if data is not None:
        request_headers.setdefault("Content-Type", "application/json")
    try:
        with opener.open(Request(url, method=method, headers=request_headers, data=data), timeout=20) as response:
            return response.status, response.headers, response.read()
    except HTTPError as error:
        return error.code, error.headers, error.read()
    except (URLError, TimeoutError):
        return 0, {}, b""


checks = []
status, headers, body = request(f"{backend}/api/health")
checks.append(("backend health and database", status == 200 and b'"database":"connected"' in body.replace(b" ", b"")))
checks.append(("frontend loads", request(frontend)[0] == 200))
proxy_status, _, proxy_body = request(f"{frontend}/api/health")
checks.append(("same-origin API proxy", proxy_status == 200 and b'"database":"connected"' in proxy_body.replace(b" ", b"")))
cors_status, cors_headers, _ = request(f"{backend}/api/auth/csrf", "OPTIONS", {
    "Origin": frontend,
    "Access-Control-Request-Method": "POST",
    "Access-Control-Request-Headers": "content-type,x-csrf-token",
})
checks.append(("credentialed CORS preflight", cors_status in (200, 204) and cors_headers.get("access-control-allow-origin") == frontend and cors_headers.get("access-control-allow-credentials") == "true"))

if email and password:
    csrf_status, csrf_headers, csrf_body = request(f"{backend}/api/auth/csrf")
    try:
        csrf_token = json.loads(csrf_body).get("csrf_token", "")
    except (ValueError, AttributeError):
        csrf_token = ""
    checks.append(("CSRF endpoint", csrf_status == 200 and bool(csrf_token)))
    csrf_cookie_header = " ".join(csrf_headers.get_all("Set-Cookie", []) or [])
    checks.append(("CSRF cookie flags", "attendance_csrf=" in csrf_cookie_header and "samesite=lax" in csrf_cookie_header.lower() and "path=/" in csrf_cookie_header.lower() and (not frontend.lower().startswith("https://") or "secure" in csrf_cookie_header.lower())))
    login_status, login_headers, _ = request(f"{backend}/api/auth/login", "POST", {
        "X-CSRF-Token": csrf_token,
    }, {"email": email, "password": password})
    checks.append(("smoke account login", login_status == 200))
    cookie_header = " ".join(login_headers.get_all("Set-Cookie", []) or [])
    secure_required = frontend.lower().startswith("https://")
    checks.append(("session cookie flags", "attendance_session=" in cookie_header and "httponly" in cookie_header.lower() and "samesite=lax" in cookie_header.lower() and "path=/api" in cookie_header.lower() and (not secure_required or "secure" in cookie_header.lower())))
    checks.append(("authenticated current user", request(f"{backend}/api/auth/me")[0] == 200))

    # A non-existent class ensures this CSRF-protected request cannot create attendance data.
    write_status, _, _ = request(f"{backend}/api/attendance/location-verifications", "POST", {
        "X-CSRF-Token": csrf_token,
    }, {
        "class_id": "deployment-smoke-nonexistent-class",
        "latitude": 0,
        "longitude": 0,
        "accuracy_meters": 10,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    checks.append(("CSRF-protected write reaches authorization", write_status == 404))
    logout_status, _, _ = request(f"{backend}/api/auth/logout", "POST", {"X-CSRF-Token": csrf_token})
    checks.append(("logout", logout_status == 204))
    checks.append(("logout clears protected session", request(f"{backend}/api/auth/me")[0] == 401))
else:
    checks.append(("auth cookie/CSRF smoke", None))

for name, result in checks:
    label = "SKIP" if result is None else "PASS" if result else "FAIL"
    print(f"{label} {name}")

if any(result is False for _, result in checks):
    sys.exit(1)
if any(result is None for _, result in checks):
    print("Set SMOKE_TEST_EMAIL and SMOKE_TEST_PASSWORD to run authentication checks.")
