import json
from pathlib import Path
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
AB_DIR = ROOT / 'artifacts' / 'ab_local_heal'
OUT_DIR = AB_DIR
OUT_DIR.mkdir(parents=True, exist_ok=True)

def load_group(name):
    d = AB_DIR / name
    runs = sorted(d.glob('scheduler_plan_cycle_*.json'))
    heals = []
    drifts = []
    extras = []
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
            extras.append(hi.get('local_model_extra'))
            drift_afters.append(inp.get('drift_after_coupled') or hi.get('drift_after_coupled'))
            drift_deltas.append(inp.get('drift_delta_coupled') or hi.get('drift_delta_coupled'))
        except Exception:
            heals.append(None)
            drifts.append(None)
            extras.append(None)
            drift_afters.append(None)
            drift_deltas.append(None)
    return heals, drifts, extras, drift_afters, drift_deltas

def stats(arr):
    vals = [float(x) for x in arr if x is not None]
    if not vals:
        return {'n':0}
    import statistics
    return {'n': len(vals), 'mean': statistics.mean(vals), 'stdev': statistics.stdev(vals) if len(vals)>1 else 0.0}

def main():
    groups = ['A_baseline', 'B_local_model']
    data = {}
    maxlen = 0
    for g in groups:
        heals, drifts, extras, drift_afters, drift_deltas = load_group(g)
        data[g] = {'heals': heals, 'drifts': drifts, 'extras': extras, 'drift_afters': drift_afters, 'drift_deltas': drift_deltas}
        maxlen = max(maxlen, len(heals))

    # write CSV per-cycle
    csv_path = OUT_DIR / 'ab_local_heal_summary.csv'
    with csv_path.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        header = ['cycle']
        for g in groups:
            header += [f'{g}_heal_priority', f'{g}_drift_initial', f'{g}_local_extra', f'{g}_drift_after_coupled', f'{g}_drift_delta_coupled']
        w.writerow(header)
        for i in range(maxlen):
            row = [i+1]
            for g in groups:
                arr_h = data[g]['heals']
                arr_d = data[g]['drifts']
                arr_e = data[g]['extras']
                arr_da = data[g]['drift_afters']
                arr_dd = data[g]['drift_deltas']
                row += [arr_h[i] if i < len(arr_h) else None, arr_d[i] if i < len(arr_d) else None, arr_e[i] if i < len(arr_e) else None, arr_da[i] if i < len(arr_da) else None, arr_dd[i] if i < len(arr_dd) else None]
            w.writerow(row)

    # simple plots
    cycles = list(range(1, maxlen+1))
    plt.figure(figsize=(8,4))
    for g in groups:
        heals = [h if h is not None else float('nan') for h in data[g]['heals']]
        plt.plot(cycles[:len(heals)], heals, marker='o', label=g)
    plt.xlabel('cycle')
    plt.ylabel('heal_priority')
    plt.title('A/B heal_priority per cycle')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(OUT_DIR / 'ab_heal_priority.png', dpi=150)

    # drift comparison (before)
    plt.figure(figsize=(8,4))
    for g in groups:
        dr = [d if d is not None else float('nan') for d in data[g]['drifts']]
        plt.plot(cycles[:len(dr)], dr, marker='x', label=g)
    plt.xlabel('cycle')
    plt.ylabel('drift_initial')
    plt.title('A/B drift_initial per cycle')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(OUT_DIR / 'ab_drift_initial.png', dpi=150)

    # drift_after comparison (coupled)
    plt.figure(figsize=(8,4))
    for g in groups:
        da = [d if d is not None else float('nan') for d in data[g]['drift_afters']]
        plt.plot(cycles[:len(da)], da, marker='.', label=g)
    plt.xlabel('cycle')
    plt.ylabel('drift_after_coupled')
    plt.title('A/B drift_after (coupled) per cycle')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(OUT_DIR / 'ab_drift_after_coupled.png', dpi=150)

    # write JSON stats
    stats_out = {}
    for g in groups:
        stats_out[g] = {
            'heal': stats([h for h in data[g]['heals'] if h is not None]),
            'drift': stats([d for d in data[g]['drifts'] if d is not None]),
            'drift_after_coupled': stats([d for d in data[g]['drift_afters'] if d is not None]),
            'drift_delta_coupled': stats([d for d in data[g]['drift_deltas'] if d is not None]),
        }
    (OUT_DIR / 'ab_local_heal_stats.json').write_text(json.dumps(stats_out, ensure_ascii=False, indent=2), encoding='utf-8')

    print('Wrote CSV:', csv_path)
    print('Wrote PNGs: ab_heal_priority.png, ab_drift_initial.png')
    print('Wrote stats JSON: ab_local_heal_stats.json')

if __name__ == '__main__':
    main()
