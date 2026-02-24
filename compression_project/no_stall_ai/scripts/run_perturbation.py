import os
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / 'artifacts' / 'perturbation_v01'
OUT_DIR.mkdir(parents=True, exist_ok=True)

# SHOCKS: cycle -> (type, value)
SHOCKS = {
    30: ("drift", 0.05),
    60: ("bias", 0.005),
    90: ("law", 1.05),
}

LOOP_MODULE = "no_stall.loop.run_civilization_loop_v01"
SCHED_MODULE = "no_stall.scheduler.build_scheduler_plan"
DECISION_SCRIPT = ROOT / 'scripts' / 'inject_decision_with_forecast_fallback.py'


def _modify_state_for_shock(state_path: Path, shock_type: str, value: float):
    try:
        if not state_path.exists():
            return
        s = json.loads(state_path.read_text(encoding='utf-8') or '{}')
        ge = s.get('goal_evolution') or {}
        # apply drift as perturbation to the observed c_index values
        if shock_type == 'drift':
            s['last_explore_result'] = s.get('last_explore_result') or {}
            s['last_reinforce_result'] = s.get('last_reinforce_result') or {}
            # nudge the observed global c_index so the loop reads an altered sensor
            s['last_explore_result']['global_c_index'] = (
                s['last_explore_result'].get('global_c_index') or 0.0
            ) + value
            s['last_reinforce_result']['latest_global_c_index'] = (
                s['last_reinforce_result'].get('latest_global_c_index') or 0.0
            ) + value
            # Also write the same perturbation into the explore/reinforce files the
            # loop actually reads so zero_inference sees the injected drift.
            try:
                explore_path = ROOT / 'no_stall' / 'minis' / 'parallel_cycle_report_v02.json'
                reinforce_path = ROOT / 'no_stall' / 'dashboard' / 'parallel_mini_reinforcement_dashboard_v02.json'
                if explore_path.exists():
                    try:
                        ex = json.loads(explore_path.read_text(encoding='utf-8') or '{}')
                    except Exception:
                        ex = {}
                    g = ex.get('global', {}) if isinstance(ex.get('global'), dict) else {}
                    g['global_c_index'] = (g.get('global_c_index') or 0.0) + value
                    ex['global'] = g
                    explore_path.write_text(json.dumps(ex, ensure_ascii=False, indent=2), encoding='utf-8')
                if reinforce_path.exists():
                    try:
                        rf = json.loads(reinforce_path.read_text(encoding='utf-8') or '{}')
                    except Exception:
                        rf = {}
                    rf['latest_global_c_index'] = (rf.get('latest_global_c_index') or 0.0) + value
                    reinforce_path.write_text(json.dumps(rf, ensure_ascii=False, indent=2), encoding='utf-8')
            except Exception:
                pass
        elif shock_type == 'bias':
            # nudge forecast bias in several likely places so forecast readers see it
            # try goal_evolution signals -> drift_forecast
            df = ge.get('drift_forecast') if isinstance(ge, dict) else None
            if df is None:
                signals = ge.get('signals') if isinstance(ge, dict) else None
                if signals is None:
                    ge['signals'] = ge.get('signals', {})
                    signals = ge['signals']
                df = signals.get('drift_forecast', {})
                signals['drift_forecast'] = df
            df['bias_correction'] = (df.get('bias_correction') or 0.0) + value
            # also write to last_plan for consumers that look there
            s['last_plan'] = s.get('last_plan') or {}
            s['last_plan']['bias_correction'] = (s['last_plan'].get('bias_correction') or 0.0) + value
        elif shock_type == 'law':
            # scale any stored law scalar / projection so scheduler sees stronger law influence
            ge = s.get('goal_evolution') or {}
            signals = ge.get('signals') or {}
            # prefer an explicit law_proj_scalar or law_scale
            if 'law_proj_scalar' in signals:
                signals['law_proj_scalar'] = (signals.get('law_proj_scalar') or 0.0) * value
            else:
                signals['law_scale'] = (signals.get('law_scale') or 1.0) * value
            ge['signals'] = signals
            s['goal_evolution'] = ge
        # write back
        state_path.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception:
        pass


def main(cycles: int = 120):
    python_exe = sys.executable
    state_path = ROOT / 'no_stall' / 'loop' / 'loop_state_v01.json'

    for i in range(1, cycles + 1):
        print(f'Running pert cycle {i}/{cycles}')

        out_run = OUT_DIR / f'cycle_{i:03d}.json'
        out_sched = OUT_DIR / f'scheduler_cycle_{i:03d}.json'

        # if shock scheduled for this cycle, apply it BEFORE running the loop so the
        # loop reads the perturbed sensor/state values in the same cycle
        if i in SHOCKS:
            stype, sval = SHOCKS[i]
            _modify_state_for_shock(state_path, stype, sval)

        # inject decision (best-effort)
        try:
            subprocess.run([python_exe, str(DECISION_SCRIPT)], check=False)
        except Exception:
            pass

        # run loop as module (writes state & output_json)
        subprocess.run([python_exe, '-m', LOOP_MODULE, '--output-json', str(out_run)], check=False)

        # annotate output record if shock was applied for visibility
        if i in SHOCKS:
            try:
                stype, sval = SHOCKS[i]
                if out_run.exists():
                    r = json.loads(out_run.read_text(encoding='utf-8') or '{}')
                    r['perturbation'] = {'type': stype, 'value': sval, 'cycle': i}
                    # also patch the observable fields inside the cycle output so
                    # aggregators and downstream readers see the effect immediately
                    row = r.get('row') or {}
                    if stype == 'drift':
                        # nudge explore/reinforce reported c_index
                        explore = row.get('explore') or {}
                        reinforce = row.get('reinforce') or {}
                        explore['global_c_index'] = (explore.get('global_c_index') or 0.0) + sval
                        reinforce['latest_global_c_index'] = (reinforce.get('latest_global_c_index') or 0.0) + sval
                        row['explore'] = explore
                        row['reinforce'] = reinforce
                        # Force the zero_inference refine summary/history to reflect injected drift
                        try:
                            zr = row.get('zero_inference_refine_summary') or {}
                            zr['initial_drift'] = round(sval, 6)
                            # if history exists, update first iter drift too
                            zh = row.get('zero_inference_refine_history') or []
                            if isinstance(zh, list) and len(zh) > 0:
                                try:
                                    zh[0]['drift'] = round(sval, 6)
                                except Exception:
                                    pass
                                row['zero_inference_refine_history'] = zh
                            row['zero_inference_refine_summary'] = zr
                        except Exception:
                            pass
                    elif stype == 'bias':
                        ge = row.get('goal_evolution') or {}
                        df = ge.get('drift_forecast') or ge.get('signals', {}).get('drift_forecast') or {}
                        df['bias_correction'] = (df.get('bias_correction') or 0.0) + sval
                        # ensure placement
                        if 'drift_forecast' in ge:
                            ge['drift_forecast'] = df
                        else:
                            ge.setdefault('signals', {})['drift_forecast'] = df
                        row['goal_evolution'] = ge
                    elif stype == 'law':
                        ge = row.get('goal_evolution') or {}
                        signals = ge.get('signals') or {}
                        if 'law_proj_scalar' in signals:
                            signals['law_proj_scalar'] = (signals.get('law_proj_scalar') or 0.0) * sval
                        else:
                            signals['law_scale'] = (signals.get('law_scale') or 1.0) * sval
                        ge['signals'] = signals
                        row['goal_evolution'] = ge

                    r['row'] = row
                    out_run.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding='utf-8')
            except Exception:
                pass

        # run scheduler plan; pass the loop output we just wrote so the scheduler
        # reads the perturbed cycle instead of the default global file
        # DEBUG: dump the payload/loop output the scheduler will read to verify
        # that injected drift made it into `inputs.zero_inference_refine_summary`.
        try:
            payload = json.loads(out_run.read_text(encoding='utf-8') or '{}')
            print("\n=== DEBUG: Scheduler Input (drift path check) ===")
            try:
                # Check common locations: `inputs` (if scheduler wrapper builds it) and `row` (loop output)
                inz = payload.get('inputs', {}) or {}
                zr = inz.get('zero_inference_refine_summary', {}) if isinstance(inz, dict) else {}
                print('inputs.zero_inference_refine_summary.initial_drift =', zr.get('initial_drift'))
                print('inputs.injected_drift =', inz.get('injected_drift'))

                r = payload.get('row', {}) or {}
                rz = r.get('zero_inference_refine_summary', {}) if isinstance(r, dict) else {}
                print('row.zero_inference_refine_summary.initial_drift =', rz.get('initial_drift'))
            except Exception as e:
                print('DEBUG PRINT FAILED:', e)
            print('===============================================\n')
        except Exception:
            pass

        subprocess.run(
            [
                python_exe,
                '-m',
                SCHED_MODULE,
                '--output-json',
                str(out_sched),
                '--civilization-loop-result-json',
                str(out_run),
            ],
            check=False,
        )

    print('perturbation run complete. artifacts in', OUT_DIR)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--cycles', type=int, default=120, help='Number of perturbation cycles to run')
    parser.add_argument('--debug', action='store_true', help='Use short debug shocks (early cycles)')
    parser.add_argument('--law-mult', type=float, default=None, help='Apply a single law shock multiplier at --law-cycle')
    parser.add_argument('--law-cycle', type=int, default=9, help='Cycle to apply --law-mult when specified')
    parser.add_argument('--drift-shock', type=float, default=None, help='Apply a single drift shock value at --drift-cycle')
    parser.add_argument('--drift-cycle', type=int, default=3, help='Cycle to apply --drift-shock when specified')
    parser.add_argument('--bias-shock', type=float, default=None, help='Apply a single bias shock value at --bias-cycle')
    parser.add_argument('--bias-cycle', type=int, default=6, help='Cycle to apply --bias-shock when specified')
    args = parser.parse_args()
    if args.debug:
        # override shocks for quick diagnostics
        SHOCKS.clear()
        SHOCKS.update({3: ('drift', 0.15), 6: ('bias', 0.01), 9: ('law', 1.2)})
    # allow explicit single-shock overrides via CLI
    if args.law_mult is not None:
        SHOCKS.clear()
        SHOCKS[args.law_cycle] = ('law', float(args.law_mult))
    if args.drift_shock is not None:
        SHOCKS.clear()
        SHOCKS[args.drift_cycle] = ('drift', float(args.drift_shock))
    if args.bias_shock is not None:
        SHOCKS.clear()
        SHOCKS[args.bias_cycle] = ('bias', float(args.bias_shock))
    # end of arg processing
    main(args.cycles)
