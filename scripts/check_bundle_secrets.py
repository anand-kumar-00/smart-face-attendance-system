"""Fail if deployment-only secret values or backend setting names appear in dist/."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
dist = root / "frontend" / "dist"
if not dist.exists():
    raise SystemExit("frontend/dist does not exist; build the frontend first")
bundle = b"\n".join(path.read_bytes() for path in dist.rglob("*") if path.is_file())
leaks = []
if b"JWT_SECRET" in bundle:
    leaks.append("JWT_SECRET variable name")
if b"MONGODB_URI" in bundle:
    leaks.append("MONGODB_URI variable name")

for env_file in (root / "backend" / ".env", root / "frontend" / ".env", root / "frontend" / ".env.live"):
    if not env_file.exists():
        continue
    for line in env_file.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if not separator:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if not value or value.startswith("#"):
            continue
        if any(marker in key.upper() for marker in ("SECRET", "PASSWORD", "MONGODB_URI", "TOKEN")):
            if len(value) >= 8 and value.encode() in bundle:
                leaks.append(f"value from {env_file.name}:{key.strip()}")

if leaks:
    print("FAIL bundle contains: " + ", ".join(leaks))
    sys.exit(1)
print("PASS bundle contains no backend secret names or configured secret values")
