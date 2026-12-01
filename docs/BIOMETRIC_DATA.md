# Biometric data governance

## Collection and purpose

When an authorized staff member enrolls a student after recording the student's affirmative consent, the service captures a camera image in the browser, sends it over HTTPS in production, derives a normalized 200 × 200 grayscale face crop, then discards the submitted image. The derived template is stored as an `.npz` file named with a SHA-256 digest of the student identifier. Recognition compares new camera captures with enrolled templates for attendance.

Consent records are stored on the student record as `faceConsentAt` (UTC timestamp) and `faceConsentVersion`. The current consent wording and version require legal review before production use.

## Legal basis and retention

Legal basis: **[LEGAL REVIEW REQUIRED: choose and document the applicable basis for each deployment jurisdiction before enabling enrollment.]**

Retention period: configured with `FACE_RETENTION_DAYS` (example default: 365 days). `python scripts/cleanup_face_templates.py` is a dry run; pass `--apply` to delete files older than the configured period. Because file age is used as the retention proxy, review and schedule the cleanup policy with the data owner.

## Deletion

Authenticated owners can call `DELETE /api/faces/my-data` to remove their students' face-template files and clear biometric enrollment and consent fields. Deleting a student also deletes its face template. The deployment operator must also expire encrypted backups according to the approved retention policy; deleting live files does not remove previously made backups.

## Access and storage

Only authenticated API requests can enroll, recognize, or delete templates. The template directory is not mounted as static content. Keep `FACE_TEMPLATE_DIR` on persistent private storage accessible only to the application service account and administrators responsible for backups. A host with ephemeral storage can lose templates on restart; a shared or public directory can expose biometric data and is not suitable.
