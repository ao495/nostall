"""Aggregate fine k-sweep results (artifacts/k_fine_sweep).

Produces `artifacts/k_fine_sweep/summary_k_sweep.json` and CSV/PNG in same folder.
"""
import json
from pathlib import Path
import statistics
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
KS_DIR = ROOT / 'artifacts' / 'k_fine_sweep'
OUT = KS_DIR

def _read_stats(kdir: Path):
    a = kdir / 'A_baseline'
    b = kdir / 'B_local_model'
    def load(dirp):
        runs = sorted(dirp.glob('scheduler_plan_cycle_*.json'))
        heals = []
        drifts = []
        drift_afters = []
        drift_deltas = []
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

    ah, ad, aa_after, aa_delta = load(a)
    bh, bd, ba_after, ba_delta = load(b)
    def stat(arr):
        vals = [float(x) for x in arr if x is not None]
        if not vals:
            return {'n':0}
        return {'n': len(vals), 'mean': statistics.mean(vals), 'stdev': statistics.stdev(vals) if len(vals)>1 else 0.0}
    return {
        'A': {'heal': stat(ah), 'drift': stat(ad)},
        'B': {'heal': stat(bh), 'drift': stat(bd), 'drift_after': stat(ba_after), 'drift_delta': stat(ba_delta)}
    }

def main():
    results = {}
    for kdir in sorted(KS_DIR.glob('k_*')):
        try:
            kval = float(str(kdir.name).split('_')[1])
        except Exception:
            continue
        results[kval] = _read_stats(kdir)

    # write summary json
    (OUT / 'summary_k_sweep.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')

    # CSV overview
    csvp = OUT / 'k_sweep_summary.csv'
    with csvp.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['k','A_heal_mean','A_drift_mean','B_heal_mean','B_drift_mean','B_drift_after_mean','B_drift_delta_mean'])
        for k, v in sorted(results.items()):
            A = v.get('A', {})
            B = v.get('B', {})
            w.writerow([
                k,
                A.get('heal', {}).get('mean'),
                A.get('drift', {}).get('mean'),
                B.get('heal', {}).get('mean'),
                B.get('drift', {}).get('mean'),
                B.get('drift_after', {}).get('mean'),
                B.get('drift_delta', {}).get('mean'),
            ])

    # simple plot: drift_delta_mean vs k
    ks = sorted(results.keys())
    deltas = [results[k]['B'].get('drift_delta', {}).get('mean') or 0.0 for k in ks]
    plt.figure(figsize=(6,3))
    plt.plot(ks, deltas, marker='o')
    plt.xlabel('k')
    plt.ylabel('B drift_delta_mean')
    plt.title('k-fine-sweep: drift_delta_mean')
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(OUT / 'k_sweep_drift_delta.png', dpi=150)

    # choose best k by max drift_delta_mean (simple)
    best = max(ks, key=lambda k: (results[k]['B'].get('drift_delta', {}).get('mean') or 0.0)) if ks else None
    print('Wrote', OUT / 'summary_k_sweep.json')
    print('Wrote', csvp)
    print('Best k (by drift_delta_mean):', best)
    if best is not None:
        print('Best metrics:', results[best])

if __name__ == '__main__':
    main()
