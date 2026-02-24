"""
Detect forecast-related JSON paths and extract time series across run_loop_full.json.
Outputs:
 - artifacts/run_loop_full_forecast_paths.json
 - artifacts/run_loop_full_forecast_series.json
"""
import json,re
from pathlib import Path
from collections import defaultdict

IN = Path('artifacts/run_loop_full.json')
OUT_PATHS = Path('artifacts/run_loop_full_forecast_paths.json')
OUT_SERIES = Path('artifacts/run_loop_full_forecast_series.json')

TOKENS = [
    'forecast', 'forecast_drift', 'forecast_confidence', 'bias_correction',
    'recommended_heal', 'recommended_heal_factor', 'recommended_heal',
    'heal_priority', 'heal', 'proj_scalar', 'law_influence', 'law', 'influence'
]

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

def key_matches(key):
    low = key.lower()
    for t in TOKENS:
        if t in low:
            return True
    return False


def main():
    data = json.loads(IN.read_text())
    path_counts = defaultdict(int)
    path_samples = defaultdict(list)
    series = defaultdict(list)

    for entry in data:
        flat = {}
        traverse(entry, '', flat)
        norm_map = {}
        for p,v in flat.items():
            np = normalize(p)
            norm_map.setdefault(np, []).append((p,v))
            # check the terminal key name
            key = p.split('.')[-1]
            if key_matches(key):
                path_counts[np] += 1
                if len(path_samples[np]) < 5:
                    path_samples[np].append(v)
        # build per-entry series for found normalized paths
        # we will collect numeric/boolean where available
        for np,occ in norm_map.items():
            # determine if any terminal key token matches
            kterm = list(norm_map[np])[-1][0].split('.')[-1]
            if key_matches(kterm):
                # prefer numeric or boolean castable
                val = None
                for rawp, rawv in norm_map[np][::-1]:
                    if isinstance(rawv, (int,float,bool,str)):
                        val = rawv
                        break
                series[np].append(val)
    # filter to paths with at least one occurrence
    paths = {p: {'count': c, 'samples': path_samples.get(p, [])} for p,c in path_counts.items()}
    OUT_PATHS.write_text(json.dumps(paths, indent=2))
    print('Wrote', OUT_PATHS, 'detected', len(paths), 'paths')

    # normalize series lengths to total cycles
    total = len(data)
    out_series = {'total_cycles': total, 'series': {}}
    for p,vals in series.items():
        # pad to length
        if len(vals) < total:
            vals = vals + [None]*(total - len(vals))
        out_series['series'][p] = vals
    OUT_SERIES.write_text(json.dumps(out_series, indent=2))
    print('Wrote', OUT_SERIES)

if __name__ == '__main__':
    main()
