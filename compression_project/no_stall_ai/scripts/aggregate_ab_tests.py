import json
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parents[1]
AB_DIR = ROOT / "artifacts" / "ab_tests"
OUT = ROOT / "artifacts" / "ab_tests" / "summary.json"

scales = sorted([p for p in AB_DIR.iterdir() if p.is_dir()])
result = {}
for sdir in scales:
    key = sdir.name
    run_files = sorted(sdir.glob('run_cycle_*.json'))
    sched_files = sorted(sdir.glob('scheduler_plan_cycle_*.json'))
    drifts = []
    confs = []
    heals = []
    law_infs = []
    forecast_infls = []
    bias_corrections = []

    # collect from run files
    for rf in run_files:
        try:
            j = json.loads(rf.read_text(encoding='utf-8'))
            row = j.get('row', {}) if isinstance(j.get('row'), dict) else {}
            fs = row.get('forecast_summary', {}) if isinstance(row.get('forecast_summary'), dict) else {}
            d = fs.get('drift')
            c = fs.get('confidence')
            b = fs.get('bias')
            if d is not None:
                drifts.append(float(d))
            if c is not None:
                confs.append(float(c))
            if b is not None:
                bias_corrections.append(float(b))
        except Exception:
            continue

    # collect from scheduler files
    for sf in sched_files:
        try:
            j = json.loads(sf.read_text(encoding='utf-8'))
            dt = j.get('decision_trace', {}) if isinstance(j.get('decision_trace'), dict) else {}
            hi = dt.get('heal_info', {}) if isinstance(dt.get('heal_info'), dict) else {}
            heals.append(float(hi.get('heal_priority')) if hi.get('heal_priority') is not None else None)
            law_infs.append(float(hi.get('law_influence')) if hi.get('law_influence') is not None else None)
            forecast_infls.append(float(hi.get('forecast_influence')) if hi.get('forecast_influence') is not None else None)
        except Exception:
            continue

    def stats(arr):
        arr2 = [x for x in arr if x is not None]
        if not arr2:
            return {"n": 0}
        return {
            "n": len(arr2),
            "mean": mean(arr2),
            "std": (stdev(arr2) if len(arr2) > 1 else 0.0),
            "min": min(arr2),
            "max": max(arr2),
        }

    result[key] = {
        "drift": stats(drifts),
        "confidence": stats(confs),
        "bias_correction": stats(bias_corrections),
        "heal_priority": stats([h for h in heals if h is not None]),
        "law_influence": stats([l for l in law_infs if l is not None]),
        "forecast_influence": stats([f for f in forecast_infls if f is not None]),
    }

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding='utf-8')
print("Wrote", OUT)
print(json.dumps(result, ensure_ascii=False, indent=2))
