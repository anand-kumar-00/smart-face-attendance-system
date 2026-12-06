# Biometric data governance

## Collection and purpose

When authorized staff enroll a student after recording affirmative consent, the
service captures a camera image in the browser, sends it over HTTPS in
production, derives a normalized 200 × 200 grayscale face crop, then discards
the submitted image. The derived crop is stored as bytes in MongoDB's
`face_templates` collection with the student and owner IDs and an enrollment
timestamp. Recognition loads these templates into the backend matcher at
startup.

Consent records are stored on the student record as `faceConsentAt` (UTC
timestamp) and `faceConsentVersion`. The current consent wording and version
require legal review before production use.

## Legal basis and retention

Legal basis: **[LEGAL REVIEW REQUIRED: choose and document the applicable basis for each deployment jurisdiction before enabling enrollment.]**

Retention period: configured with `FACE_RETENTION_DAYS` (example default: 365
days). Run `python scripts/cleanup_face_templates.py` for a dry run; pass
`--apply` to delete templates older than the configured period and clear their
student consent/enrollment fields. The script requires the backend environment
and MongoDB configuration. Restart the backend after an applied cleanup so
in-memory matchers discard expired templates. Review and schedule the cleanup
policy with the data owner.

## Deletion and backups

Authenticated owners can call `DELETE /api/faces/my-data` to transactionally
remove their face templates and clear biometric enrollment and consent fields.
Deleting one student's face or deleting the student also removes that
student's MongoDB template. These operations remove live records; the
deployment operator must separately expire protected backups under the
approved retention policy.

Back up the `face_templates` collection together with the application database
using MongoDB Atlas backup or an approved MongoDB backup process. Biometric
templates are sensitive data: restrict database and backup access, encrypt
backups, and define backup expiration. Do not copy template records to public
storage.

## Access and storage

Only authenticated API requests can enroll, recognize, or delete templates.
The collection is not exposed as static content. Configure MongoDB with TLS,
private network/database access controls, least-privilege credentials, and
appropriate at-rest encryption. The backend rebuilds its in-memory matcher
from MongoDB at startup; a host's ephemeral filesystem does not affect template
persistence. The MongoDB migration does not import earlier filesystem
templates; startup clears stale registration and consent markers for students
whose template is absent, so they must consent and enroll again.
