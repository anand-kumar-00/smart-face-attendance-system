"""List and optionally delete templates older than FACE_RETENTION_DAYS."""
import argparse
import os
import time
from pathlib import Path

directory = Path(os.environ.get("FACE_TEMPLATE_DIR", "backend/uploads/face_templates"))
days = int(os.environ.get("FACE_RETENTION_DAYS", "365"))
parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true", help="Delete listed files; default is dry run")
args = parser.parse_args()
cutoff = time.time() - days * 86400
expired = [path for path in directory.glob("*.npz") if path.stat().st_mtime < cutoff]
print(f"{'Deleting' if args.apply else 'Dry run'}: {len(expired)} template(s) older than {days} days")
for path in expired:
    print(path)
    if args.apply:
        path.unlink()
