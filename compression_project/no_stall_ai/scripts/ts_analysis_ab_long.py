"""Time-series analysis for long A/B (linear vs exp k=1.05).

Produces plots and a short executive summary under
`artifacts/ab_long_exp_k1_05/ts_analysis/`.
"""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import csv

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'artifacts' / 'ab_long_exp_k1_05'
OUT = BASE / 'ts_analysis'
OUT.mkdir(parents=True, exist_ok=True)

def read_series(dirp: Path):
    files = sorted(dirp.glob('scheduler_plan_cycle_*.json'))
    drift_initial = []
    drift_after = []
    drift_delta = []
    heal = []
    for f in files:
        try:
            j = json.loads(f.read_text(encoding='utf-8'))
            inp = j.get('inputs', {}) if isinstance(j.get('inputs'), dict) else {}
            dt = j.get('decision_trace', {}) if isinstance(j.get('decision_trace'), dict) else {}
            hi = dt.get('heal_info', {}) if isinstance(dt.get('heal_info'), dict) else {}
            drift_initial.append(inp.get('drift_initial'))
            da = inp.get('drift_after_coupled', None)
            if da is None:
                da = hi.get('drift_after_coupled')
            drift_after.append(da)
            dd = inp.get('drift_delta_coupled', None)
            if dd is None:
                dd = hi.get('drift_delta_coupled')
            drift_delta.append(dd)
            heal.append(hi.get('heal_priority'))
        except Exception:
            drift_initial.append(None)
            drift_after.append(None)
            drift_delta.append(None)
            heal.append(None)
    return np.array(drift_initial, dtype=float), np.array(drift_after, dtype=float), np.array(drift_delta, dtype=float), np.array(heal, dtype=float)

def rolling_std(x, window=5):
    if len(x) < window:
        return np.full_like(x, np.nan)
    out = np.full(len(x), np.nan)
    for i in range(window-1, len(x)):
        out[i] = np.std(x[i-window+1:i+1])
    return out

def acf(x, nlags=20):
    x = np.asarray(x)
    n = len(x)
    x = x - np.nanmean(x)
    denom = np.nansum(x*x)
    ac = []
    for k in range(nlags+1):
        num = np.nansum(x[:n-k]*x[k:]) if k < n else 0.0
        ac.append((num/denom) if denom != 0 else 0.0)
    return np.array(ac)

def analyze_group(name, dirp):
    di, da, dd, h = read_series(dirp)
    n = len(di)
    idx = np.arange(1, n+1)

    # Time series plot
    plt.figure(figsize=(10,6))
    plt.plot(idx, di, label='drift_initial', alpha=0.7)
    plt.plot(idx, da, label='drift_after', alpha=0.9)
    plt.plot(idx, dd, label='drift_delta', alpha=0.9)
    plt.xlabel('cycle')
    plt.ylabel('value')
    plt.title(f'{name}: drift time series')
    plt.legend()
    plt.tight_layout()
    plt.savefig(OUT / f'{name}_timeseries.png', dpi=150)
    plt.close()

    # Rolling std for drift_after
    rs = rolling_std(da, window=5)
    plt.figure(figsize=(8,3))
    plt.plot(idx, rs, label='rolling_std(drift_after,w=5)')
    plt.xlabel('cycle')
    plt.ylabel('std')
    plt.title(f'{name}: rolling std (drift_after)')
    plt.tight_layout()
    plt.savefig(OUT / f'{name}_rolling_std.png', dpi=150)
    plt.close()

    # ACF for drift_after
    ac = acf(da, nlags=40)
    plt.figure(figsize=(6,3))
    plt.stem(range(len(ac)), ac)
    plt.xlabel('lag')
    plt.ylabel('ACF')
    plt.title(f'{name}: ACF (drift_after)')
    plt.tight_layout()
    plt.savefig(OUT / f'{name}_acf.png', dpi=150)
    plt.close()

    summary = {
        'n_cycles': int(n),
        'drift_initial_mean': float(np.nanmean(di)),
        'drift_after_mean': float(np.nanmean(da)),
        'drift_delta_mean': float(np.nanmean(dd)),
        'drift_after_std': float(np.nanstd(da)),
        'drift_after_rolling_std_mean': float(np.nanmean(rs)),
        'heal_mean': float(np.nanmean(h)),
    }
    return summary

def main():
    a_dir = BASE / 'A_linear'
    b_dir = BASE / 'B_exp_1_05'
    out = {}
    if a_dir.exists():
        out['A_linear'] = analyze_group('A_linear', a_dir)
    if b_dir.exists():
        out['B_exp_1_05'] = analyze_group('B_exp_1_05', b_dir)

    (OUT / 'ts_summary.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')

    # executive summary text
    lines = []
    lines.append('Executive summary: long A/B time-series analysis')
    lines.append('')
    for k,v in out.items():
        lines.append(f"{k}: cycles={v['n_cycles']}, drift_after.mean={v['drift_after_mean']:.6f}, drift_delta.mean={v['drift_delta_mean']:.6f}, drift_after.std={v['drift_after_std']:.6f}")
    lines.append('')
    lines.append('Interpretation: compare drift_after.mean and drift_delta.mean across groups; check ACF plots for lagged dependence.')

    (OUT / 'executive_summary.txt').write_text('\n'.join(lines), encoding='utf-8')
    print('Wrote', OUT)

if __name__ == '__main__':
    main()
