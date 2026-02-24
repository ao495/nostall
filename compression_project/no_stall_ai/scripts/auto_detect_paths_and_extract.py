"""
Auto-detect numeric field paths from the first few entries of artifacts/run_loop_full.json
Then extract time-series for those paths across all cycles and produce a detailed summary.
Outputs:
 - artifacts/run_loop_full_paths.json  (detected normalized paths grouped by token)
 - artifacts/run_loop_full_detailed_summary.json (time-series stats + last10)
"""
import json
import re
import math
from pathlib import Path

IN = Path("artifacts/run_loop_full.json")
OUT_SUM = Path("artifacts/run_loop_full_detailed_summary.json")
OUT_PATHS = Path("artifacts/run_loop_full_paths.json")

TOKENS = [
    'forecast', 'bias', 'bias_correction', 'heal', 'heal_priority', 'recommended_heal',
    'priority', 'proj_scalar', 'law', 'influence', 'decision', 'recommended', 'alpha'
]

def traverse(obj, prefix, out):
    # produce flattened paths mapping to values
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

def normalize_path(p):
    # replace numeric indices with [*]
    return re.sub(r"\[\d+\]", "[*]", p)

def token_match(p):
    low = p.lower()
    for t in TOKENS:
        if t in low:
            return t
    return None

def safe_mean(xs):
    if not xs: return None
    return sum(xs)/len(xs)

def safe_std(xs):
    if not xs: return None
    m = safe_mean(xs)
    var = sum((x-m)**2 for x in xs)/len(xs)
    return math.sqrt(var)

def slope_simple(xs):
    if not xs: return None
    if len(xs)==1: return 0.0
    return (xs[-1]-xs[0])/(len(xs)-1)


def main():
    data = json.loads(IN.read_text())
    n_head = min(5, len(data))
    candidates = {}

    # inspect head entries
    for i in range(n_head):
        flat = {}
        traverse(data[i], '', flat)
        for p,v in flat.items():
            t = token_match(p)
            if t:
                np = normalize_path(p)
                candidates.setdefault(t, set()).add(np)

    # converge sets to sorted lists
    candidates = {k: sorted(list(v)) for k,v in candidates.items()}
    OUT_PATHS.write_text(json.dumps(candidates, indent=2))
    print('Detected candidate paths (normalized) written to', OUT_PATHS)

    # prepare normalized-to-raw mapping for extraction
    # For each entry produce normalized flat mapping
    series = {tok: {} for tok in candidates}
    for entry in data:
        flat = {}
        traverse(entry, '', flat)
        # build normalized map
        norm_map = {}
        for p,v in flat.items():
            np = normalize_path(p)
            norm_map.setdefault(np, []).append((p,v))
        # for each token and each candidate normalized path, try to extract a numeric value
        for tok, paths in candidates.items():
            for npath in paths:
                vals = norm_map.get(npath)
                if not vals:
                    # no match
                    continue
                # prefer numeric values; if multiple, take last numeric
                val = None
                for rawp, rawv in vals[::-1]:
                    if isinstance(rawv, (int,float)):
                        val = rawv
                        break
                # if still None, skip
                if val is None:
                    continue
                series[tok].setdefault(npath, []).append(val)

    # compute stats per token/path
    summary = {'total_cycles': len(data), 'paths': {}, 'last_10_cycles': []}
    for tok, paths in series.items():
        summary['paths'][tok] = {}
        for p, vals in paths.items():
            summary['paths'][tok][p] = {
                'count': len(vals),
                'mean': safe_mean(vals),
                'std': safe_std(vals),
                'min': min(vals) if vals else None,
                'max': max(vals) if vals else None,
                'slope_simple': slope_simple(vals) if vals else None
            }

    # last 10 cycles detailed extraction: collect all normalized numeric fields per cycle
    for entry in data[-10:]:
        flat = {}
        traverse(entry, '', flat)
        norm_map = {}
        for p,v in flat.items():
            np = normalize_path(p)
            if isinstance(v, (int,float)):
                norm_map.setdefault(np, {})[p] = v
        summary['last_10_cycles'].append(norm_map)

    OUT_SUM.write_text(json.dumps(summary, indent=2))
    print('Wrote detailed summary to', OUT_SUM)
    # concise print
    for tok, paths in candidates.items():
        print('\nToken:', tok)
        for p in paths:
            stats = summary['paths'].get(tok, {}).get(p)
            if stats:
                print(f" {p}: count={stats['count']} mean={stats['mean']} std={stats['std']}")
            else:
                print(f" {p}: no numeric values found")

if __name__ == '__main__':
    main()
