#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${MONGODB_URI:?Set MONGODB_URI in the environment}"
: "${MONGODB_DB_NAME:?Set MONGODB_DB_NAME in the environment}"
archive="${1:?Usage: backup_mongo.sh OUTPUT.archive.gz}"
mongodump --uri "$MONGODB_URI" --db "$MONGODB_DB_NAME" --archive="$archive" --gzip
chmod 600 "$archive"
echo "MongoDB archive written to $archive"
