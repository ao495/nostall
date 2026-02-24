"""Aggregate results from k_exp_sweep into summary JSON/CSV/PNG."""
import json
from pathlib import Path
import statistics
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'artifacts' / 'k_exp_sweep'
OUT = ROOT / 'artifacts' / 'k_exp_sweep'
TAIL_N = 20
STABLE_EPS = 0.01
STABLE_STREAK = 5

def _read_group(dirp: Path):
    runs = sorted(dirp.glob('scheduler_plan_cycle_*.json'))
    drifts_after = []
    drift_deltas = []
    for r in runs:
        try:
            j = json.loads(r.read_text(encoding='utf-8'))
            inp = j.get('inputs', {}) if isinstance(j.get('inputs'), dict) else {}
            dt = j.get('decision_trace', {}) if isinstance(j.get('decision_trace'), dict) else {}
            hi = dt.get('heal_info', {}) if isinstance(dt.get('heal_info'), dict) else {}
            da = inp.get('drift_after_coupled') or hi.get('drift_after_coupled')
            dd = inp.get('drift_delta_coupled') or hi.get('drift_delta_coupled')
            drifts_after.append(da)
            drift_deltas.append(dd)
        except Exception:
            drifts_after.append(None)
            drift_deltas.append(None)
    return drifts_after, drift_deltas

def stat(arr):
    vals = [float(x) for x in arr if x is not None]
    if not vals:
        return {'n':0}
    return {'n': len(vals), 'mean': statistics.mean(vals), 'stdev': statistics.stdev(vals) if len(vals)>1 else 0.0}


def attractor_stats(drift_after_arr):
    vals = [float(x) for x in drift_after_arr if x is not None]
    if not vals:
        return {
            'equilibrium': None,
            'distance_mean': None,
            'distance_max': None,
            'stabilization_cycle': None,
            're_divergence_count': 0,
        }

    tail = vals[-min(TAIL_N, len(vals)):]
    equilibrium = statistics.mean(tail)
    distances = [abs(v - equilibrium) for v in vals]
    stable_flags = [d <= STABLE_EPS for d in distances]

    stabilization_cycle = None
    for i in range(0, len(stable_flags) - STABLE_STREAK + 1):
        if all(stable_flags[i:i + STABLE_STREAK]):
            stabilization_cycle = i + 1
            break

    re_divergence_count = 0
    if stabilization_cycle is not None:
        in_stable = True
        for flag in stable_flags[stabilization_cycle - 1:]:
            if in_stable and not flag:
                re_divergence_count += 1
                in_stable = False
            elif not in_stable and flag:
                in_stable = True

    return {
        'equilibrium': equilibrium,
        'distance_mean': statistics.mean(distances),
        'distance_max': max(distances),
        'stabilization_cycle': stabilization_cycle,
        're_divergence_count': re_divergence_count,
    }

def main():
    results = {}
    ks = sorted([p for p in BASE.glob('k_*') if p.is_dir()])
    for kdir in ks:
        kname = kdir.name
        a_dir = kdir / 'A_baseline'
        b_dirs = list(kdir.glob('B_exp_*'))
        A = {'drift_after': {'n':0}, 'drift_delta': {'n':0}}
        B = {'drift_after': {'n':0}, 'drift_delta': {'n':0}}
        if a_dir.exists():
            da, dd = _read_group(a_dir)
            A = {
                'drift_after': stat(da),
                'drift_delta': stat(dd),
                'attractor': attractor_stats(da),
            }
        if b_dirs:
            # assume single
            bd, bdd = _read_group(b_dirs[0])
            B = {
                'drift_after': stat(bd),
                'drift_delta': stat(bdd),
                'attractor': attractor_stats(bd),
            }
        results[kname] = {'A_baseline': A, 'B_exp': B}

    (OUT / 'k_exp_sweep_summary.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')

    # CSV
    csvp = OUT / 'k_exp_sweep_summary.csv'
    with csvp.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow([
            'k', 'group', 'drift_after_mean', 'drift_delta_mean',
            'attractor_equilibrium', 'distance_to_attractor_mean', 'distance_to_attractor_max',
            'stabilization_cycle', 're_divergence_count',
        ])
        for kname, v in results.items():
            w.writerow([
                kname, 'A_baseline',
                v['A_baseline']['drift_after'].get('mean'),
                v['A_baseline']['drift_delta'].get('mean'),
                v['A_baseline']['attractor'].get('equilibrium'),
                v['A_baseline']['attractor'].get('distance_mean'),
                v['A_baseline']['attractor'].get('distance_max'),
                v['A_baseline']['attractor'].get('stabilization_cycle'),
                v['A_baseline']['attractor'].get('re_divergence_count'),
            ])
            w.writerow([
                kname, 'B_exp',
                v['B_exp']['drift_after'].get('mean'),
                v['B_exp']['drift_delta'].get('mean'),
                v['B_exp']['attractor'].get('equilibrium'),
                v['B_exp']['attractor'].get('distance_mean'),
                v['B_exp']['attractor'].get('distance_max'),
                v['B_exp']['attractor'].get('stabilization_cycle'),
                v['B_exp']['attractor'].get('re_divergence_count'),
            ])

    # plots
    ks_sorted = sorted(results.keys(), key=lambda s: float(s.split('_',1)[1].replace('_','.')))
    a_vals = [results[k]['A_baseline']['drift_after'].get('mean') or 0.0 for k in ks_sorted]
    b_vals = [results[k]['B_exp']['drift_after'].get('mean') or 0.0 for k in ks_sorted]
    x = [float(k.split('_',1)[1].replace('_','.')) for k in ks_sorted]

    plt.figure(figsize=(6,4))
    plt.plot(x, a_vals, marker='o', label='A_baseline')
    plt.plot(x, b_vals, marker='o', label='B_exp')
    plt.xlabel('k (exp)')
    plt.ylabel('drift_after_mean')
    plt.title('k exp sweep: drift_after_mean')
    plt.legend()
    plt.tight_layout()
    plt.savefig(OUT / 'k_exp_sweep_drift_after.png', dpi=150)

    bd_vals = [results[k]['B_exp']['drift_delta'].get('mean') or 0.0 for k in ks_sorted]
    plt.figure(figsize=(6,4))
    plt.plot(x, bd_vals, marker='o', color='C1')
    plt.xlabel('k (exp)')
    plt.ylabel('drift_delta_mean (B_exp)')
    plt.title('k exp sweep: drift_delta_mean (B)')
    plt.tight_layout()
    plt.savefig(OUT / 'k_exp_sweep_drift_delta.png', dpi=150)

    print('Wrote', OUT / 'k_exp_sweep_summary.json')
    print('Wrote', csvp)

if __name__ == '__main__':
    main()
