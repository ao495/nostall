#!/usr/bin/env python3
"""
Run a sensitivity grid over NO_STALL_LAW_SCALE and NO_STALL_LAW_MULTIPLIER.
Saves each run under artifacts/perturbation_law_grid/run_{idx}_s{scale}_m{mult}/
"""
import subprocess
import sys
from pathlib import Path
import shutil
import json
import os

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'artifacts'
BASE_OUT = ART / 'perturbation_v01'
GRID_OUT = ART / 'perturbation_law_grid'
GRID_OUT.mkdir(parents=True, exist_ok=True)

PY = sys.executable
RUN_SCRIPT = ROOT / 'scripts' / 'run_perturbation.py'

law_scales = [1, 2, 3, 4, 5]
law_mults = [1.0, 1.5, 2.0]
cycles = 20

runs = []
for s in law_scales:
    for m in law_mults:
        runs.append((s, m))

print('Total runs:', len(runs))

for idx, (s, m) in enumerate(runs, start=1):
    tag = f's{s}_m{str(m).replace('.', 'p')}'
    dest = GRID_OUT / f'run_{idx:03d}_{tag}'
    if dest.exists():
        shutil.rmtree(dest)
    print(f'Running [{idx}/{len(runs)}] scale={s} mult={m} -> dest={dest}')

    # ensure BASE_OUT clean
    if BASE_OUT.exists():
        shutil.rmtree(BASE_OUT)

    env = os.environ.copy()
    env['NO_STALL_LAW_SCALE'] = str(s)
    env['NO_STALL_LAW_MULTIPLIER'] = str(m)
    # call run_perturbation.py with law-mult for compatibility, keep drift/bias 0
    cmd = [PY, str(RUN_SCRIPT), '--cycles', str(cycles), '--drift-shock', '0.0', '--bias-shock', '0.0', '--law-mult', str(m), '--drift-cycle', '3', '--bias-cycle', '6', '--law-cycle', '9']
    ret = subprocess.run(cmd, env=env)
    if ret.returncode != 0:
        print('Run failed:', ret.returncode)
    # move artifacts
    if BASE_OUT.exists():
        shutil.move(str(BASE_OUT), str(dest))
    else:
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'error.json').write_text(json.dumps({'rc': ret.returncode}))

print('Law sensitivity grid complete. Results in', GRID_OUT)
