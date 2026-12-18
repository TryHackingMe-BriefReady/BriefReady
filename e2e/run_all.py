"""Runs every test layer in order and prints one summary.

    python e2e/run_all.py            everything (about 4 to 5 minutes)
    python e2e/run_all.py --fast     skip the browser tests (about 30 seconds)

Run it from the project root (the folder that contains `backend` and `frontend`).
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NPX = "npx.cmd" if sys.platform.startswith("win") else "npx"

LAYERS = [
    ("Backend: all unit and API tests", [sys.executable, "-m", "pytest", "-q"], ROOT / "backend"),
    ("Frontend: type check", [NPX, "tsc", "--noEmit"], ROOT / "frontend"),
    ("Frontend: unit tests", [NPX, "vitest", "run"], ROOT / "frontend"),
    ("Browser: full journeys (backend + frontend together)", [sys.executable, "-m", "pytest", "-q"], ROOT / "e2e"),
]


def main() -> int:
    layers = LAYERS[:-1] if "--fast" in sys.argv else LAYERS
    results = []
    for name, cmd, cwd in layers:
        print(f"\n=== {name} ===", flush=True)
        start = time.time()
        code = subprocess.run(cmd, cwd=cwd).returncode
        results.append((name, code, time.time() - start))
    print("\n================ SUMMARY ================")
    for name, code, secs in results:
        print(f"{'PASS' if code == 0 else 'FAIL'}  {name}  ({secs:.0f}s)")
    return 0 if all(code == 0 for _, code, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
