#!/usr/bin/env python3
"""
Run grid over law_scale x drift_shock.
Saves each run under artifacts/perturbation_drift_law_grid/run_{idx}_s{scale}_d{drift}/
Also writes a verification file with reported drift_initial from scheduler_cycle_001.json.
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
GRID_OUT = ART / 'perturbation_drift_law_grid'
GRID_OUT.mkdir(parents=True, exist_ok=True)
LOG_DIR = ART / 'perturbation_drift_law_grid_logs'
LOG_DIR.mkdir(parents=True, exist_ok=True)

PY = sys.executable
RUN_SCRIPT = ROOT / 'scripts' / 'run_perturbation.py'

law_scales = [1,2,3,4,5]
drift_vals = [0.0, 0.1, 0.2, 0.4, 0.8, 1.2]
# keep multiplier fixed for this experiment
law_multiplier = 1.5
cycles = 20
drift_cycle = 1
bias_shock = 0.0

runs = []
for s in law_scales:
    for d in drift_vals:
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

    # pass drift via CLI; pass law multiplier via env (avoid CLI law flags which
    # can clear/override other explicit shock args in the target script)
    cmd = [PY, str(RUN_SCRIPT), '--cycles', str(cycles), '--drift-shock', str(d), '--drift-cycle', str(drift_cycle), '--bias-cycle', '6']
    if bias_shock and float(bias_shock) != 0.0:
        cmd.extend(['--bias-shock', str(bias_shock)])
    # capture stdout/stderr per run for diagnosis
    ret = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    # write run log for post-mortem
    try:
        log_path = LOG_DIR / f'run_{idx:03d}_{tag}.log'
        log_path.write_text(ret.stdout or '', encoding='utf-8')
    except Exception:
        pass
    if ret.returncode != 0:
        print('Run failed:', ret.returncode)
    # move artifacts
    if BASE_OUT.exists():
        shutil.move(str(BASE_OUT), str(dest))
    else:
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'error.json').write_text(json.dumps({'rc': ret.returncode}))

    # verification: read scheduler_cycle_001.json if present and write a small summary
    sched_1 = dest / 'scheduler_cycle_001.json'
    summary = {'run': dest.name, 'scale': s, 'drift_requested': d}
    if sched_1.exists():
        try:
            j = json.loads(sched_1.read_text(encoding='utf-8'))
            inputs = j.get('inputs', {}) if isinstance(j.get('inputs'), dict) else {}
            dt = j.get('decision_trace', {}) if isinstance(j.get('decision_trace'), dict) else {}
            summary['reported_inputs_drift_initial'] = inputs.get('drift_initial')
            summary['reported_dt_drift_initial'] = dt.get('drift_initial')
            # heal and law info
            hi = dt.get('heal_priority') if isinstance(dt.get('heal_priority'), (int, float)) else None
            if hi is None:
                hi = (dt.get('heal_info') or {}).get('heal_priority') if isinstance((dt.get('heal_info') or {}).get('heal_priority'), (int, float)) else None
            summary['sched_heal_priority'] = hi
            summary['sched_law_influence'] = dt.get('law_influence') or (j.get('inputs') or {}).get('law_influence')
        except Exception:
            pass
    (dest / 'verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))

print('Drift x Law grid runs complete. Results in', GRID_OUT)
