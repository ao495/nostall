#!/usr/bin/env python
"""Mini Civilization Observation Cycle - Gen-2 Phase 1"""
from pathlib import Path
import json
import sys
from typing import Any, Dict, Optional

# Ensure we're in the right directory
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

import nostall_parallel_runner
from nostall_parallel_runner import run_parallel_phase

BASE_DIR = ROOT_DIR / "nostall_os"
STATE_DIR = BASE_DIR / "state"
LEARNING_STATE_PATH = STATE_DIR / "learning_state.json"
XP_LOG_PATH = ROOT_DIR / "nostall-cursor" / "media" / "xp" / "xp_log.jsonl"


def _load_state() -> Dict[str, Any]:
    if LEARNING_STATE_PATH.exists():
        return json.loads(LEARNING_STATE_PATH.read_text(encoding="utf-8"))
    return {}


def _load_last_xp_entry() -> Optional[Dict[str, Any]]:
    if not XP_LOG_PATH.exists():
        return None
    entry = None
    with XP_LOG_PATH.open("r", encoding="utf-8") as stream:
        for line in stream:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
    return entry


def run_observation():
    """Execute one parallel phase cycle and surface Gen-1 metrics."""
    print("[Gen-2 Observation] Starting cycle...")
    print("=" * 60)

    print("[DEBUG] runner file:", nostall_parallel_runner.__file__)

    prompt_to_test = """
次のコードについて、以下の3段階で処理してください：

1. 構造抽出（主要な責務、依存、データフローを説明）
2. 問題点評価（冗長性、境界の不整合、不要な依存を指摘）
3. リファクタリング案作成（API削減・責務再配置・状態保持の最適化を提案）

対象コード:
def compute(x, y):
    total = 0
    for i in range(x):
        if i % 2 == 0:
            total += i * y
        else:
            total -= i
    return total
"""
    # Pre-process clarify phase with local model to ensure phi3 is used end-to-end
    print("\n[Phase] Pre-processing phases with local model...")
    from nostall_queue_engine import call_local_model, select_local_model
    import os
    
    # Ensure local model selection
    model, _ = select_local_model(os.environ.get("NOSTALL_LOCAL_MODEL") or "phi3")
    if model:
        # 1. Clarify phase - keep original prompt
        clarify_prompt = f"不明点を1~3個の質問だけで返す。質問のみ。説明禁止。\n\n{prompt_to_test.strip()}"
        clarify_result = ""
        try:
            clarify_result = call_local_model(model, clarify_prompt, timeout=60)
            print(f"[Local Clarify] Result: {repr(clarify_result[:80])}")
        except Exception as e:
            print(f"[Local Clarify] Failed: {e}")
        
        # 2. Draft phase - use original prompt, not accumulated
        draft_prompt = f"回答案を作る。簡潔に。\n\n{prompt_to_test.strip()}"
        draft_result = ""
        try:
            draft_result = call_local_model(model, draft_prompt, timeout=60)
            print(f"[Local Draft] Result: {repr(draft_result[:80])}")
        except Exception as e:
            print(f"[Local Draft] Failed: {e}")
        
        # 3. Improve phase - use original prompt + draft, not accumulated all
        improve_prompt = f"改善版を作る。簡潔・正確に。\n\n{prompt_to_test.strip()}"
        if draft_result and "error" not in draft_result.lower():
            improve_prompt = f"改善版を作る。簡潔・正確に。\n\nDraft:\n{draft_result}"
        improve_result = ""
        try:
            improve_result = call_local_model(model, improve_prompt, timeout=60)
            print(f"[Local Improve] Result: {repr(improve_result[:80])}")
        except Exception as e:
            print(f"[Local Improve] Failed: {e}")
        
        # 4. Quality phase - use original prompt + improve result only
        quality_prompt = f"欠陥を指摘。問題なし=OK のみ。\n\n{prompt_to_test.strip()}"
        if improve_result and "error" not in improve_result.lower():
            quality_prompt = f"欠陥を指摘。問題なし=OK のみ。\n\nAnswer:\n{improve_result}"
        quality_result = ""
        try:
            quality_result = call_local_model(model, quality_prompt, timeout=60)
            print(f"[Local Quality] Result: {repr(quality_result[:80])}")
        except Exception as e:
            print(f"[Local Quality] Failed: {e}")
    
    print("\n[Phase] Running run_parallel_phase()...")
    result = run_parallel_phase(prompt_to_test.strip())
    print(f"[Phase] Result: {result[:120]}...")

    state = _load_state()
    flow_history = state.get("flow_delta_history", [])
    redundancy = state.get("redundancy")
    dependency_status = state.get("dependency_graph_status", {})
    api_candidates = state.get("api_disappear_candidates", [])
    
    # Gen-7 Debug
    obs_cycle_count = state.get("observation_cycle_count", 0)
    gen7_log = state.get("gen7_evolution_log", [])

    print("\n=== Gen-1 Metrics ===")
    print(f"flow_delta_history ({len(flow_history)} entries):")
    if flow_history:
        print(json.dumps(flow_history[-3:], indent=2, ensure_ascii=False))
    else:
        print("  (empty)")
    print(f"\nredundancy: {json.dumps(redundancy, ensure_ascii=False)}")
    print(f"\ndependency_graph_status: {json.dumps(dependency_status, ensure_ascii=False)}")
    print(f"\napi_disappear_candidates ({len(api_candidates)}):")
    if api_candidates:
        print(json.dumps(api_candidates[-3:], indent=2, ensure_ascii=False))
    else:
        print("  (empty)")
    
    print(f"\n=== Gen-7 Status ===")
    print(f"observation_cycle_count: {obs_cycle_count}")
    if (obs_cycle_count + 1) % 10 == 0:
        print(f"⚠️  GEN-7 WILL FIRE ON NEXT CYCLE!")
    else:
        cycles_left = 10 - (obs_cycle_count % 10)
        print(f"Cycles until Gen-2: {cycles_left}")
    print(f"gen7_evolution_log entries: {len(gen7_log)}")
    if gen7_log:
        print(f"Latest: Gen {gen7_log[-1].get('generation')} at cycle {gen7_log[-1].get('observation_cycle')}")

    xp_entry = _load_last_xp_entry()
    print(f"\nlatest XP entry: {json.dumps(xp_entry, ensure_ascii=False)}")

    print("\n[Gen-2 Observation] Cycle complete!")


if __name__ == "__main__":
    run_observation()
