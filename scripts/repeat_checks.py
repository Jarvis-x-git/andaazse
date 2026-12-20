"""Exercise the same suite with fresh interpreters and temporary storage each pass."""

import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for i in range(1, 21):
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--disable-warnings"],
        cwd=root,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    if result.returncode:
        print(result.stdout, result.stderr)
        raise SystemExit(result.returncode)
    print(f"Run {i:02}: {result.stdout.strip().splitlines()[-1]}", flush=True)
