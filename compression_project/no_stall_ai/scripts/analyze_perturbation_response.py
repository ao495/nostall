import os
import glob
import json
import numpy as np
from statistics import mean

DIR = os.path.join('artifacts', 'perturbation_v01')
SUMMARY = os.path.join(DIR, 'summary.json')


def load_cycles():
    files = sorted(glob.glob(os.path.join(DIR, 'cycle_*.json')))
    drifts = []
    biases = []
    times = []
    for fp in files:
        try:
            r = json.load(open(fp, 'r', encoding='utf-8'))
        except Exception:
            drifts.append(np.nan); biases.append(np.nan); times.append(None); continue
        row = r.get('row', {})
        ge = row.get('goal_evolution') or row.get('evolution') or {}
        # drift
        zd = None
        if isinstance(ge, dict):
            zd = ge.get('zero_drift') or ge.get('signals', {}).get('zero_drift')
        if zd is None:
            zd = row.get('drift')
        # bias
        bc = None
        if isinstance(ge, dict):
            df = ge.get('drift_forecast') or ge.get('signals', {}).get('drift_forecast') or {}
            if isinstance(df, dict):
                bc = df.get('bias_correction')
        if bc is None:
            bc = row.get('bias_correction')

        drifts.append(float(zd) if zd is not None else np.nan)
        biases.append(float(bc) if bc is not None else np.nan)
        times.append(row.get('timestamp'))

    return drifts, biases, times


def analyze_shock(series, shock_idx, window=5, rel_tol=0.1):
    n = len(series)
    idx = shock_idx - 1
    prior_start = max(0, idx - window)
    baseline_vals = [v for v in series[prior_start:idx] if not np.isnan(v)]
    baseline_mean = float(np.mean(baseline_vals)) if baseline_vals else float(np.nan)
    baseline_std = float(np.std(baseline_vals)) if baseline_vals else float(np.nan)

    val_at = series[idx] if idx < n else float(np.nan)
    delta = float(val_at - baseline_mean) if (not np.isnan(val_at) and not np.isnan(baseline_mean)) else float(np.nan)

    # lag: index of max absolute response within next window (10 cycles)
    search_end = min(n, idx + 20)
    future = series[idx:search_end]
    if future and not all(np.isnan(future)):
        abs_changes = [abs((v - baseline_mean)) if not np.isnan(v) and not np.isnan(baseline_mean) else -1 for v in future]
        maxpos = int(np.argmax(abs_changes))
        lag = maxpos  # cycles after shock until max response
        peak_val = future[maxpos]
    else:
        lag = None
        peak_val = None

    # recovery time: cycles until series returns within threshold of baseline
    recovery_threshold = abs(delta) * rel_tol if (not np.isnan(delta)) else None
    recovery = None
    if recovery_threshold is None or recovery_threshold == 0:
        recovery = 0
    else:
        for offset in range(1, n - idx):
            v = series[idx + offset]
            if np.isnan(v):
                continue
            if abs(v - baseline_mean) <= recovery_threshold:
                recovery = offset
                break

    return {
        'baseline_mean': baseline_mean,
        'baseline_std': baseline_std,
        'value_at_shock': float(val_at) if not np.isnan(val_at) else None,
        'delta': float(delta) if not np.isnan(delta) else None,
        'lag_cycles_to_peak': int(lag) if lag is not None else None,
        'peak_value': float(peak_val) if peak_val is not None and not np.isnan(peak_val) else None,
        'recovery_cycles': int(recovery) if recovery is not None else None,
        'recovery_threshold': float(recovery_threshold) if recovery_threshold is not None else None
    }


def main():
    drifts, biases, times = load_cycles()
    # load summary heal series
    heal_ts = None
    shocks = []
    if os.path.exists(SUMMARY):
        s = json.load(open(SUMMARY, 'r', encoding='utf-8'))
        heal_ts = s.get('heal_priority', {}).get('time_series')
        shocks = s.get('shock_points', [])

    report = {'n_cycles': len(drifts), 'shocks': []}

    for sp in shocks:
        c = sp.get('cycle')
        stype = sp.get('type')
        sval = sp.get('value')
        entry = {'type': stype, 'cycle': c, 'value': sval}
        if stype == 'drift':
            entry['analysis'] = analyze_shock(drifts, c)
        elif stype == 'bias':
            entry['analysis'] = analyze_shock(biases, c)
        elif stype == 'law':
            # for law, inspect heal and drifts
            entry['analysis'] = {
                'drift': analyze_shock(drifts, c),
                'bias': analyze_shock(biases, c),
                'heal_priority_response': None
            }
            if heal_ts:
                entry['analysis']['heal_priority_response'] = analyze_shock([float(x) if x is not None else np.nan for x in heal_ts], c)
        report['shocks'].append(entry)

    # fixed point evidence: check variance of heal_priority and whether it changes
    fixed_point = {'heal_priority_std': None, 'heal_locked': None}
    if heal_ts:
        hp_arr = np.array([float(x) if x is not None else np.nan for x in heal_ts], dtype=float)
        fixed_point['heal_priority_std'] = float(np.nanstd(hp_arr))
        fixed_point['heal_locked'] = float(np.nanstd(hp_arr)) < 1e-6
    report['fixed_point'] = fixed_point

    # threshold estimation: estimate shock multiplier needed to produce delta > 3*baseline_std
    estimates = []
    for sp in shocks:
        if sp.get('type') == 'drift':
            c = sp.get('cycle')
            a = analyze_shock(drifts, c)
            bs = a.get('baseline_std') or 1e-6
            observed = abs(a.get('delta') or 0.0)
            needed = max(0.0, (3 * bs) - observed)
            estimates.append({'cycle': c, 'type': 'drift', 'observed_delta': observed, 'baseline_std': bs, 'additional_needed': needed})
    report['threshold_estimates'] = estimates

    # write JSON and markdown summary
    out_json = os.path.join(DIR, 'analysis_report.json')
    open(out_json, 'w', encoding='utf-8').write(json.dumps(report, indent=2, ensure_ascii=False))

    md_lines = []
    md_lines.append('# Perturbation Analysis Report')
    md_lines.append(f'- cycles: {report["n_cycles"]}')
    md_lines.append('')
    md_lines.append('## Fixed-point evidence')
    md_lines.append(f'- heal_priority std: {report["fixed_point"]["heal_priority_std"]}')
    md_lines.append(f'- heal_locked: {report["fixed_point"]["heal_locked"]}')
    md_lines.append('')
    for s in report['shocks']:
        md_lines.append(f"### Shock: {s['type']} @ cycle {s['cycle']} (value={s['value']})")
        a = s['analysis']
        if s['type'] == 'law':
            md_lines.append('- drift:')
            md_lines.append(json.dumps(a['drift'], indent=2, ensure_ascii=False))
            md_lines.append('- bias:')
            md_lines.append(json.dumps(a['bias'], indent=2, ensure_ascii=False))
            md_lines.append('- heal_priority_response:')
            md_lines.append(json.dumps(a['heal_priority_response'], indent=2, ensure_ascii=False))
        else:
            md_lines.append(json.dumps(a, indent=2, ensure_ascii=False))
        md_lines.append('')

    md_lines.append('## Threshold Estimates')
    for e in report['threshold_estimates']:
        md_lines.append(json.dumps(e, ensure_ascii=False))

    md = '\n'.join(md_lines)
    out_md = os.path.join(DIR, 'analysis_report.md')
    open(out_md, 'w', encoding='utf-8').write(md)
    print('wrote', out_json, 'and', out_md)


if __name__ == '__main__':
    main()
