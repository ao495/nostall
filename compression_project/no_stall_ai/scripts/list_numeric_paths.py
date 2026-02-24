"""
List numeric paths across artifacts/run_loop_full.json and produce stats.
Writes: artifacts/run_loop_full_numeric_paths.json
Prints top candidates.
"""
import json, math, re
from pathlib import Path
IN = Path('artifacts/run_loop_full.json')
OUT = Path('artifacts/run_loop_full_numeric_paths.json')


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


def mean(xs):
    return sum(xs)/len(xs) if xs else None

def std(xs):
    if not xs: return None
    m = mean(xs)
    return (sum((x-m)**2 for x in xs)/len(xs))**0.5


def main():
    data = json.loads(IN.read_text())
    counts = {}
    samples = {}
    for entry in data:
        flat = {}
        traverse(entry, '', flat)
        for p,v in flat.items():
            if isinstance(v, bool):
                # skip booleans
                continue
            if isinstance(v, (int,float)):
                np = normalize(p)
                counts.setdefault(np,0)
                samples.setdefault(np,[]).append(v)
    stats = []
    for p,vals in samples.items():
        stats.append((p, len(vals), mean(vals), std(vals), min(vals), max(vals)))
    stats.sort(key=lambda x: -x[1])
    # write json
    out = [{ 'path':p, 'count':c, 'mean':m, 'std':s, 'min':mi, 'max':ma } for p,c,m,s,mi,ma in stats]
    OUT.write_text(json.dumps(out, indent=2))
    # print top 40
    for row in out[:40]:
        print(f"{row['path']}: count={row['count']} mean={row['mean']} std={row['std']} min={row['min']} max={row['max']}")
    print('\nWrote', OUT)

if __name__ == '__main__':
    main()
