# Classroom location policy and API

## Roles

- Only the current MongoDB user with role `admin` can create, inspect, edit, deactivate/reactivate, delete, or inspect audit history for classroom locations. Admin setup remains the configured `ADMIN_EMAIL`/`ADMIN_PASSWORD` bootstrap; public registration always creates staff.
- Admins assign a location to a class using `PUT /api/admin/classes/{class_id}/location` with `{ "owner_id": "…", "location_id": "…" }`. The owner ID is required because legacy class IDs are not globally unique.
- Staff can see an assigned building/room label on their class. Staff APIs do not return saved coordinates, radius, accuracy configuration, or location audit data.
- `POST /api/attendance/location-verifications` is staff-only. It accepts class ID, GPS latitude/longitude, horizontal accuracy, and an ISO timestamp. The backend resolves the user's own class and its assigned active room; the caller cannot select a room or geofence.

## Verification and attendance writes

GPS timestamps must include a timezone and be within 60 seconds of server time. Coordinates are range-checked, accuracy must be at or below the room's configured maximum, and distance is calculated server-side using Haversine. A successful check creates a random 256-bit URL-safe proof stored as a SHA-256 digest for three minutes. Proofs are bound to the staff user, class, assigned location, class-assignment revision, and location revision. Starting an attendance session consumes the initial proof atomically and creates a server-side active session bound to that user/class/location; active sessions expire after four hours. Re-verification consumes a new proof and extends the active session's location-verification window for three minutes. Session save, edits, deletes, and face recognition all require a current server-side active session and fresh location verification. Recognition results remain transient in the browser until the verified session save.

Updating/deactivating a location or changing a class assignment increments its revision, invalidating proofs and active sessions already issued against that configuration. Unassigned or inactive classrooms fail closed. Location verification requests use the shared sensitive-request rate limit. There is no grace period: temporary GPS/network failure pauses marking and blocks saving until verification succeeds. The UI does not fill the roster as absent until the backend accepts the final save.

The Attendance page requests a fresh location before manual or scheduled start, discards proof on class change, refreshes verification during long sessions, and obtains another proof before saving. Browser geolocation can be unavailable or denied; in either case attendance is blocked. HTTPS is required by browsers for geolocation outside localhost.

The local-storage migration endpoint does not import sessions or student attendance aggregates: such imports would provide a direct attendance-write bypass. Legacy browser session data is left in local storage for manual reconciliation. Existing MongoDB historical records remain unchanged; old records without verification metadata are legacy and are not retroactively geofence-verified.

## Data handling and limitations

Raw GPS coordinates are used only during verification and are not persisted. Verification records store user/class/location IDs, issuance/expiry, success status implied by record creation, an accuracy band, and revision bindings; the TTL index removes expired proofs. Saved attendance sessions retain classroom ID, verifier ID, verification time, and accuracy band. Admin location audit entries retain actor, action, location ID, changed field names, and timestamp; they do not include coordinate values or student data.

Browser geofencing is a useful control, not proof of physical presence. GPS can drift indoors and browser coordinates can be manipulated. A rotating short-lived classroom QR or trusted campus Wi-Fi/BLE can provide a second factor. Do not describe LBPH plus Haar cascades as liveness detection; photo spoofing remains possible and staff should review uncertain matches.

## Biometric assurance proposal

No liveness model was added because this repository has no consented representative test set or measured operating threshold. NIST's passive PAD evaluation found that results vary by algorithm, use case, and presentation attack type; some attack types remain difficult across implementations ([NISTIR 8491](https://www.nist.gov/publications/face-analysis-technology-evaluation-fate-part-10-performance-passive-software-based)). Any model should be evaluated and reported using the applicable attack types and protocol in [ISO/IEC 30107-3:2023](https://www.iso.org/standard/79520.html), including APCER/BPCER-style error measures; passing one dataset is not a universal liveness guarantee.

For this app, the maintainable next step is a server-issued rotating classroom QR nonce (roughly 30–60 seconds, one use, bound to the active session and class), combined with the existing server-side geofence. This is a room-presence second factor rather than face liveness. If stronger biometric PAD is still required, evaluate an ONNX-compatible MiniFASNet-class model as a replaceable service behind the recognition pipeline, benchmark it against consented print/replay/mask samples and the actual classroom cameras, and keep manual confirmation whenever the PAD result is uncertain or unavailable. Do not ship a blink-only check or report a third-party model as vetted without independent test evidence.

Biometric templates are removed through the existing user deletion controls. Attendance-history and admin-audit retention periods must be set by the institution before production use. This repository does not claim legal compliance. The institution should review user notice/consent, retention, backup access, and incident response with its privacy/legal and IT owners.

## Production verification checklist

No production host or database was accessed during this source change. After deployment to staging, verify the deployed commit, `/api/health`, `/api/auth/csrf`, login, `/api/auth/me`, logout, CSRF-protected writes, same-origin proxy, credentialed CORS preflight, and `Secure; HttpOnly; SameSite=Lax` cookie attributes. Then verify staff receives 403 from all `/api/admin/locations` operations and never receives exact coordinates through class/list/report responses. Exercise an assigned room from inside and outside its boundary, poor accuracy, stale GPS, replay/expiry, class/location revision changes, manual and scheduled start, recognition, final save, and direct API calls. Repeat with a real isolated database and confirm denied requests do not modify attendance. Do not call a smoke test successful when it was skipped or could not reach the configured backend/database.
