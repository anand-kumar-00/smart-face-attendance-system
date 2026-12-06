"""Create the backend environment if needed, then start the development API."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
VENV_DIR = BACKEND_DIR / "venv"
REQUIREMENTS_FILE = BACKEND_DIR / "requirements.txt"


def main() -> int:
    python = VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)

    requirements_hash = hashlib.sha256(REQUIREMENTS_FILE.read_bytes()).hexdigest()
    install_marker = VENV_DIR / ".requirements.sha256"
    if not install_marker.exists() or install_marker.read_text().strip() != requirements_hash:
        subprocess.run(
            [str(python), "-m", "pip", "install", "-r", str(REQUIREMENTS_FILE)],
            cwd=BACKEND_DIR,
            check=True,
        )
        install_marker.write_text(requirements_hash)

    host = "0.0.0.0" if os.environ.get("CODESPACE_NAME") else "127.0.0.1"
    return subprocess.run(
        [
            str(python),
            "-m",
            "uvicorn",
            "app.main:app",
            "--reload",
            "--host",
            host,
            "--port",
            "8000",
        ],
        cwd=BACKEND_DIR,
        check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
