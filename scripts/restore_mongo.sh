#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${MONGODB_URI:?Set MONGODB_URI in the environment}"
: "${MONGODB_DB_NAME:?Set MONGODB_DB_NAME in the environment}"
archive="${1:?Usage: restore_mongo.sh INPUT.archive.gz}"
echo "This replaces collections in $MONGODB_DB_NAME."
read -r -p "Type RESTORE to continue: " answer
[[ "$answer" == RESTORE ]] || { echo "Restore cancelled"; exit 1; }
mongorestore --uri "$MONGODB_URI" --nsInclude "$MONGODB_DB_NAME.*" --archive="$archive" --gzip --drop
