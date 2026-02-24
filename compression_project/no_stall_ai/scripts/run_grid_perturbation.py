#!/usr/bin/env python3
"""
Orchestrate grid runs for run_perturbation.py.
Saves each run's artifacts to artifacts/perturbation_grid/run_{idx}_{tag}/
"""
import subprocess
import sys
from pathlib import Path
import shutil
import json

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'artifacts'
BASE_OUT = ART / 'perturbation_v01'
GRID_OUT = ART / 'perturbation_grid'
GRID_OUT.mkdir(parents=True, exist_ok=True)

PY = sys.executable
RUN_SCRIPT = ROOT / 'scripts' / 'run_perturbation.py'

# middle grid
drift_list = [0.0, 0.05, 0.1, 0.15, 0.2]
bias_list = [0.0, 0.005, 0.01, 0.015, 0.02]
law_list = [1.0, 1.25, 1.5, 1.75]

cycles = 20

runs = []
for d in drift_list:
    for b in bias_list:
        for l in law_list:
            runs.append((d, b, l))

print('Total runs:', len(runs))

for idx, (d, b, l) in enumerate(runs, start=1):
    tag = f'd{d}_b{b}_l{l}'.replace('.', 'p')
    dest = GRID_OUT / f'run_{idx:03d}_{tag}'
    if dest.exists():
        shutil.rmtree(dest)
    print(f'Running [{idx}/{len(runs)}] drift={d} bias={b} law={l} -> dest={dest}')

    # ensure BASE_OUT clean
    if BASE_OUT.exists():
        shutil.rmtree(BASE_OUT)

    cmd = [PY, str(RUN_SCRIPT), '--cycles', str(cycles), '--drift-shock', str(d), '--bias-shock', str(b), '--law-mult', str(l), '--drift-cycle', '3', '--bias-cycle', '6', '--law-cycle', '9']
    ret = subprocess.run(cmd)
    if ret.returncode != 0:
        print('Run failed:', ret.returncode)
    # move artifacts
    if BASE_OUT.exists():
        shutil.move(str(BASE_OUT), str(dest))
    else:
        dest.mkdir(parents=True, exist_ok=True)
        # create marker
        (dest / 'error.json').write_text(json.dumps({'rc': ret.returncode}))

print('Grid runs complete. Results in', GRID_OUT)
