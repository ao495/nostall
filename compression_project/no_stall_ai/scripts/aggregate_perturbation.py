import os
import glob
import json
import numpy as np

DIR = os.path.join('artifacts', 'perturbation_v01')
files = sorted(glob.glob(os.path.join(DIR, 'cycle_*.json')))

drifts = []
biases = []
heal_p = []
heal_ts = []
shock_points = []

for fp in files:
    with open(fp, 'r', encoding='utf-8') as f:
        row = json.load(f)

    # attempt several likely locations
    r = row.get('row', {})
    ge = r.get('goal_evolution') or r.get('evolution') or {}
    zd = ge.get('zero_drift')
    if zd is None:
        zd = r.get('drift')
    drifts.append(zd if zd is not None else 0.0)

    df = ge.get('drift_forecast') or ge.get('signals', {}).get('drift_forecast') or {}
    bc = df.get('bias_correction')
    if bc is None:
        bc = r.get('bias_correction')
    biases.append(bc if bc is not None else 0.0)

    # robustly find heal_info.heal_priority in several possible locations
    hi = None
    # common locations
    candidates = [
        row.get('scheduler', {}),
        row.get('decision_trace', {}),
        row.get('row', {}).get('scheduler', {}),
        row.get('row', {}).get('decision_trace', {}),
        row.get('row', {}).get('plan', {}),
    ]
    for c in candidates:
        if not isinstance(c, dict):
            continue
        dt = c.get('decision_trace') or c
        if isinstance(dt, dict) and 'heal_info' in dt:
            hi = dt.get('heal_info')
            break
    # fallback: nested heal_info anywhere under 'row'
    if hi is None:
        r = row.get('row', {})
        if isinstance(r, dict):
            if 'heal_info' in r:
                hi = r.get('heal_info')
            else:
                # shallow search for heal_info keys
                for v in r.values():
                    if isinstance(v, dict) and 'heal_info' in v:
                        hi = v.get('heal_info')
                        break

    # if not found in the cycle record, try the scheduler counterpart file
    if not (hi and isinstance(hi, dict) and 'heal_priority' in hi):
        # derive scheduler file path
        base = os.path.basename(fp)
        sched_name = base.replace('cycle_', 'scheduler_cycle_')
        sched_fp = os.path.join(DIR, sched_name)
        if os.path.exists(sched_fp):
            try:
                with open(sched_fp, 'r', encoding='utf-8') as sf:
                    srow = json.load(sf)
                # attempt same extraction on scheduler file
                s_sched = srow.get('scheduler') or srow
                s_dt = s_sched.get('decision_trace') or srow.get('decision_trace') or {}
                s_hi = s_dt.get('heal_info') or srow.get('heal_info')
                if isinstance(s_hi, dict) and 'heal_priority' in s_hi:
                    hi = s_hi
            except Exception:
                pass

    if hi and isinstance(hi, dict) and 'heal_priority' in hi:
        heal_p.append(hi.get('heal_priority'))
        heal_ts.append(hi.get('heal_priority'))
    else:
        heal_ts.append(None)

    if 'perturbation' in row:
        shock_points.append(row['perturbation'])

summary = {
    'drift_stats': {
        'mean': float(np.mean(drifts)),
        'std': float(np.std(drifts)),
        'min': float(np.min(drifts)),
        'max': float(np.max(drifts))
    },
    'bias_stats': {
        'mean': float(np.mean(biases)),
        'std': float(np.std(biases)),
        'min': float(np.min(biases)),
        'max': float(np.max(biases))
    },
    'heal_priority': {
        'mean': float(np.mean(heal_p)) if heal_p else None,
        'std': float(np.std(heal_p)) if heal_p else None,
        'time_series': heal_ts
    },
    'shock_points': shock_points,
    'n_cycles': len(files)
}

with open(os.path.join(DIR, 'summary.json'), 'w', encoding='utf-8') as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)

print('wrote', os.path.join(DIR, 'summary.json'))
