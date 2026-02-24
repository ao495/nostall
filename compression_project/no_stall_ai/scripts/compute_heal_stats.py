import os
import json
import glob
import statistics


def main():
    base = os.path.join('artifacts', 'run200')
    sched_files = sorted(glob.glob(os.path.join(base, 'scheduler_cycle_*.json')))
    heal_vals = []
    law_vals = []
    rows = []

    for p in sched_files:
        with open(p, 'r', encoding='utf-8') as f:
            s = json.load(f)
        cycle = os.path.basename(p).split('_')[-1].split('.')[0]
        inputs = s.get('inputs', {})
        dt = s.get('decision_trace', {})
        hi = dt.get('heal_info', {}) if isinstance(dt, dict) else {}
        hp = hi.get('heal_priority')
        li = inputs.get('law_influence')
        if hp is not None:
            heal_vals.append(hp)
        if li is not None:
            law_vals.append(li)
        rows.append({'file': os.path.basename(p), 'cycle': cycle, 'heal_priority': hp, 'law_influence': li, 'has_heal_info': bool(hi)})

    summary = {}
    def stats(arr):
        if not arr:
            return {'n': 0}
        return {'n': len(arr), 'mean': statistics.mean(arr), 'std': statistics.pstdev(arr) if len(arr)>1 else 0.0, 'min': min(arr), 'max': max(arr)}

    summary['heal_priority'] = stats(heal_vals)
    summary['law_influence'] = stats(law_vals)
    summary['total_scheduler_rows'] = len(sched_files)
    summary['rows_with_heal_info'] = sum(1 for r in rows if r['heal_priority'] is not None)
    # top 5 heal_priority
    top = sorted([r for r in rows if r['heal_priority'] is not None], key=lambda x: x['heal_priority'], reverse=True)[:5]
    summary['top_heal_priority'] = top

    outp = os.path.join(base, 'heal_summary.json')
    with open(outp, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print('wrote', outp)


if __name__ == '__main__':
    main()
