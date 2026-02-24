"""Aggregate A/B exponential vs linear comparison results.

Reads `artifacts/ab_exp_compare/A_linear` and `.../B_exp` and writes summary JSON/CSV/PNG.
"""
import json
from pathlib import Path
import statistics
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'artifacts' / 'ab_exp_compare'
OUT = BASE
TAIL_N = 20
STABLE_EPS = 0.01
STABLE_STREAK = 5

def _read(dirp: Path):
    runs = sorted(dirp.glob('scheduler_plan_cycle_*.json'))
    heals, drifts, drift_afters, drift_deltas = [], [], [], []
    for r in runs:
        try:
            j = json.loads(r.read_text(encoding='utf-8'))
            inp = j.get('inputs', {}) if isinstance(j.get('inputs'), dict) else {}
            dt = j.get('decision_trace', {}) if isinstance(j.get('decision_trace'), dict) else {}
            hi = dt.get('heal_info', {}) if isinstance(dt.get('heal_info'), dict) else {}
            heals.append(hi.get('heal_priority'))
            drifts.append(inp.get('drift_initial'))
            drift_afters.append(inp.get('drift_after_coupled') or hi.get('drift_after_coupled'))
            drift_deltas.append(inp.get('drift_delta_coupled') or hi.get('drift_delta_coupled'))
        except Exception:
            heals.append(None)
            drifts.append(None)
            drift_afters.append(None)
            drift_deltas.append(None)
    return heals, drifts, drift_afters, drift_deltas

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
    a_dir = BASE / 'A_linear'
    b_dir = BASE / 'B_exp'
    A = {}
    B = {}
    if a_dir.exists():
        ah, ad, aa_after, aa_delta = _read(a_dir)
        A = {
            'heal': stat(ah),
            'drift': stat(ad),
            'drift_after': stat(aa_after),
            'drift_delta': stat(aa_delta),
            'attractor': attractor_stats(aa_after),
        }
    if b_dir.exists():
        bh, bd, ba_after, ba_delta = _read(b_dir)
        B = {
            'heal': stat(bh),
            'drift': stat(bd),
            'drift_after': stat(ba_after),
            'drift_delta': stat(ba_delta),
            'attractor': attractor_stats(ba_after),
        }

    results = {'A_linear': A, 'B_exp': B}
    (OUT / 'ab_exp_compare_summary.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')

    # CSV
    csvp = OUT / 'ab_exp_compare_summary.csv'
    with csvp.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow([
            'group', 'heal_mean', 'drift_mean', 'drift_after_mean', 'drift_delta_mean',
            'attractor_equilibrium', 'distance_to_attractor_mean', 'distance_to_attractor_max',
            'stabilization_cycle', 're_divergence_count',
        ])
        for name, v in results.items():
            w.writerow([
                name,
                v.get('heal', {}).get('mean'),
                v.get('drift', {}).get('mean'),
                v.get('drift_after', {}).get('mean'),
                v.get('drift_delta', {}).get('mean'),
                v.get('attractor', {}).get('equilibrium'),
                v.get('attractor', {}).get('distance_mean'),
                v.get('attractor', {}).get('distance_max'),
                v.get('attractor', {}).get('stabilization_cycle'),
                v.get('attractor', {}).get('re_divergence_count'),
            ])

    # simple bar plot of drift_after_mean
    labels = ['A_linear','B_exp']
    vals = [results.get('A_linear', {}).get('drift_after', {}).get('mean') or 0.0,
            results.get('B_exp', {}).get('drift_after', {}).get('mean') or 0.0]
    plt.figure(figsize=(4,3))
    plt.bar(labels, vals, color=['#1f77b4','#ff7f0e'])
    plt.ylabel('drift_after_mean')
    plt.title('A/B: drift_after_mean (linear vs exp)')
    plt.tight_layout()
    plt.savefig(OUT / 'ab_exp_compare_drift_after.png', dpi=150)

    print('Wrote', OUT / 'ab_exp_compare_summary.json')
    print('Wrote', csvp)

if __name__ == '__main__':
    main()
