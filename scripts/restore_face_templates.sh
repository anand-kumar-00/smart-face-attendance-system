#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${FACE_TEMPLATE_DIR:?Set FACE_TEMPLATE_DIR to the private template directory}"
: "${FACE_BACKUP_PASSPHRASE:?Set FACE_BACKUP_PASSPHRASE through a secret manager}"
archive="${1:?Usage: restore_face_templates.sh BACKUP.enc}"
parent="$(dirname "$FACE_TEMPLATE_DIR")"
mkdir -p "$parent"
temporary="$(mktemp -d "$parent/.face-restore.XXXXXX")"
trap 'rm -rf "$temporary"' EXIT
mkdir "$temporary/extracted"
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:FACE_BACKUP_PASSPHRASE -in "$archive" \
  | tar -xz -C "$temporary/extracted"
restored="$temporary/extracted/$(basename "$FACE_TEMPLATE_DIR")"
[[ -d "$restored" ]] || { echo "Archive does not contain the expected template directory" >&2; exit 1; }
read -r -p "Replace the contents of $FACE_TEMPLATE_DIR? Type RESTORE: " answer
[[ "$answer" == RESTORE ]] || { echo "Restore cancelled"; exit 1; }
if [[ -e "$FACE_TEMPLATE_DIR" ]]; then mv "$FACE_TEMPLATE_DIR" "$temporary/previous"; fi
if ! mv "$restored" "$FACE_TEMPLATE_DIR"; then
  [[ ! -e "$temporary/previous" ]] || mv "$temporary/previous" "$FACE_TEMPLATE_DIR"
  exit 1
fi
chmod 700 "$FACE_TEMPLATE_DIR"
find "$FACE_TEMPLATE_DIR" -type f -exec chmod 600 {} +
echo "Restore completed to $FACE_TEMPLATE_DIR"
