import os
import json
import glob
from collections import Counter

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None


def load_cycle(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def main():
    base = os.path.join('artifacts', 'run200')
    files = sorted(glob.glob(os.path.join(base, 'cycle_*.json')))
    if not files:
        print('no cycle files found')
        return

    cycles = []
    zero_drifts = []
    bias_corr = []
    law_bias = []
    law_influence = []
    heal_priority = []
    reasoning_modes = []

    for p in files:
        j = load_cycle(p)
        cycles.append(j.get('cycle_id'))
        row = j.get('row', {})
        ge = row.get('goal_evolution', {})
        # zero drift
        zd = ge.get('zero_drift')
        zero_drifts.append(zd if zd is not None else None)

        # drift_forecast locations
        df = ge.get('drift_forecast') or ge.get('signals', {}).get('drift_forecast') or ge.get('goal', {}).get('drift_forecast') or ge.get('drift_forecast')
        if not df:
            df = ge.get('signals', {}).get('drift_forecast')

        bias = None
        lb = None
        if df:
            bias = df.get('bias_correction')
            lb = df.get('law_bias')

        bias_corr.append(bias)
        law_bias.append(lb)

    # scheduler artifacts
    sched_files = sorted(glob.glob(os.path.join(base, 'scheduler_cycle_*.json')))
    for p in sched_files:
        with open(p, 'r', encoding='utf-8') as f:
            s = json.load(f)
        inp = s.get('inputs', {})
        li = inp.get('law_influence')
        law_influence.append(li)
        dt = s.get('decision_trace', {})
        hi = dt.get('heal_info', {})
        heal_priority.append(hi.get('heal_priority'))
        reasoning_modes.append(s.get('reasoning_mode_selected') or s.get('reasoning_mode'))

    outdir = os.path.join(base, 'plots')
    os.makedirs(outdir, exist_ok=True)

    if plt is None:
        print('matplotlib not available; skipping plots')
        return

    # Drift plot
    plt.figure(figsize=(10, 3))
    plt.plot(cycles, zero_drifts, marker='o')
    plt.title('zero_drift over cycles')
    plt.xlabel('cycle')
    plt.ylabel('zero_drift')
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(os.path.join(outdir, 'zero_drift.png'))
    plt.close()

    # Bias plot
    plt.figure(figsize=(10, 3))
    plt.plot(cycles, bias_corr, marker='o')
    plt.title('bias_correction over cycles')
    plt.xlabel('cycle')
    plt.ylabel('bias_correction')
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(os.path.join(outdir, 'bias_correction.png'))
    plt.close()

    # Law influence + heal priority
    plt.figure(figsize=(10, 3))
    if law_influence:
        plt.plot(range(1, len(law_influence)+1), law_influence, label='law_influence', marker='o')
    if heal_priority:
        plt.plot(range(1, len(heal_priority)+1), heal_priority, label='heal_priority', marker='x')
    plt.title('law_influence & heal_priority (scheduler)')
    plt.xlabel('scheduler cycle')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(os.path.join(outdir, 'law_heal.png'))
    plt.close()

    # Reasoning mode bar
    if reasoning_modes:
        cnt = Counter(reasoning_modes)
        labels = list(cnt.keys())
        values = [cnt[k] for k in labels]
        plt.figure(figsize=(6, 3))
        plt.bar(labels, values)
        plt.title('reasoning_mode distribution')
        plt.tight_layout()
        plt.savefig(os.path.join(outdir, 'reasoning_mode.png'))
        plt.close()

    print('plots written to', outdir)


if __name__ == '__main__':
    main()
