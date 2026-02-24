#!/usr/bin/env python3
"""
Run small batch: drift in [0.6,0.8,1.0] x bias in [0.0,0.02] x law=1.0
Saves each run to artifacts/perturbation_strong_drift/run_{idx}_{tag}
"""
import subprocess, sys, shutil, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'artifacts'
BASE_OUT = ART / 'perturbation_v01'
STRONG_OUT = ART / 'perturbation_strong_drift'
STRONG_OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
RUN_SCRIPT = ROOT / 'scripts' / 'run_perturbation.py'

drift_list = [0.6, 0.8, 1.0]
bias_list = [0.0, 0.02]
law = 1.0
cycles = 20

runs = []
for d in drift_list:
    for b in bias_list:
        runs.append((d,b,law))

for idx, (d,b,l) in enumerate(runs, start=1):
    tag = f'd{d}_b{b}_l{l}'.replace('.', 'p')
    dest = STRONG_OUT / f'run_{idx:02d}_{tag}'
    if dest.exists():
        shutil.rmtree(dest)
    # clear base out
    if BASE_OUT.exists():
        shutil.rmtree(BASE_OUT)
    print(f'Run {idx}/{len(runs)}: drift={d} bias={b} law={l}')
    cmd = [PY, str(RUN_SCRIPT), '--cycles', str(cycles), '--drift-shock', str(d), '--bias-shock', str(b), '--law-mult', str(l), '--drift-cycle', '3', '--bias-cycle', '6', '--law-cycle', '9']
    r = subprocess.run(cmd)
    if BASE_OUT.exists():
        shutil.move(str(BASE_OUT), str(dest))
    else:
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'error.json').write_text(json.dumps({'rc': r.returncode}))

print('Strong-drift batch complete. Results in', STRONG_OUT)
