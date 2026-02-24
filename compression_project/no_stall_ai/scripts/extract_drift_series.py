"""
Extract per-cycle mean drift from normalized path 'result.row.zero_inference_refine_history[*].drift'
Writes: artifacts/run_loop_full_drift_series.json
"""
import json,re
from pathlib import Path
from statistics import mean, pstdev

IN = Path('artifacts/run_loop_full.json')
OUT = Path('artifacts/run_loop_full_drift_series.json')


def traverse(obj, prefix, out):
    if isinstance(obj, dict):
        for k,v in obj.items():
            path = f"{prefix}.{k}" if prefix else k
            if isinstance(v, (dict, list)):
                traverse(v, path, out)
            else:
                out[path] = v
    elif isinstance(obj, list):
        for i,item in enumerate(obj):
            path = f"{prefix}[{i}]" if prefix else f"[{i}]"
            traverse(item, path, out)


def normalize(p):
    return re.sub(r"\[\d+\]","[*]",p)


def main():
    data = json.loads(IN.read_text())
    result = []
    norm_target = 'result.row.zero_inference_refine_history[*].drift'
    for entry in data:
        flat = {}
        traverse(entry, '', flat)
        vals = []
        for p,v in flat.items():
            if normalize(p) == norm_target and isinstance(v,(int,float)):
                vals.append(v)
        result.append({'cycle': entry.get('cycle'), 'count': len(vals), 'mean': mean(vals) if vals else None, 'values': vals})
    # compute stats across cycles where mean is not None
    means = [r['mean'] for r in result if r['mean'] is not None]
    summary = {'total_cycles': len(result), 'drift_mean_over_cycles': mean(means) if means else None, 'drift_std_over_cycles': pstdev(means) if len(means)>1 else 0.0}
    OUT.write_text(json.dumps({'summary':summary, 'series': result}, indent=2))
    print('Wrote', OUT)
    print('Drift mean over cycles:', summary['drift_mean_over_cycles'], 'std:', summary['drift_std_over_cycles'])

if __name__ == '__main__':
    main()
