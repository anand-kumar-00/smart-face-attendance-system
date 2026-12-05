# Deployment checklist

This repository does not select a production cloud host or domain. Values containing `YOUR-...` are templates and must be replaced by the operator. Do not deploy while template values remain.

## 1. MongoDB Atlas — HUMAN ACTION

1. Create the Atlas project and production cluster.
2. Create a database user restricted to `readWrite` on the application database only. Do not grant Atlas admin roles.
3. Restrict network access to the backend host's egress IP ranges; use private networking where available.
4. Store the connection URI in the backend host's secret manager as `MONGODB_URI`; set `MONGODB_DB_NAME` and `MONGODB_TIMEOUT_MS`.
5. Run the app's index creation during startup, then verify from the repository root with `python scripts/check_indexes.py` using the backend virtual environment.

## 2. Backend host — HUMAN ACTION

1. Choose a Python host that offers TLS, secret environment variables, and persistent private storage. Confirm its volume survives restarts and is not web-served.
2. Install `backend/requirements.txt`; run from `backend/` with `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
3. Configure `APP_ENV=production`, a random `JWT_SECRET` of at least 32 characters, exact HTTPS `CLIENT_URL` (no trailing slash), Atlas URI/database, and an absolute `FACE_TEMPLATE_DIR`.
4. Keep `ENABLE_API_DOCS=false`. Set `RATE_LIMIT_LOGIN`, `RATE_LIMIT_SENSITIVE`, `FACE_RETENTION_DAYS`, and `FACE_CONSENT_VERSION` to reviewed values.
5. Set the host health check to `/api/health`; confirm it reports `database: connected`.
6. Bootstrap the first admin on the server with `python -m app.cli create-admin --email ADMIN_EMAIL --name 'Administrator'`. Enter the password at the prompt (or inject `ADMIN_PASSWORD` through the secret manager). Add further admins only with `python -m app.cli add-admin --email ADMIN_EMAIL --name 'Name'`.
7. The service creates the face directory on startup and applies mode 0700 where supported. Face enrollment is disabled by default in production. Set `ENABLE_FACE_ENROLLMENT=true` only after verifying that `FACE_TEMPLATE_DIR` is a private persistent mount. If storage is ephemeral, templates can disappear at restart; if storage is public/shared, biometric records may be exposed.

### Render Free services

Render Free services do not support persistent disks. Keep `ENABLE_FACE_ENROLLMENT=false` (or unset) on Free and use a temporary, private directory for `FACE_TEMPLATE_DIR`; do not store biometric templates on the service's ephemeral filesystem. A paid compute plan and persistent disk are required before enabling enrollment.

## 3. Face-template backups

1. Ensure the host provides Bash, OpenSSL, and MongoDB Database Tools. Set `FACE_BACKUP_PASSPHRASE` in the operator's secret manager.
2. Schedule `bash scripts/backup_face_templates.sh /secure-backup/location/faces-YYYYMMDD.face-backup.enc` and `bash scripts/backup_mongo.sh /secure-backup/location/mongo-YYYYMMDD.archive.gz` from the repository root.
3. Store archives separately with restricted access and define tested retention. Restore face files with `bash scripts/restore_face_templates.sh ARCHIVE`; Mongo restore with `bash scripts/restore_mongo.sh ARCHIVE` requires typing `RESTORE` and replaces matching collections.
4. Periodically test restores in an isolated environment and compare records before directing traffic.

The supplied workspace has no `bash`, `openssl`, `mongodump`, or `mongorestore` executable, so archive round trips were not locally run. Treat a restore rehearsal on the selected Linux host as a required pre-launch check.

## 4. Admin recovery

Run `python -m app.cli reset-admin-password --email ADMIN_EMAIL` on the backend server. It prompts for a new password and requires typing `RESET`. The command increments the token version to invalidate existing sessions and writes a `security_events` record. If locked out, use the server console/one-off command with database access; public signup can only create staff accounts. Audit host logs and security events after recovery.

## 5. Frontend host and DNS — HUMAN ACTION

1. Choose a static host and set the frontend root to `frontend/`, build command to `npm ci && npm run build`, publish directory to `dist`.
2. Set `SITE_URL` to the final HTTPS origin and `VITE_API_BASE_URL=/api` when using the supplied proxy, or `https://smart-face-attendance-system-nn4c.onrender.com/api` otherwise.
3. The Netlify and Vercel proxy rules target `https://smart-face-attendance-system-nn4c.onrender.com` and exclude `/api/*` from the SPA fallback. Keep Netlify access control public for intended users; private Edge Access blocks visitors before they reach the app.
4. Configure the selected host's custom domain and TLS. Add the DNS records supplied by that host, wait for certificate issuance, then update backend `CLIENT_URL` to the exact origin and restart the backend.
5. Review the biometric consent text and legal basis in `docs/BIOMETRIC_DATA.md` with counsel/privacy owner before enrollment.

## 6. Post-deploy checks

Run `FRONTEND_URL=https://... BACKEND_URL=https://... python scripts/smoke_test.py` from a trusted operator environment. It checks frontend and health responses, API reachability, exact-origin CORS, and 401 on a protected route. Then check browser console/network errors, sign in with the bootstrapped admin, verify enrollment/deletion, and rehearse both backup restores.

Production deployment, Atlas connectivity, DNS/TLS, host storage persistence, and browser checks cannot be verified from this local workspace.

## Local verification commands

- Backend suite: `python -m unittest discover -s tests -v` from `backend/`.
- Frontend browser suite: `npm run test:e2e` from `frontend/`.
- Production frontend build: `SITE_URL=https://example.test npm run build` from `frontend/` (replace with the actual origin in deployment).
- Index check: `python scripts/check_indexes.py` from the repository root with the backend environment active.
- Bundle check: `python scripts/check_bundle_secrets.py` from the repository root after a production build.
- Template retention preview: `python scripts/cleanup_face_templates.py`; deletion requires the explicit `--apply` flag.
