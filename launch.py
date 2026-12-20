"""Local launcher for the packaged app. Keep imports here in the standard library."""

import argparse
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
URL = "http://127.0.0.1:8000"


def open_when_ready():
    for _ in range(60):
        try:
            with socket.create_connection(("127.0.0.1", 8000), timeout=0.2):
                webbrowser.open(URL)
                return
        except OSError:
            time.sleep(0.25)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--aws", action="store_true", help="Install the optional cloud dependencies"
    )
    parser.add_argument(
        "--prepare",
        action="store_true",
        help="Download and check the CPU speech model, then exit",
    )
    args = parser.parse_args()
    if not (ROOT / "frontend/out/index.html").is_file():
        raise SystemExit(
            "Build the frontend first. Run npm ci and npm run build inside frontend."
        )
    if not PYTHON.is_file():
        if sys.version_info[:2] not in {(3, 11), (3, 12), (3, 13)}:
            raise SystemExit("Use Python 3.11, 3.12 or 3.13 to create the project environment.")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    requirements = "requirements-aws.txt" if args.aws else "requirements.txt"
    spec = (ROOT / "requirements.txt").read_bytes() + (ROOT / requirements).read_bytes()
    marker = VENV / (".installed-" + requirements)
    if not marker.is_file() or marker.read_bytes() != spec:
        subprocess.run(
            [
                str(PYTHON),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-r",
                requirements,
            ],
            cwd=ROOT,
            check=True,
        )
        marker.write_bytes(spec)
    if args.prepare:
        subprocess.run([str(PYTHON), "-m", "scripts.prepare"], check=True, cwd=ROOT)
        return
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", 8000))
        except OSError as exc:
            raise SystemExit("Port 8000 is in use. Close the other server first.") from exc
    print(f"Opening Andaaz Se at {URL}. Press Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        Thread(target=open_when_ready, daemon=True).start()
    subprocess.run(
        [
            str(PYTHON),
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
            "--no-access-log",
        ],
        cwd=ROOT,
        check=True,
    )


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        pass
