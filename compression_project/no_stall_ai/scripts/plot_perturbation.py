import os
import glob
import json
import numpy as np
import matplotlib.pyplot as plt

DIR = os.path.join('artifacts', 'perturbation_v01')
summary_fp = os.path.join(DIR, 'summary.json')

def robust_extract_cycle(fp):
    try:
        with open(fp, 'r', encoding='utf-8') as f:
            rec = json.load(f)
    except Exception:
        return None, None
    r = rec.get('row') or {}
    # drift: try goal_evolution.zero_drift, goal_evolution.signals.zero_drift, or row drift
    ge = r.get('goal_evolution') or r.get('evolution') or {}
    zd = ge.get('zero_drift') if isinstance(ge, dict) else None
    if zd is None:
        zd = ge.get('signals', {}).get('zero_drift') if isinstance(ge, dict) else None
    if zd is None:
        zd = r.get('drift')

    # bias: try drift_forecast.bias_correction, signals.drift_forecast.bias_correction, or top-level
    bc = None
    if isinstance(ge, dict):
        df = ge.get('drift_forecast') or ge.get('signals', {}).get('drift_forecast') or {}
        if isinstance(df, dict):
            bc = df.get('bias_correction')
    if bc is None:
        bc = r.get('bias_correction')

    return zd if zd is not None else np.nan, bc if bc is not None else np.nan


def main():
    files = sorted(glob.glob(os.path.join(DIR, 'cycle_*.json')))
    n = len(files)
    xs = list(range(1, n+1))

    drifts = []
    biases = []
    for fp in files:
        d, b = robust_extract_cycle(fp)
        drifts.append(d)
        biases.append(b)

    # heal_priority from summary if available
    heal_ts = None
    shock_pts = []
    if os.path.exists(summary_fp):
        try:
            with open(summary_fp, 'r', encoding='utf-8') as f:
                s = json.load(f)
            hp = s.get('heal_priority', {})
            heal_ts = hp.get('time_series')
            shock_pts = s.get('shock_points', [])
        except Exception:
            heal_ts = None

    plt.figure(figsize=(10,4))
    ax = plt.gca()

    # plot drift on left y
    ax.plot(xs, drifts, label='drift', color='tab:blue')
    ax.set_xlabel('cycle')
    ax.set_ylabel('drift', color='tab:blue')
    ax.tick_params(axis='y', labelcolor='tab:blue')

    # plot bias on secondary axis
    ax2 = ax.twinx()
    ax2.plot(xs, biases, label='bias_correction', color='tab:orange')
    ax2.set_ylabel('bias_correction', color='tab:orange')
    ax2.tick_params(axis='y', labelcolor='tab:orange')

    # plot heal_priority if present (scaled/offset to appear clearly)
    if heal_ts:
        try:
            hp_arr = np.array(heal_ts, dtype=float)
            # draw as dotted line on ax (normalized)
            ax.plot(xs, hp_arr, label='heal_priority', color='tab:green', linestyle=':')
        except Exception:
            pass

    # mark shock points
    for sp in shock_pts:
        # try cycle index
        c = sp.get('cycle')
        if c:
            ax.axvline(c, color='red', alpha=0.6, linestyle='--')
            ax.text(c+0.5, ax.get_ylim()[1]*0.95, f"{sp.get('type')}@{c}", color='red', rotation=90, va='top')

    # legends
    lines, labels = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines+lines2, labels+labels2, loc='upper right')

    out = os.path.join(DIR, 'perturbation_plot.png')
    plt.tight_layout()
    plt.savefig(out, dpi=150)
    print('wrote', out)


if __name__ == '__main__':
    main()
