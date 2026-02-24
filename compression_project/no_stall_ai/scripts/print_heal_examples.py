import json
from pathlib import Path


def main():
    p = Path('artifacts/run200/extracted_heal_cases.json')
    data = json.loads(p.read_text(encoding='utf-8'))
    cases = {c['cycle_id']: c for c in data.get('cases', [])}
    sel = [1, 50, 100, 150, 200]
    out = []
    for cid in sel:
        c = cases.get(cid)
        if not c:
            continue
        summary = {
            'cycle_id': c['cycle_id'],
            'reasons': c.get('reasons'),
            'plan_mode': c.get('plan', {}).get('mode'),
            'selected_proposal_mode': c.get('selected_proposal', {}).get('mode'),
            'selected_proposal_goal': c.get('selected_proposal', {}).get('goal'),
            'correction_triggered': c.get('correction', {}).get('triggered'),
            'correction_actions_len': len(c.get('correction', {}).get('actions') or []),
            'bias_correction': c.get('drift_forecast', {}).get('bias_correction'),
            'law_bias': c.get('drift_forecast', {}).get('law_bias'),
            'model_last_alpha': c.get('drift_forecast', {}).get('model_last_alpha'),
            'scheduler_heal_info': c.get('scheduler_heal_info')
        }
        out.append(summary)

    print(json.dumps({'examples': out}, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
