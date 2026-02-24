"""Run a single scheduler build to verify drift coupling default propagation.

Checks:
 - when `NO_STALL_DRIFT_COUPLING_K` is unset, `inputs.drift_coupling_k` == config.yaml default
 - `decision_trace.heal_info` contains `drift_coupling_k`
 - `drift_after_coupled` matches max(0, drift_initial - k * heal_priority)
"""
import os
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts' / 'k_verify'
OUT.mkdir(parents=True, exist_ok=True)
OUTFILE = OUT / 'scheduler_plan_verify.json'

def run_build(env: dict):
    import subprocess
    cmd = [sys.executable, '-m', 'no_stall.scheduler.build_scheduler_plan', '--output-json', str(OUTFILE)]
    print('Running:', ' '.join(cmd))
    subprocess.run(cmd, check=True, env=env)

def approx_eq(a, b, eps=1e-6):
    try:
        return abs(float(a) - float(b)) <= eps
    except Exception:
        return False

def main():
    env = os.environ.copy()
    env.pop('NO_STALL_DRIFT_COUPLING_K', None)

    run_build(env)

    j = json.loads(OUTFILE.read_text(encoding='utf-8'))
    inp = j.get('inputs', {}) if isinstance(j.get('inputs'), dict) else {}
    dt = j.get('decision_trace', {}) if isinstance(j.get('decision_trace'), dict) else {}
    hi = dt.get('heal_info', {}) if isinstance(dt.get('heal_info'), dict) else {}

    k_inputs = float(inp.get('drift_coupling_k') or 0.0)
    k_hi = float(hi.get('drift_coupling_k') or 0.0)
    drift_initial = float(inp.get('drift_initial') or 0.0)
    heal_priority = float(hi.get('heal_priority') or 0.0)
    reported_after = float((inp.get('drift_after_coupled') or hi.get('drift_after_coupled') or 0.0))

    expected_after = max(0.0, drift_initial - k_inputs * heal_priority)

    ok_k_inputs = approx_eq(k_inputs, 0.055, eps=1e-6)
    ok_k_hi = approx_eq(k_hi, 0.055, eps=1e-6)
    ok_after = approx_eq(reported_after, expected_after, eps=1e-6)

    print('--- Verification results ---')
    print('inputs.drift_coupling_k =', k_inputs, 'expected 0.055 ->', 'OK' if ok_k_inputs else 'MISMATCH')
    print('heal_info.drift_coupling_k =', k_hi, 'expected 0.055 ->', 'OK' if ok_k_hi else 'MISMATCH')
    print('drift_initial =', drift_initial)
    print('heal_priority =', heal_priority)
    print('reported drift_after_coupled =', reported_after)
    print('expected drift_after =', expected_after, '->', 'OK' if ok_after else 'MISMATCH')

    all_ok = ok_k_inputs and ok_k_hi and ok_after
    if all_ok:
        print('\nRESULT: PASS')
        sys.exit(0)
    else:
        print('\nRESULT: FAIL')
        sys.exit(2)

if __name__ == '__main__':
    main()
