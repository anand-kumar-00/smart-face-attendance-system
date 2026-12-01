#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${FACE_TEMPLATE_DIR:?Set FACE_TEMPLATE_DIR to the private template directory}"
: "${FACE_BACKUP_PASSPHRASE:?Set FACE_BACKUP_PASSPHRASE through a secret manager}"
destination="${1:?Usage: backup_face_templates.sh OUTPUT.enc}"
tar -C "$(dirname "$FACE_TEMPLATE_DIR")" -czf - "$(basename "$FACE_TEMPLATE_DIR")" \
  | openssl enc -aes-256-cbc -salt -pbkdf2 -iter 200000 -pass env:FACE_BACKUP_PASSPHRASE -out "$destination"
chmod 600 "$destination"
echo "Encrypted backup written to $destination"
