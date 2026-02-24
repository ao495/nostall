#!/usr/bin/env python3
"""
Dry-run wrapper: run a short 5-cycle check using `run200_runner.py`.
"""
import subprocess
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "scripts" / "run200_runner.py"
PY = sys.executable

# run 5 cycles with clear state
subprocess.run([PY, str(RUNNER), "--cycles", "5", "--clear"], check=False)
print("Dryrun complete. Check artifacts/run200/")
