"""
Extract summary metrics from artifacts/run_loop_full.json
Outputs: artifacts/run_loop_full_summary.json and prints concise report.
"""
import json
import math
from pathlib import Path

IN = Path("artifacts/run_loop_full.json")
OUT = Path("artifacts/run_loop_full_summary.json")

def iter_nested(obj):
    if isinstance(obj, dict):
        for k,v in obj.items():
            yield k, v
            yield from iter_nested(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from iter_nested(item)


def collect_numeric_fields(entry):
    nums = {}
    for k,v in iter_nested(entry):
        if isinstance(v, (int, float)):
            nums.setdefault(k, []).append(v)
    return nums


def collect_modes(entry):
    modes = []
    # prefer top-level plan modes
    try:
        m = entry.get('result', {}).get('plan', {}).get('mode')
        if m:
            modes.append(('result.plan.mode', m))
    except Exception:
        pass
    try:
        m = entry.get('row', {}).get('plan', {}).get('mode')
        if m:
            modes.append(('row.plan.mode', m))
    except Exception:
        pass
    # fallback: any key named 'mode'
    for k,v in iter_nested(entry):
        if k == 'mode' and isinstance(v, str):
            modes.append((k, v))
    return modes


def safe_mean(xs):
    if not xs: return None
    return sum(xs)/len(xs)

def safe_std(xs):
    if not xs: return None
    m = safe_mean(xs)
    var = sum((x-m)**2 for x in xs)/len(xs)
    return math.sqrt(var)


def slope_simple(xs):
    # slope (last - first) / (n-1)
    if not xs: return None
    if len(xs) == 1: return 0.0
    return (xs[-1] - xs[0]) / (len(xs)-1)


def main():
    data = json.loads(IN.read_text())
    cycles = []
    # collect time series for keys of interest
    ts = {
        'forecast': [],
        'bias_correction': [],
        'heal_priority': [],
        'recommended_heal': [],
        'law_proj_scalar': [],
        'law_influence': []
    }
    plan_modes = {}

    for entry in data:
        cycles.append(entry)
        nums = collect_numeric_fields(entry)
        for k in ts.keys():
            if k in nums:
                # pick last numeric occurrence in this entry for that key
                ts[k].append(nums[k][-1])
            else:
                ts[k].append(None)
        for _,m in collect_modes(entry):
            plan_modes[m] = plan_modes.get(m, 0) + 1

    # Convert series to list of floats (skip Nones for stats)
    stats = {}
    for k,series in ts.items():
        vals = [v for v in series if v is not None]
        stats[k] = {
            'count': len(vals),
            'mean': safe_mean(vals),
            'std': safe_std(vals),
            'min': min(vals) if vals else None,
            'max': max(vals) if vals else None,
            'slope_simple': slope_simple(vals) if vals else None
        }

    # Mode distribution (relative)
    total_modes = sum(plan_modes.values())
    mode_dist = {m: {'count': c, 'pct': c/total_modes if total_modes>0 else None} for m,c in plan_modes.items()}

    # Last 10 cycles summary
    last10 = []
    for entry in cycles[-10:]:
        cycle_id = None
        try:
            cycle_id = entry.get('cycle')
        except Exception:
            pass
        try:
            if not cycle_id:
                cycle_id = entry.get('row', {}).get('cycle_id')
        except Exception:
            pass
        nums = collect_numeric_fields(entry)
        last10.append({
            'cycle': cycle_id,
            'forecast': nums.get('forecast', [None])[-1] if nums.get('forecast') else None,
            'bias_correction': nums.get('bias_correction', [None])[-1] if nums.get('bias_correction') else None,
            'heal_priority': nums.get('heal_priority', [None])[-1] if nums.get('heal_priority') else None,
            'recommended_heal': nums.get('recommended_heal', [None])[-1] if nums.get('recommended_heal') else None,
            'plan_mode': (entry.get('result', {}).get('plan', {}).get('mode') or entry.get('row', {}).get('plan', {}).get('mode'))
        })

    summary = {
        'total_cycles': len(cycles),
        'metrics': stats,
        'mode_distribution': mode_dist,
        'last_10_cycles': last10
    }

    OUT.write_text(json.dumps(summary, indent=2))
    # concise report to stdout
    print('Wrote', OUT)
    print('Total cycles:', summary['total_cycles'])
    for k in ['forecast','bias_correction','heal_priority','recommended_heal','law_proj_scalar','law_influence']:
        s = summary['metrics'][k]
        print(f"{k}: count={s['count']} mean={s['mean']} std={s['std']} slope_simple={s['slope_simple']}")
    print('Mode distribution (top 10):')
    for m,c in sorted(summary['mode_distribution'].items(), key=lambda x:-x[1]['count'])[:10]:
        print(f" - {m}: {c['count']} ({c['pct']:.2%} )")
    print('\nLast 10 cycles:')
    for c in summary['last_10_cycles']:
        print(c)

if __name__ == '__main__':
    main()
