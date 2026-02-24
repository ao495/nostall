#!/usr/bin/env python3
"""Run dense grid over law_scale x drift_shock (drift 0.0..10.0 step 0.2).
Writes per-run artifacts under artifacts/drift_law_dense/run_{idx}_s{scale}_d{drift}/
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
GRID_OUT = ART / 'drift_law_dense'
GRID_OUT.mkdir(parents=True, exist_ok=True)

PY = sys.executable
RUN_SCRIPT = ROOT / 'scripts' / 'run_perturbation.py'

LAW_SCALES = [1,2,3,4,5]
DRIFT_VALUES = [round(x * 0.2, 2) for x in range(0, 51)]  # 0.0 -> 10.0 (51 points)
cycles = 1
law_multiplier = 1.5
drift_cycle = 1

runs = []
for s in LAW_SCALES:
    for d in DRIFT_VALUES:
        runs.append((s, d))

print('Total runs:', len(runs))

for idx, (s, d) in enumerate(runs, start=1):
    tag = f's{s}_d{str(d).replace('.', 'p')}'
    dest = GRID_OUT / f'run_{idx:03d}_{tag}'
    if dest.exists():
        shutil.rmtree(dest)
    print(f'Running [{idx}/{len(runs)}] scale={s} drift={d} -> dest={dest}')

    # ensure BASE_OUT clean
    if BASE_OUT.exists():
        shutil.rmtree(BASE_OUT)

    env = os.environ.copy()
    env['NO_STALL_LAW_SCALE'] = str(s)
    env['NO_STALL_LAW_MULTIPLIER'] = str(law_multiplier)

    cmd = [PY, str(RUN_SCRIPT), '--cycles', str(cycles), '--drift-shock', str(d), '--drift-cycle', str(drift_cycle)]

    # capture output for debugging
    ret = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    # save run log
    try:
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'run.log').write_text(ret.stdout or '', encoding='utf-8')
    except Exception:
        pass

    if ret.returncode != 0:
        print('Run failed:', ret.returncode)

    # move artifacts
    if BASE_OUT.exists():
        try:
            shutil.move(str(BASE_OUT), str(dest))
        except Exception:
            # fallback: copy
            shutil.copytree(str(BASE_OUT), str(dest), dirs_exist_ok=True)
    else:
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'error.json').write_text(json.dumps({'rc': ret.returncode}), encoding='utf-8')

print('Dense Drift x Law grid runs complete. Results in', GRID_OUT)
