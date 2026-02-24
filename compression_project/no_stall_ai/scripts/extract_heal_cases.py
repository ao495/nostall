import os
import json
import glob


def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def main():
    base = os.path.join('artifacts', 'run200')
    cycle_files = sorted(glob.glob(os.path.join(base, 'cycle_*.json')))
    sched_files = {os.path.basename(p).split('_')[-1].split('.')[0]: p for p in glob.glob(os.path.join(base, 'scheduler_cycle_*.json'))}

    extracted = []

    for p in cycle_files:
        j = load_json(p)
        cycle_id = j.get('cycle_id')
        row = j.get('row', {})

        # correction info in row
        corr = row.get('correction', {})
        corr_triggered = bool(corr.get('triggered'))
        corr_actions = corr.get('actions') or []

        # goal_evolution details
        ge = row.get('goal_evolution', {})
        selected = ge.get('selected_proposal') or ge.get('selected_proposal')
        drift_forecast = ge.get('drift_forecast') or ge.get('signals', {}).get('drift_forecast')

        # scheduler heal info (if available)
        key = str(cycle_id).zfill(3)
        sched = None
        heal_info = None
        if key in sched_files:
            sched = load_json(sched_files[key])
            dt = sched.get('decision_trace', {})
            heal_info = dt.get('heal_info') if isinstance(dt, dict) else None

        # decide if this cycle counts as a heal-case
        is_heal_case = False
        reasons = []
        if corr_triggered or corr_actions:
            is_heal_case = True
            reasons.append('correction_triggered_or_actions')
        if heal_info and heal_info.get('heal_priority') is not None:
            # treat any heal_info presence as candidate
            is_heal_case = True
            reasons.append('scheduler_heal_info')

        if not is_heal_case:
            continue

        item = {
            'cycle_id': cycle_id,
            'file': os.path.basename(p),
            'reasons': list(set(reasons)),
            'correction': corr,
            'selected_proposal': selected,
            'drift_forecast': drift_forecast,
            'scheduler_heal_info': heal_info,
            'plan': j.get('plan')
        }
        extracted.append(item)

    outp = os.path.join(base, 'extracted_heal_cases.json')
    with open(outp, 'w', encoding='utf-8') as f:
        json.dump({'n': len(extracted), 'cases': extracted}, f, indent=2, ensure_ascii=False)

    print('wrote', outp, 'cases:', len(extracted))


if __name__ == '__main__':
    main()
