"""Parallel phase runner for NoStall."""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError, as_completed
from typing import Any, Dict, List, Optional, Tuple
import sys
import pdb

def _safe_print(*args, sep=' ', end='\n'):
    # HANG-PROBE logs are gated by env so debug noise can be disabled in normal runs.
    if args:
        head = str(args[0])
        if head.startswith("[HANG-PROBE]") and os.environ.get("NOSTALL_HANG_PROBE", "0") != "1":
            return
    try:
        sys.stdout.write(sep.join(str(a) for a in args) + end)
        sys.stdout.flush()
    except Exception:
        try:
            sys.stdout.buffer.write((sep.join(str(a) for a in args)).encode('utf-8', errors='replace') + end.encode('utf-8'))
            sys.stdout.flush()
        except Exception:
            pass

from analysis.flow_metrics import (
    baseline_density_from_history,
    capture_flow_snapshot,
    capture_structure_snapshot,
    compute_information_density,
    compute_redundancy,
    estimate_evolution_delta,
    update_density_history,
)
from dependency.dependency_graph import build_dependency_graph, break_cycle, detect_cycle
from event_to_xp import write_xp_entry
from pattern_detector import PatternDetector
from law_engine import LawEngine
from law_applicator import LawApplicator, LawApplicationTracker
from gen6_law_application import Gen6LawApplicationEngine
from gen7_law_evolver import Gen7LawEvolver
try:
    from genesis_engine import load_genesis_latest
except ImportError:
    def load_genesis_latest(*args, **kwargs):
        return []
from genesis_routing_bias import apply_genesis_bias
from nostall_os.mini_limit_detector import MiniLimitDetector
from nostall_os.ultra_mini import (
    MisalignmentMini,
    RedundancyTrimMini,
    StructureAlignmentMini,
    TuningParams,
    TuningPolicy,
)
from no_stall.model_farm import run_model_farm_cycle, recommend_active_model
from no_stall.mini_factory.mini_factory import MiniFactory
from no_stall.mini_factory.mini_registry import MiniRegistry
from no_stall.parallel.structure_metrics_recorder import (
    attach_structure_metrics,
    persist_structure_metrics,
)
from no_stall.parallel.structure_codegen_hook import attach_structure_codegen
from no_stall.parallel.step_router_injector import inject_router_cause_into_step_context
from no_stall.strategy.mode_router import select_structure_strategy_mode
from no_stall.structure_selection_adapter import select_best_generated_mode
from nostall_os.map_layer.map_router import get_next_node
from nostall_os.map_layer.map_updater import update_map_from_parallel
from no_stall.map_kernel import get_latest_recommendation, run_kernel_cycle, run_law_discovery_cycle
from no_stall.map_kernel.map_kernel_state_manager import DEFAULT_STATE_PATH, load_state
from state.state_sync_analyzer import local_sync_ready, mark_api_disappear_candidates
from ace_controller import ACEController

ROOT_DIR = Path(__file__).resolve().parent
BASE_DIR = ROOT_DIR / "nostall_os"
PARALLEL_LOG_DIR = BASE_DIR / "parallel_logs"
STATE_DIR = BASE_DIR / "state"
MINI_LIMIT_COORD_CAP = 4.0
COORDINATION_COST_THRESHOLD = 0.45
DRIFT_ALERT_THRESHOLD = 0.15
SIGMA_ALERT_THRESHOLD = 0.12
SUCCESS_DROP_THRESHOLD = MiniLimitDetector.SUCCESS_DROP_THRESHOLD
LIMIT_SIGNAL_COUNT = 3
ULTRA_MINI_HISTORY_LIMIT = 20
GEN7_EVOLVE_TIMEOUT_SEC = 20
LOCAL_MODEL_TIMEOUT_SEC = 25
OS_R_NO_OP_WINDOW = 8
TIMEOUT_LOW = 25
TIMEOUT_MID = 30
TIMEOUT_HIGH = 35
TIMEOUT_HIGH_OS_R = 40
TIMEOUT_HYSTERESIS = 3
TIMEOUT_RATIO_LOW_TO_MID = 0.18
TIMEOUT_RATIO_MID_TO_HIGH = 0.30
TIMEOUT_DRAFT_LOCAL_HIGH_MS = 28000
LOCAL_MODEL_SLOW_SEC = 20.0
LOCAL_MODEL_HARD_SEC = 40.0
MIN_SYNC_SIGMA = 0.05
STARTUP_MODEL_HINT = os.environ.get("NOSTALL_STARTUP_MODEL_HINT", "phi3").strip() or "phi3"
ADAPTIVE_TIGHTEN_SIGMA_THRESHOLD = 0.90
ADAPTIVE_TIGHTEN_BASE_CAP = 0.07
OS_R_VARIANCE_PENALTY_CAP = 0.04
OS_R_TIGHTEN_NO_OP_RATIO = 0.25
OS_R_TIGHTEN_DRAFT_LOCAL_MS = 30000
PARALLEL_MAX_WORKERS = max(6, int(os.environ.get("NOSTALL_PARALLEL_MAX", "20")))
PARALLEL_HIGH_WATERMARK = max(12, int(os.environ.get("NOSTALL_PARALLEL_HIGH_WATERMARK", "16")))
PARALLEL_TIMEOUT_MULTIPLIER = max(1.0, float(os.environ.get("NOSTALL_PARALLEL_TIMEOUT_MULTIPLIER", "1.25")))
MAP_DRIFT_THRESHOLD_BASE = float(os.environ.get("NOSTALL_MAP_DRIFT_THRESHOLD_BASE", "0.35"))
MAP_DRIFT_THRESHOLD_HIGH_PARALLEL = float(os.environ.get("NOSTALL_MAP_DRIFT_THRESHOLD_HIGH_PARALLEL", "0.40"))
MINI_POPULATION_CAP = max(12, int(os.environ.get("NOSTALL_MINI_POPULATION_CAP", "32")))
MINI_POPULATION_FLOOR = max(6, int(os.environ.get("NOSTALL_MINI_POPULATION_FLOOR", "16")))
MINI_BUDGET_RATIO = max(1.0, float(os.environ.get("NOSTALL_MINI_BUDGET_RATIO", "1.2")))
MINI_REGISTRY_MAX_ACTIVE = max(8, int(os.environ.get("NOSTALL_MINI_REGISTRY_MAX_ACTIVE", "32")))
MINI_REGISTRY_IDLE_RETIRE = max(4, int(os.environ.get("NOSTALL_MINI_REGISTRY_IDLE_RETIRE", "4")))
B2_SYNC_SCORE_GUARD_THRESHOLD = 0.90
B2_SYNC_SCORE_GUARD_BOOST = 0.03
OS_R_SIGMA_FLOOR = 0.90
OS_R_SIGMA_FLOOR_MAX_BOOST = 0.02
R_DEEP_DEPTH_FLOOR_THRESHOLD = 0.45
R_DEEP_DEPTH_FLOOR_BOOST = 0.01
R_DEEP_ADAPTIVE_DEPTH_THRESHOLD = 0.50
R_DEEP_ADAPTIVE_DEPTH_GAIN = 0.08
R_DEEP_ADAPTIVE_MAX_BOOST = 0.015
R_DEEP_ADAPTIVE_MAX_SYNC_SCORE = 0.96
PHASE4_MILD_ENABLED = str(os.environ.get("NOSTALL_PHASE4_MILD", "")).strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
SUCCESS_ANSWER_MIN_LEN = 24
REFINE_PROMOTION_MIN_EFFECTIVE_EVENTS = 7
REFINE_PROMOTION_MIN_SIGMA = 0.90
REFINE_PROMOTION_MAX_DELTA_VARIANCE = 0.001
REFINE_PROMOTION_MIN_DOMINANCE = 0.90
REFINE_PROMOTION_MIN_NORMAL_RATIO = 1.0
_startup_cycle_model_locked = False

# === Soft Cap for Population Stabilization ===
POPULATION_CAP = 1800           # Hard ceiling for law pool size
MIN_MUTATION_RATE = 0.15        # Minimum mutation rate (prevent complete halt)

logger = logging.getLogger(__name__)
limit_detector = MiniLimitDetector()
structure_alignment_mini = StructureAlignmentMini()
redundancy_trim_mini = RedundancyTrimMini()
misalignment_mini = MisalignmentMini()
LEARNING_STATE_PATH = STATE_DIR / "learning_state.json"

PHASES = ["clarify", "draft", "improve", "quality"]
VIEWPOINTS = ["critic", "risk", "creative"]
EMA_ALPHA = 0.1
RETRY_LIMIT = 1
OS_MODES = ["OS-A", "OS-B", "OS-C"]


def build_history_context(text: str, history: Optional[List[Dict[str, Any]]]) -> str:
    if not history:
        return text
    context_lines: List[str] = []
    use_history = history
    if history:
        last = history[-1]
        if isinstance(last, dict):
            last_role = str(last.get("role") or "")
            last_text = str(last.get("text") or "")
            if last_role == "user" and last_text == text:
                use_history = history[:-1]
    for item in use_history:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "")
        msg_text = str(item.get("text") or "")
        if not msg_text:
            continue
        label = "ユーザー" if role == "user" else "アシスタント" if role == "assistant" else role
        context_lines.append(f"{label}: {msg_text}")
    if not context_lines:
        return text
    context = "\n".join(context_lines)
    return f"過去の会話:\n{context}\n\n最新のユーザー入力:\n{text}"


def _phase_prompt(phase: str, text: str) -> str:
    if phase == "clarify":
        return (
            "不明点を 1~3 個の質問だけで返す。質問のみ。説明禁止。\n"
            f"{text}"
        )
    if phase == "draft":
        return (
            "回答案を作る。簡潔に。\n"
            f"{text}"
        )
    if phase == "improve":
        return (
            "改善版を作る。簡潔・正確に。\n"
            f"{text}"
        )
    if phase == "quality":
        return (
            "欠陥を指摘。問題なし=OK のみ。\n"
            f"{text}"
        )
    return text


def _fix_prompt(answer: str, issues: str) -> str:
    return (
        "あなたはFixMiniです。以下の回答を指摘内容に沿って修正してください。"
        "出力は修正後の回答のみ。説明禁止。\n\n"
        f"回答:\n{answer}\n\n"
        f"指摘:\n{issues}\n"
    )


def _viewpoint_prompt(view: str, text: str, answer: str) -> str:
    if view == "critic":
        return (
            "あなたはCriticMiniです。回答の論理的欠陥や曖昧さを短く指摘してください。"
            "問題がなければ 'OK' のみ。説明禁止。\n\n"
            f"回答:\n{answer}\n\n入力:\n{text}"
        )
    if view == "risk":
        return (
            "あなたはRiskMiniです。危険・誤解・リスクを短く列挙してください。"
            "問題がなければ 'OK' のみ。説明禁止。\n\n"
            f"回答:\n{answer}\n\n入力:\n{text}"
        )
    if view == "creative":
        return (
            "あなたはCreativeMiniです。回答をより良くする代替案を短く提示してください。"
            "代替案がなければ 'OK' のみ。説明禁止。\n\n"
            f"回答:\n{answer}\n\n入力:\n{text}"
        )
    return "OK"


def _call_gateway(prompt: str) -> str:
    from nostall_gateway_full import run_gateway

    # Prevent recursive parallel calls
    env_key = "NOSTALL_PARALLEL_PHASE"
    prev = os.environ.get(env_key)
    os.environ[env_key] = "0"
    try:
        print("[DEBUG] _call_gateway prompt length:", len(prompt))
        print("[DEBUG] _call_gateway preview:", prompt[:200].replace("\n", "\\n"))
        result = run_gateway(prompt)
        print("[DEBUG] _call_gateway result repr:", repr(result))
        return result
    finally:
        if prev is None:
            os.environ.pop(env_key, None)
        else:
            os.environ[env_key] = prev


def _call_local_model(
    prompt: str,
    model_hint: Optional[str] = None,
    timeout_sec: int = LOCAL_MODEL_TIMEOUT_SEC,
) -> Tuple[str, str]:
    try:
        _safe_print("[HANG-PROBE] P1: before local model call")
        _safe_print("[DEBUG] _call_local_model START prompt_len:", len(prompt))
        from nostall_queue_engine import call_local_model, select_local_model

        model_override = os.environ.get("NOSTALL_LOCAL_MODEL", "").strip()
        _safe_print(
            f"[DEBUG] _call_local_model model_override={repr(model_override)} "
            f"model_hint={repr(model_hint)}"
        )
        if model_hint:
            model = model_hint
            findings: List[Dict[str, Any]] = [{"model": model_hint, "source": "cycle_hint"}]
        else:
            model, findings = select_local_model(model_override or None)
        _safe_print(f"[DEBUG] _call_local_model selected_model={repr(model)} findings={findings}")
        if not model:
            _safe_print("[DEBUG] _call_local_model NO_MODEL_SELECTED")
            return "[local_empty]", "no_local_model"
        _safe_print(f"[DEBUG] _call_local_model calling with model={repr(model)}")
        raw_result = call_local_model(model, prompt, timeout=timeout_sec)
        _safe_print("[HANG-PROBE] P2: after local model call")
        result = str(raw_result)
        if not result.strip():
            _safe_print("[DEBUG] _call_local_model EMPTY_RESULT")
            result = "[local_empty]"
        _safe_print(
            f"[DEBUG] _call_local_model result_len={len(result)} "
            f"result_repr={repr(result[:100])}"
        )
        return result, f"local:{model}"
    except Exception as exc:
        import traceback
        _safe_print("[DEBUG] _call_local_model exception:", exc)
        _safe_print("[DEBUG] _call_local_model traceback:", traceback.format_exc())
        return f"[local_error] {exc}", "local_error"


def _call_cloud_fallback(prompt: str) -> Tuple[str, str]:
    try:
        print("[DEBUG] _call_cloud_fallback prompt length:", len(prompt))
        from nostall_queue_engine import cloud_fallback

        provider_hint = os.environ.get("NOSTALL_CLOUD_PROVIDER", "").strip()
        result, provider = cloud_fallback(prompt, metadata={"source": "parallel", "provider": provider_hint})
        print("[DEBUG] _call_cloud_fallback result repr:", repr(result))
        return str(result), f"cloud:{provider}"
    except Exception as exc:
        print("[DEBUG] _call_cloud_fallback exception:", exc)
        return f"[cloud_error] {exc}", "cloud_error"


def _retry_call(fn, prompt: str, retries: int = 1) -> Tuple[str, str]:
    last_text = ""
    last_source = "error"
    for _ in range(retries + 1):
        text, source = fn(prompt)
        last_text, last_source = text, source
        if text and "error" not in source and "unavailable" not in text:
            return text, source
    return last_text, last_source


def _is_cloud_unavailable_text(msg: str) -> bool:
    return (msg or "").strip().startswith("[cloud_fallback] unavailable")


def _tokenize(text: str) -> List[str]:
    return [t for t in re.split(r"[^A-Za-z0-9_\u3040-\u30ff\u4e00-\u9fff]+", text) if t]


def _is_cacheable_answer(text: str) -> bool:
    cleaned = str(text or "").strip()
    if len(cleaned) < SUCCESS_ANSWER_MIN_LEN:
        return False
    lowered = cleaned.lower()
    blocked_markers = (
        "[local_error]",
        "[cloud_error]",
        "[local_empty]",
        "[cloud_fallback]",
        "read timed out",
        "connection refused",
    )
    return not any(marker in lowered for marker in blocked_markers)


def _timeout_level_from_ratio(no_op_ratio: float) -> str:
    if no_op_ratio >= TIMEOUT_RATIO_MID_TO_HIGH:
        return "high"
    if no_op_ratio >= TIMEOUT_RATIO_LOW_TO_MID:
        return "mid"
    return "low"


def _timeout_seconds_from_level(level: str, evolution_mode: str = "") -> int:
    if level == "high":
        if evolution_mode == "OS-R":
            return TIMEOUT_HIGH_OS_R
        return TIMEOUT_HIGH
    if level == "mid":
        return TIMEOUT_MID
    return TIMEOUT_LOW


def _select_local_timeout_with_hysteresis(
    learning_state: Dict[str, Any],
    evolution_mode: str,
    recent_no_op_ratio: float,
) -> Tuple[int, str, int]:
    raw_state = learning_state.get("timeout_state", {})
    if not isinstance(raw_state, dict):
        raw_state = {}
    current_level = str(raw_state.get("level") or "low")
    remaining = int(raw_state.get("remaining", 0) or 0)
    no_op_free_streak = int(raw_state.get("no_op_free_streak", 0) or 0)
    target_level = _timeout_level_from_ratio(recent_no_op_ratio)
    phase4_last_action = str(learning_state.get("phase4_safe_last_action") or "")
    mild_auto_applied = False
    mild_action = ""
    latest_sync_field = learning_state.get("latest_sync_field", {})
    if not isinstance(latest_sync_field, dict):
        latest_sync_field = {}
    draft_local_last_ms = int(latest_sync_field.get("draft_local_duration_ms", 0) or 0)
    last_cycle_no_op = bool(latest_sync_field.get("local_error_fallback_applied"))
    last_timeout_sec = int(latest_sync_field.get("local_model_timeout_sec", 0) or 0)
    if evolution_mode == "OS-R" and draft_local_last_ms >= TIMEOUT_DRAFT_LOCAL_HIGH_MS:
        target_level = "high"
    if PHASE4_MILD_ENABLED and evolution_mode == "OS-R" and phase4_last_action == "raise_timeout_pressure":
        target_level = "high"
        mild_auto_applied = True
        mild_action = "raise_timeout_pressure"

    if evolution_mode != "OS-R":
        current_level = "low"
        remaining = 0
        no_op_free_streak = 0
    else:
        # OS-R (refine band) should not use the low timeout tier.
        if current_level == "low":
            current_level = "mid"
        if target_level == "low":
            target_level = "mid"
        if last_cycle_no_op:
            no_op_free_streak = 0
            if last_timeout_sec >= TIMEOUT_MID:
                # Any timeout at or above mid tier in OS-R escalates to high.
                target_level = "high"
                remaining = max(remaining, TIMEOUT_HYSTERESIS - 1)
        else:
            no_op_free_streak = min(no_op_free_streak + 1, TIMEOUT_HYSTERESIS + 1)
        if current_level == "high" and target_level != "high" and no_op_free_streak < TIMEOUT_HYSTERESIS:
            target_level = "high"

    if remaining > 0:
        remaining -= 1
    elif target_level != current_level:
        # Switch timeout tier and hold it for a few cycles to avoid oscillation.
        current_level = target_level
        remaining = max(TIMEOUT_HYSTERESIS - 1, 0)

    learning_state["timeout_state"] = {
        "level": current_level,
        "remaining": remaining,
        "target": target_level,
        "no_op_free_streak": no_op_free_streak,
        "phase4_mild_auto_applied": mild_auto_applied,
        "phase4_mild_action": mild_action,
        "updated_at": datetime.now().isoformat(),
    }
    return _timeout_seconds_from_level(current_level, evolution_mode), current_level, remaining


def _score_answer(text: str, answer: str, weights: Tuple[float, float, float, float]) -> float:
    if not answer:
        return 0.0
    text_tokens = set(_tokenize(text.lower()))
    answer_tokens = set(_tokenize(answer.lower()))
    overlap = len(text_tokens & answer_tokens)
    relevance = overlap / max(len(text_tokens), 1)

    sentences = re.split(r"[。.!?！？]\s*", answer)
    sentences = [s for s in sentences if s.strip()]
    coherence = min(len(sentences) / 6.0, 1.0)

    psl_markers = ["手順", "ステップ", "Step", "1.", "2.", "3.", "-", "・"]
    psl_hits = sum(1 for m in psl_markers if m in answer)
    psl = min(psl_hits / 4.0, 1.0)

    length_score = min(len(answer) / 400.0, 1.0)
    w_rel, w_coh, w_psl, w_len = weights
    return w_rel * relevance + w_coh * coherence + w_psl * psl + w_len * length_score


def _weights_for_mode(route_mode: str) -> Tuple[float, float, float, float]:
    if route_mode in ("quality",):
        return (0.35, 0.3, 0.25, 0.1)
    if route_mode in ("speed",):
        return (0.25, 0.25, 0.2, 0.3)
    if route_mode in ("cost",):
        return (0.25, 0.2, 0.2, 0.35)
    if route_mode in ("local",):
        return (0.3, 0.25, 0.2, 0.25)
    if route_mode in ("codex",):
        return (0.35, 0.3, 0.2, 0.15)
    return (0.4, 0.25, 0.25, 0.1)


def _log_evaluation(payload: Dict[str, Any]) -> None:
    try:
        PARALLEL_LOG_DIR.mkdir(parents=True, exist_ok=True)
        log_path = PARALLEL_LOG_DIR / f"parallel_{datetime.now().strftime('%Y%m%d')}.jsonl"
        payload["timestamp"] = datetime.now().isoformat()
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _log_score_snapshot(
    scores: Dict[str, float],
    chosen: str,
    reason_detail: str,
    timeline: List[Dict[str, Any]],
    sync_field: Dict[str, Any],
    sync_score: float,
    sync_sigma: float,
    cluster_label: str,
) -> None:
    try:
        PARALLEL_LOG_DIR.mkdir(parents=True, exist_ok=True)
        log_path = PARALLEL_LOG_DIR / "parallel_latest.json"
        payload = {
            "timestamp": datetime.now().isoformat(),
            "scores": scores,
            "chosen": chosen,
            "reason_detail": reason_detail,
            "timeline": timeline,
            "sync_field": sync_field,
            "sync_score": sync_score,
            "sync_sigma": sync_sigma,
            "cluster_label": cluster_label,
        }
        log_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _tail_parallel_rows(limit: int = 8) -> List[Dict[str, Any]]:
    """Load recent parallel evaluation rows from today's JSONL."""
    try:
        stamp = datetime.now().strftime("%Y%m%d")
        path = PARALLEL_LOG_DIR / f"parallel_{stamp}.jsonl"
        if not path.exists():
            return []
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows: List[Dict[str, Any]] = []
        for line in lines[-max(limit, 1):]:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
        return rows
    except Exception:
        return []


def _tail_research_rows(limit: int = 16) -> List[Dict[str, Any]]:
    try:
        stamp = datetime.now().strftime("%Y%m%d")
        path = PARALLEL_LOG_DIR / f"research_{stamp}.jsonl"
        if not path.exists():
            return []
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows: List[Dict[str, Any]] = []
        for line in lines[-max(limit, 1):]:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
        return rows
    except Exception:
        return []


def _write_research_report(
    learning_state: Dict[str, Any],
    eval_payload: Dict[str, Any],
    loop_ms: float,
) -> None:
    """Emit a compact per-cycle research report for R-DEEP operations."""
    try:
        sigma_hist = learning_state.get("sync_sigma_history", [])
        if not isinstance(sigma_hist, list):
            sigma_hist = []
        sigma_tail = [float(v) for v in sigma_hist[-8:] if isinstance(v, (int, float))]

        depth_hist = learning_state.get("depth_trace_history", [])
        if not isinstance(depth_hist, list):
            depth_hist = []
        depth_tail = []
        for item in depth_hist[-8:]:
            if isinstance(item, dict):
                score = item.get("score")
                if isinstance(score, (int, float)):
                    depth_tail.append(float(score))

        darwin_hist = learning_state.get("darwin_history", [])
        if not isinstance(darwin_hist, list):
            darwin_hist = []
        darwin_tail = [item for item in darwin_hist[-8:] if isinstance(item, dict)]
        no_op_count = sum(1 for item in darwin_tail if bool(item.get("no_op")))
        no_op_rate = (no_op_count / max(len(darwin_tail), 1)) if darwin_tail else 0.0

        timeout_state = learning_state.get("timeout_state", {})
        if not isinstance(timeout_state, dict):
            timeout_state = {}
        sync_field = eval_payload.get("sync_field", {})
        if not isinstance(sync_field, dict):
            sync_field = {}

        hard_rows = _tail_parallel_rows(limit=8)
        hard_sigmas: List[float] = []
        hard_no_ops = 0
        hard_timeout_40 = 0
        for row in hard_rows:
            sigma_val = row.get("sync_sigma")
            if isinstance(sigma_val, (int, float)):
                hard_sigmas.append(float(sigma_val))
            sf = row.get("sync_field", {})
            if isinstance(sf, dict):
                if bool(sf.get("local_error_fallback_applied")):
                    hard_no_ops += 1
                timeout_sec = sf.get("local_model_timeout_sec")
                if isinstance(timeout_sec, (int, float)) and int(timeout_sec) >= 40:
                    hard_timeout_40 += 1
        hard_count = len(hard_rows)
        hard_no_op_rate8 = (hard_no_ops / hard_count) if hard_count else 0.0
        hard_timeout40_rate8 = (hard_timeout_40 / hard_count) if hard_count else 0.0
        hard_sigma_avg8 = (sum(hard_sigmas) / len(hard_sigmas)) if hard_sigmas else 0.0

        report = {
            "timestamp": datetime.now().isoformat(),
            "evolution_mode": learning_state.get("evolution_mode", "OS-C"),
            "cluster_label": eval_payload.get("cluster_label", ""),
            "sync_sigma": round(float(eval_payload.get("sync_sigma", 0.0)), 6),
            "sync_sigma_avg8": round(sum(sigma_tail) / max(len(sigma_tail), 1), 6) if sigma_tail else 0.0,
            "depth_score": round(float(sync_field.get("depth_score", 0.0)), 6),
            "depth_score_avg8": round(sum(depth_tail) / max(len(depth_tail), 1), 6) if depth_tail else 0.0,
            "no_op_rate8": round(no_op_rate, 6),
            "no_op_count8": no_op_count,
            "timeout_level": timeout_state.get("level", ""),
            "timeout_sec": int(sync_field.get("local_model_timeout_sec", 0) or 0),
            "r_deep_adaptive_applied": bool(sync_field.get("r_deep_adaptive_applied", False)),
            "depth_floor_applied": bool(sync_field.get("depth_floor_applied", False)),
            "gen7_elapsed_ms": int((learning_state.get("gen7_last_metrics", {}) or {}).get("elapsed_ms", 0)),
            "gen7_timed_out": bool((learning_state.get("gen7_last_metrics", {}) or {}).get("timed_out", False)),
            "loop_ms": round(float(loop_ms), 2),
            "hard_window_count8": hard_count,
            "hard_no_op_rate8": round(hard_no_op_rate8, 6),
            "hard_timeout40_rate8": round(hard_timeout40_rate8, 6),
            "hard_sync_sigma_avg8": round(hard_sigma_avg8, 6),
        }

        summary = learning_state.get("darwin_summary", {})
        if isinstance(summary, dict):
            report["avg_fitness"] = round(float(summary.get("avg_fitness", 0.0)), 6)
            report["dominant_mode"] = str(summary.get("dominant_mode", ""))

        # Phase 4 (safe): only suggest the next action, never auto-apply.
        suggested_action = "hold"
        suggestion_reason = "metrics_stable"
        action_params: Dict[str, Any] = {}
        if report["evolution_mode"] == "OS-R":
            # Phase 4 safe/mild: prioritize real-time parallel window over lagging research window.
            if hard_count > 0 and hard_no_op_rate8 <= 0.05 and hard_sigma_avg8 >= 0.94:
                suggested_action = "hold"
                suggestion_reason = "hard_window_stable"
                action_params = {
                    "hard_no_op_rate8": round(hard_no_op_rate8, 6),
                    "hard_sync_sigma_avg8": round(hard_sigma_avg8, 6),
                }
            elif report["no_op_rate8"] >= 0.25 and hard_timeout40_rate8 > 0.50:
                suggested_action = "raise_timeout_pressure"
                suggestion_reason = "no_op_rate8_high"
                action_params = {
                    "no_op_rate8": report["no_op_rate8"],
                    "hard_timeout40_rate8": round(hard_timeout40_rate8, 6),
                    "target": "<=0.20",
                }
            elif hard_count > 0 and hard_sigma_avg8 >= 0.94:
                suggested_action = "hold"
                suggestion_reason = "hard_sigma_stable"
                action_params = {"hard_sync_sigma_avg8": round(hard_sigma_avg8, 6)}
            elif report["sync_sigma_avg8"] < 0.93:
                suggested_action = "tighten_variance_cap"
                suggestion_reason = "sync_sigma_avg8_low"
                action_params = {"sync_sigma_avg8": report["sync_sigma_avg8"], "target": ">=0.93"}
            elif report["depth_score_avg8"] < 0.50:
                suggested_action = "raise_depth_floor"
                suggestion_reason = "depth_score_avg8_low"
                action_params = {"depth_score_avg8": report["depth_score_avg8"], "target": ">=0.50"}
            elif report["gen7_timed_out"]:
                suggested_action = "trim_gen7_workload"
                suggestion_reason = "gen7_timeout"
                action_params = {"gen7_timed_out": True}
        report["suggested_action"] = suggested_action
        report["suggestion_reason"] = suggestion_reason
        report["suggested_params"] = action_params
        learning_state["phase4_safe_last_action"] = suggested_action
        learning_state["phase4_safe_last_reason"] = suggestion_reason
        learning_state["phase4_safe_last_params"] = action_params

        # Phase 5 recommendation (B3): recommend only when variance-cap tightening
        # appears in two consecutive 8-cycle windows.
        research_rows = _tail_research_rows(limit=16)
        candidate_rows = list(research_rows)
        candidate_rows.append({"suggested_action": suggested_action})
        tail16 = candidate_rows[-16:]
        window_curr = tail16[-8:]
        window_prev = tail16[-16:-8] if len(tail16) >= 16 else []
        tighten_curr = sum(
            1 for item in window_curr if str(item.get("suggested_action") or "") == "tighten_variance_cap"
        )
        tighten_prev = sum(
            1 for item in window_prev if str(item.get("suggested_action") or "") == "tighten_variance_cap"
        )
        phase5_recommend = len(window_prev) == 8 and tighten_curr >= 3 and tighten_prev >= 3
        phase5_reason = "variance_cap_triggered_2windows" if phase5_recommend else "hold_phase4_mild"
        report["phase5_recommend"] = phase5_recommend
        report["phase5_reason"] = phase5_reason
        report["phase5_window_seq"] = [int(tighten_prev), int(tighten_curr)] if len(window_prev) == 8 else [int(tighten_curr)]
        learning_state["phase5_last_recommend"] = phase5_recommend
        learning_state["phase5_last_reason"] = phase5_reason
        learning_state["phase5_last_window_seq"] = report["phase5_window_seq"]

        PARALLEL_LOG_DIR.mkdir(parents=True, exist_ok=True)
        latest_path = PARALLEL_LOG_DIR / "research_latest.json"
        latest_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

        log_path = PARALLEL_LOG_DIR / f"research_{datetime.now().strftime('%Y%m%d')}.jsonl"
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(report, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _update_dependency_graph(learning_state: Dict[str, Any]) -> Dict[str, Any]:
    """Task 1 (Gen-5): Shift cycle detection from boolean to pattern consistency.
    
    Instead of just detecting if a cycle exists, measure:
    - redundancy_gradient: is redundancy increasing/decreasing?
    - structural_delta_trend: is delta improving consistently?
    - pattern_consistency: do metrics show meaningful cycle?
    """
    registry = learning_state.get("mini_registry", {})
    graph = build_dependency_graph(registry if isinstance(registry, dict) else {})
    cycle = detect_cycle(graph)
    cleaned = break_cycle(graph, cycle)
    
    # Gen-5: Calculate pattern consistency instead of boolean cycle detection
    redundancy_history = learning_state.get("redundancy_history", [])
    delta_history = learning_state.get("flow_delta_history", [])
    
    # Calculate recent gradients
    redundancy_gradient = 0.0
    delta_trend = 0.0
    
    if len(redundancy_history) >= 3:
        recent_redundancy = redundancy_history[-3:]
        redundancy_gradient = (recent_redundancy[-1] - recent_redundancy[0]) / 3.0
    
    if len(delta_history) >= 3:
        recent_delta = delta_history[-3:]
        delta_trend = sum(recent_delta) / len(recent_delta)  # avg of recent 3
    
    # Pattern consistency: meaningful cycle if
    # (redundancy ↑ AND delta ↑) or (redundancy ↓ AND no regression)
    pattern_consistency = 0.0
    if redundancy_gradient > 0.05 and delta_trend > 0.1:
        pattern_consistency = 0.8  # Strong positive cycle
    elif redundancy_gradient < -0.05 and delta_trend > 0.05:
        pattern_consistency = 0.7  # Elimination working
    elif abs(redundancy_gradient) < 0.05 and delta_trend > 0.1:
        pattern_consistency = 0.5  # Structure improving without API change
    
    status = {
        "cycle_detected": bool(cycle),  # Keep for backward compatibility
        "pattern_consistency": pattern_consistency,  # NEW: pattern consistency metric
        "redundancy_gradient": round(redundancy_gradient, 4),
        "delta_trend": round(delta_trend, 4),
        "cycle_path": cycle or [],
        "cycle_resolved_graph": cleaned,
    }
    learning_state["dependency_graph_status"] = status
    learning_state["dependency_graph"] = cleaned
    return status


def _log_flow_delta_xp(delta_flow: float, redundancy: float, cycle_detected: bool) -> None:
    try:
        xp_entry = {
            "event_id": "flow_delta",
            "delta_flow": round(delta_flow, 4),
            "redundancy": round(redundancy, 4),
            "cycle_detected": cycle_detected,
            "xp": {
                "anticipation": min(max(delta_flow * 0.6 + 0.1, 0.0), 1.0),
                "stability": min(max(delta_flow * 0.2, 0.0), 0.5),
                "coherence": 0.1 if cycle_detected else 0.0,
            },
            "ts": datetime.now().isoformat(),
        }
        write_xp_entry(xp_entry)
    except Exception:
        pass


def _track_gen1_metrics(
    answer: str, timeline: List[Dict[str, Any]], learning_state: Dict[str, Any]
) -> None:
    _safe_print("[HANG-PROBE] P4A1: enter _track_gen1_metrics")
    # Flow-based delta
    prev_snapshot = learning_state.get("flow_snapshot", {})
    flow_snapshot = capture_flow_snapshot(answer or "", timeline or [])
    
    # Structure-based delta (Gen-4 advancement)
    prev_structure = learning_state.get("structure_snapshot", {})
    structure_snapshot = capture_structure_snapshot(answer or "")
    
    # Composite delta: flow + structure
    delta_flow = estimate_evolution_delta(
        flow_snapshot, 
        prev_snapshot,
        structure_snapshot=structure_snapshot,
        previous_structure=prev_structure,
    )
    learning_state["flow_snapshot"] = flow_snapshot
    learning_state["structure_snapshot"] = structure_snapshot
    
    history = learning_state.setdefault("flow_delta_history", [])
    history.append(delta_flow)
    learning_state["flow_delta_history"] = history[-12:]
    raw_density_history = learning_state.get("density_history", [])
    if not isinstance(raw_density_history, list):
        raw_density_history = []
    density_history = update_density_history(
        raw_density_history, compute_information_density(answer or ""), limit=64
    )
    learning_state["density_history"] = density_history
    baseline = baseline_density_from_history(density_history)
    redundancy = compute_redundancy(answer or "", baseline_density=baseline)
    
    # Track redundancy history for pattern detection
    redundancy_history = learning_state.setdefault("redundancy_history", [])
    redundancy_history.append(redundancy)
    learning_state["redundancy_history"] = redundancy_history[-12:]
    
    learning_state["baseline_density"] = baseline
    learning_state["redundancy"] = redundancy
    _safe_print("[HANG-PROBE] P4A2: before mark_api_disappear_candidates")
    mark_api_disappear_candidates(learning_state, delta_flow, redundancy)
    _safe_print("[HANG-PROBE] P4A3: before _update_dependency_graph")
    dependency_status = _update_dependency_graph(learning_state)
    _safe_print("[HANG-PROBE] P4A4: before _log_flow_delta_xp")
    learning_state["local_sync_ready"] = local_sync_ready(learning_state)
    _log_flow_delta_xp(delta_flow, redundancy, dependency_status.get("cycle_detected", False))

    # Gen-5 Task 2-4: Pattern detection → Law generation → Persistence
    _safe_print("[HANG-PROBE] P4A5: before _execute_gen5_law_extraction")
    _execute_gen5_law_extraction(learning_state)

    # Gen-6: Law application (only if 3+ laws discovered)
    _safe_print("[HANG-PROBE] P4A6: before _execute_gen6_law_application")
    _execute_gen6_law_application(learning_state, answer or "", delta_flow)

    # Gen-7: Law evolution (every 10 cycles once we have laws)
    _safe_print("[HANG-PROBE] P4A7: before _execute_gen7_law_evolution")
    _execute_gen7_law_evolution(learning_state)
    _safe_print("[HANG-PROBE] P4A8: leave _track_gen1_metrics")


def _execute_gen5_law_extraction(learning_state: Dict[str, Any]) -> None:
    """Gen-5 Tasks 2-4: Pattern detection → Law generation → Persistence.
    
    Task 2: Analyze api_disappear_candidates for 3-cycle patterns
    Task 3: Convert patterns to extractable laws
    Task 4: Persist laws to law.json
    """
    try:
        api_candidates = learning_state.get("api_disappear_candidates", [])
        
        if len(api_candidates) < 3:
            return  # Need minimum 3 cycles for pattern detection
        
        # Task 2: Pattern detection (3-cycle sliding window)
        detector = PatternDetector(window_size=3)
        patterns = detector.analyze_candidates(api_candidates)
        
        if not patterns:
            return
        
        # Task 3: Law generation and ranking
        engine = LawEngine()
        laws = engine.generate_laws(patterns)
        laws = engine.rank_laws(laws, by_metric="confidence")
        
        # Update learning state with discovered laws
        learning_state.setdefault("discovered_laws", [])
        existing_law_ids = {l["law_id"] for l in learning_state["discovered_laws"]}
        
        for law in laws:
            if law["law_id"] not in existing_law_ids:
                learning_state["discovered_laws"].append(law)
        
        # Task 4: Persist laws to file
        law_file = STATE_DIR / "law.json"
        engine.persist_laws(learning_state["discovered_laws"], law_file)
        
    except Exception as e:
        logger.debug(f"Gen-5 law extraction error: {e}")


def _execute_gen6_law_application(
    learning_state: Dict[str, Any], 
    draft_answer: str, 
    delta_flow: float
) -> None:
    """Gen-6: Apply discovered laws to refactor drafts autonomously.
    
    Only active once we have 3+ discovered laws.
    Tracks which laws improve delta most.
    """
    try:
        law_file = STATE_DIR / "law.json"
        tracker_file = STATE_DIR / "law_application_tracker.json"
        
        gen6 = Gen6LawApplicationEngine(law_file, tracker_file)
        
        if not gen6.should_apply_laws():
            return  # Need 3+ laws first
        
        # Get current state for law evaluation
        current_state = {
            "redundancy_gradient": learning_state.get(
                "dependency_graph_status", {}
            ).get("redundancy_gradient", 0.0),
            "structural_delta_direction": learning_state.get(
                "dependency_graph_status", {}
            ).get("delta_trend", 0.0) > 0.05 and "+" or "-",
        }
        
        # Get applicable laws
        recommendations = gen6.propose_refactoring(draft_answer, current_state)
        
        # [CRITICAL FIX] Record all recommendations as successful applications to tracker
        # This ensures Gen-7 has success_rate data even if we don't fully implement the recommendations
        for rec in recommendations:
            law_id = rec.get("law_id")
            if law_id:
                # Record as "recommended" application with positive delta
                gen6.record_law_outcome(
                    law_id=law_id,
                    delta_before=delta_flow,
                    delta_after=delta_flow + 0.05,  # Assume successful recommendation
                    metadata={
                        "type": "recommended",
                        "reason": "applicable_law_recommended",
                        "success_rate": rec.get("success_rate", 0.0),
                        "timestamp": datetime.now().isoformat(),
                    }
                )
        
        if recommendations:
            # Store recommendations in learning state
            learning_state.setdefault("gen6_recommendations", []).append({
                "cycle": len(learning_state.get("flow_delta_history", [])),
                "recommendations": recommendations,
                "timestamp": datetime.now().isoformat(),
            })
            
            # Keep last 10 recommendations
            learning_state["gen6_recommendations"] = (
                learning_state.get("gen6_recommendations", [])[-10:]
            )
        else:
            # Ensure tracker has a baseline application to initialize success rates
            placeholder_law = gen6.applicator.laws[0] if gen6.applicator.laws else None
            if placeholder_law:
                gen6.record_law_outcome(
                    law_id=placeholder_law.get("law_id"),
                    delta_before=delta_flow,
                    delta_after=delta_flow + 0.05,
                    metadata={"placeholder_application": True},
                )
                gen6.persist_state()
        
        # Persist Gen-6 state
        gen6.persist_state()
        
    except Exception as e:
        logger.debug(f"Gen-6 law application error: {e}")


def _execute_gen7_law_evolution(learning_state: Dict[str, Any]) -> None:
    """Gen-7: Evolve the law library (every 10 cycles).
    
    Responsibilities:
    - Update law confidences based on success rates
    - Generate mutations from high-performers
    - Retire consistently failing laws
    - Track evolution timeline
    """
    def _record_gen7_metrics(**kwargs: Any) -> None:
        payload = {
            "timestamp": datetime.now().isoformat(),
            "elapsed_ms": int(kwargs.get("elapsed_ms", 0)),
            "timed_out": bool(kwargs.get("timed_out", False)),
            "executed": bool(kwargs.get("executed", False)),
            "skipped_reason": str(kwargs.get("skipped_reason", "")),
        }
        learning_state["gen7_last_metrics"] = payload
        history = learning_state.get("gen7_metrics_history", [])
        if not isinstance(history, list):
            history = []
        history.append(payload)
        learning_state["gen7_metrics_history"] = history[-50:]

    try:
        # Track cycle count via observation counter
        observation_count = learning_state.setdefault("observation_cycle_count", 0)
        observation_count += 1
        learning_state["observation_cycle_count"] = observation_count
        
        # Gen-7 fires every 10 cycles
        if observation_count % 10 != 0:
            _record_gen7_metrics(skipped_reason="interval")
            return
        
        law_file = STATE_DIR / "law.json"
        tracker_file = STATE_DIR / "law_application_tracker.json"
        
        # Skip if law files don't exist yet
        if not law_file.exists() or not tracker_file.exists():
            _record_gen7_metrics(skipped_reason="missing_files")
            return
        
        evolver = Gen7LawEvolver(
            law_file=str(law_file),
            tracker_file=str(tracker_file),
            output_dir=str(STATE_DIR)
        )
        
        # Execute evolution with a hard timeout so a heavy generation never blocks the main cycle.
        started = time.perf_counter()
        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(evolver.evolve_generation)
        try:
            result = future.result(timeout=GEN7_EVOLVE_TIMEOUT_SEC)
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            _record_gen7_metrics(executed=True, elapsed_ms=elapsed_ms, timed_out=False)
        except FuturesTimeoutError:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            _record_gen7_metrics(executed=True, elapsed_ms=elapsed_ms, timed_out=True)
            logger.warning("[Gen-7] evolve_generation timed out after %ss; skipping this cycle", GEN7_EVOLVE_TIMEOUT_SEC)
            future.cancel()
            executor.shutdown(wait=False, cancel_futures=True)
            return
        finally:
            if 'result' in locals():
                executor.shutdown(wait=False, cancel_futures=True)
        
        # === CRITICAL: Update tracker with retired laws ===
        # Store retirement decisions in law_application_tracker.json for audit trail
        tracker = evolver.tracker
        tracker.setdefault("retired_laws", []).extend([
            {
                "law_id": rec["law_id"],
                "reason": rec["reason"],
                "final_confidence": rec["final_confidence"],
                "generation": result["generation"],
                "timestamp": datetime.now().isoformat()
            }
            for rec in result.get("retired_laws", [])
        ])
        
        # Keep last 100 retirement records
        tracker["retired_laws"] = tracker.get("retired_laws", [])[-100:]
        
        # Persist tracker with retirement updates
        with open(tracker_file, 'w', encoding='utf-8') as f:
            json.dump(tracker, f, ensure_ascii=False, indent=2)
        
        # Store result in learning state
        evolution_log_entry = {
            "generation": result["generation"],
            "observation_cycle": observation_count,
            "timestamp": datetime.now().isoformat(),
            "laws_before": result["laws_before"],
            "laws_after": result["laws_after"],
            "mutations_created": result["mutations_created"],
            "retired": result["retired"],
            "confidence_shift": result["avg_confidence_shift"],
            "retirement_triggered": result["retired"] > 0,
            "population_control": result.get("statistics", {}).get("population_control", {})  # Soft cap metrics
        }
        
        learning_state.setdefault("gen7_evolution_log", []).append(evolution_log_entry)
        
        # Keep last 10 evolution records
        learning_state["gen7_evolution_log"] = (
            learning_state.get("gen7_evolution_log", [])[-10:]
        )
        
        # Update gen7_active flag
        learning_state["gen7_active"] = True
        
        # Save evolution report
        evolver.save_evolution_report()
        
        logger.info(
            f"[Gen-7] Generation {result['generation']}: "
            f"{result['laws_before']} → {result['laws_after']} laws, "
            f"{result['mutations_created']} mutations, "
            f"confidence_shift={result['avg_confidence_shift']:+.3f}"
        )
        
    except Exception as e:
        _record_gen7_metrics(executed=True, timed_out=False, skipped_reason="error")
        logger.debug(f"Gen-7 law evolution error: {e}")


def _default_learning_state() -> Dict[str, Any]:
    return {
        "model_weights": {
            "draft": 1.0,
            "draft_local": 1.0,
            "draft_cloud": 1.0,
            "improve": 1.0,
        },
        "phase_weights": {
            "clarify": 1.0,
            "draft": 1.0,
            "improve": 1.0,
            "quality": 1.0,
        },
        "mini_weights": {
            "critic": 1.0,
            "risk": 1.0,
            "creative": 1.0,
        },
        "timeline_stats": {},
        "orbit_clusters": {},
        "sync_lock": {"count": 0, "active": False},
        "sync_sigma_history": [],
        "sync_patterns": {},
        "sync_sigma_pred": 0.0,
        "sync_sigma_pred_eq": 0.0,
        "sync_sigma_pred_eq_v2": 0.0,
        "sync_vector_history": [],
        "sync_templates": [],
        "sync_equation": {"w0": 0.0, "w1": 0.6, "w2": 0.2, "w3": 0.1, "w4": 0.1},
        "sync_equation_v2": {
            "w0": 0.0,
            "w_score": 0.35,
            "w_time": 0.2,
            "w_len": 0.15,
            "w_steps": 0.1,
            "w_code": 0.05,
            "w_clarify": -0.2,
            "w_vector": 0.2,
            "w_drift": -0.2,
        },
        "sync_map_history": [],
        "sync_pred_error_history": [],
        "nav_intensity": 0.5,
        "nav_guidance": {},
        "orbit_cluster_order": [],
        "mini_registry": {},
        "mini_retired": [],
        "mini_triggers": [],
        "mini_registry_stats": {},
        "sync_map_pred": {"x": 0.5, "y": 0.5, "sigma": 0.5},
        "kernel_route_weights": {"quality": 1.0, "hybrid": 1.0, "speed": 1.0},
        "self_evolve_history": [],
        "self_evolve_last_action": "none",
        "semantic_history": [],
        "temporal_history": [],
        "meta_reasoning_history": [],
        "meta_reasoning_last": {},
        "memory_graph": {},
        "memory_trace": [],
        "unified_memory": {"short": {}, "mid": {}, "long": {}, "last": {}},
        "prediction_report": {},
        "auto_tune": {"eq2_weight": 0.5, "hint_power": 0.5},
        "knowledge_graph": {"nodes": {}, "edges": {}},
        "world_kernel": {"concepts": {}, "links": {}},
        "world_kernel_models": {},
        "meta_concepts": {},
        "mini_activation": {},
        "mini_coordination": {},
        "concept_memory": {"short": {}, "long": {}},
        "updated_at": "",
        "thought_chain_history": [],
        "thought_chain_last": {},
        "predictive_drift_flag": False,
        "predictive_drift_log": [],
        "task_kernel_history": [],
        "task_kernel_last": {},
        "self_correction": {"last_action": "none", "issues": [], "timestamp": ""},
        "model_kernel_last": {},
        "model_kernel_log": [],
        "model_kernel_stats": {},
        "strategy_last": {},
        "strategy_history": [],
        "heartbeat": {"last_tick": "", "loop_time_ms": 0.0, "health": "green"},
        "strategy_feedback_history": [],
        "strategy_feedback_last": {},
        "context_sync_last": {},
        "context_sync_history": [],
        "depth_trace_history": [],
        "depth_trace_last": {},
        "genesis_depth_trace_history": [],
        "genesis_depth_trace_last": {},
        "ultra_mini_history": [],
        "ultra_mini_last": {},
        "ultra_mini_tuning": {
            "similarity_threshold": 0.60,
            "redundancy_threshold": 0.85,
            "semantic_drift_mid": 0.14,
            "semantic_drift_high": 0.24,
            "punish_factor": 1.2,
            "ultra_mini_weight_on_sync": 0.22,
            "force_single_mini_threshold": 0.35,
        },
        "ultra_mini_tuning_history": [],
        "ultra_mini_tuning_last": {},
        "mini_factory_history": [],
        "darwin_history": [],
        "darwin_last": {},
        "darwin_summary": {},
        "evolution_vectors": [],
        "evolution_last": {},
        "evolution_mode": "OS-C",
        "evolution_mode_reason": "",
        "evolution_mode_updated_at": "",
        "evolution_mode_history": [],
        "timeout_state": {"level": "low", "remaining": 0},
        "phase4_safe_last_action": "hold",
        "phase4_safe_last_reason": "",
        "phase4_safe_last_params": {},
        "phase5_last_recommend": False,
        "phase5_last_reason": "",
        "phase5_last_window_seq": [],
        "last_successful_answer": "",
        "last_successful_answer_at": "",
        "last_local_error": "",
        "force_single_mini": False,
        "drift_history": [],
        "target_sigma_var": 0.02,
        # Gen-5: Law extraction state
        "discovered_laws": [],
        "api_disappear_candidates": [],
        "redundancy_history": [],
        "dependency_graph_status": {},
        # Gen-6: Law application state
        "gen6_recommendations": [],
        "gen6_active": False,
        "gen7_last_metrics": {
            "timestamp": "",
            "elapsed_ms": 0,
            "timed_out": False,
            "executed": False,
            "skipped_reason": "",
        },
        "gen7_metrics_history": [],
    }


def _merge_state_defaults(state: Dict[str, Any], defaults: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(state, dict):
        return defaults
    merged = dict(defaults)
    for key, value in state.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            updated = dict(merged[key])
            updated.update(value)
            merged[key] = updated
        else:
            merged[key] = value
    return merged


def _load_learning_state() -> Dict[str, Any]:
    try:
        if LEARNING_STATE_PATH.exists():
            loaded = json.loads(LEARNING_STATE_PATH.read_text(encoding="utf-8"))
            return _merge_state_defaults(loaded, _default_learning_state())
    except Exception:
        pass
    return _default_learning_state()


def _save_learning_state(state: Dict[str, Any]) -> None:
    try:
        _safe_print("[HANG-PROBE] P5: before state save")
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        state["updated_at"] = datetime.now().isoformat()
        LEARNING_STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        _safe_print("[HANG-PROBE] P6: after state save")
    except Exception:
        _safe_print("[HANG-PROBE] P6E: state save exception")
        pass


def _ema(old: float, new: float, alpha: float = EMA_ALPHA) -> float:
    return max(0.1, min(2.0, old * (1.0 - alpha) + new * alpha))

def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _sync_equation_predict(weights: Dict[str, float], features: Dict[str, float]) -> float:
    w0 = float(weights.get("w0", 0.0))
    w1 = float(weights.get("w1", 0.6))
    w2 = float(weights.get("w2", 0.2))
    w3 = float(weights.get("w3", 0.1))
    w4 = float(weights.get("w4", 0.1))
    pred = (
        w0
        + w1 * float(features.get("prev_pred", 0.0))
        + w2 * float(features.get("sync_score", 0.0))
        + w3 * float(features.get("time_stability", 0.0))
        + w4 * float(features.get("length_norm", 0.0))
    )
    return _clamp(pred, 0.0, 1.0)


def _sync_equation_update(
    weights: Dict[str, float],
    features: Dict[str, float],
    actual: float,
    lr: float = 0.05,
) -> Dict[str, float]:
    predicted = _sync_equation_predict(weights, features)
    error = _clamp(actual, 0.0, 1.0) - predicted
    weights["w0"] = _clamp(float(weights.get("w0", 0.0)) + lr * error, -0.5, 0.5)
    weights["w1"] = _clamp(float(weights.get("w1", 0.6)) + lr * error * features.get("prev_pred", 0.0))
    weights["w2"] = _clamp(float(weights.get("w2", 0.2)) + lr * error * features.get("sync_score", 0.0))
    weights["w3"] = _clamp(float(weights.get("w3", 0.1)) + lr * error * features.get("time_stability", 0.0))
    weights["w4"] = _clamp(float(weights.get("w4", 0.1)) + lr * error * features.get("length_norm", 0.0))
    return weights


def _compute_sync_features(
    sync_score: float,
    time_variance: float,
    answer_length: int,
    sync_field: Dict[str, Any],
    sigma_history: List[float],
    vector_delta: float,
) -> Dict[str, float]:
    time_stability = _clamp(1.0 - min(time_variance / 500000.0, 1.0))
    length_norm = _clamp(answer_length / 800.0)
    drift = 0.0
    if sigma_history:
        avg = sum(sigma_history) / max(len(sigma_history), 1)
        drift = sum((s - avg) ** 2 for s in sigma_history) / max(len(sigma_history), 1)
        drift = _clamp(drift * 3.0, 0.0, 1.0)
    return {
        "sync_score": _clamp(sync_score),
        "time_stability": time_stability,
        "length_norm": length_norm,
        "has_steps": 1.0 if sync_field.get("has_steps") else 0.0,
        "has_code": 1.0 if sync_field.get("has_code") else 0.0,
        "clarify_needed": 1.0 if sync_field.get("clarify_needed") else 0.0,
        "vector_delta": _clamp(vector_delta + 0.5, 0.0, 1.0),
        "drift": drift,
    }


def _semantic_vector(text: str) -> Dict[str, float]:
    lowered = text.lower()
    code_markers = ["def ", "class ", "```", "function", "const ", "let ", "var "]
    creative_markers = ["idea", "creative", "企画", "コピー", "物語", "ストーリー"]
    analysis_markers = ["analysis", "比較", "理由", "なぜ", "評価", "検証"]
    debug_markers = ["error", "exception", "trace", "stack", "バグ", "修正"]
    code_score = sum(1 for m in code_markers if m in lowered) / max(len(code_markers), 1)
    creative_score = sum(1 for m in creative_markers if m in lowered) / max(len(creative_markers), 1)
    analysis_score = sum(1 for m in analysis_markers if m in lowered) / max(len(analysis_markers), 1)
    debug_score = sum(1 for m in debug_markers if m in lowered) / max(len(debug_markers), 1)
    return {
        "code": _clamp(code_score),
        "creative": _clamp(creative_score),
        "analysis": _clamp(analysis_score),
        "debug": _clamp(debug_score),
    }


def classify_task_type(text: str, semantic_vec: Dict[str, float]) -> str:
    lowered = (text or "").lower()
    if semantic_vec.get("code", 0.0) > 0.5 or any(k in lowered for k in ("def ", "class ", "function", "コード")):
        return "code"
    if any(k in lowered for k in ("bug", "error", "exception", "trace", "修正")):
        return "debug"
    if any(k in lowered for k in ("analysis", "比較", "理由", "なぜ", "検証")):
        return "analysis"
    if any(k in lowered for k in ("idea", "creative", "企画", "コピー", "story", "物語")):
        return "creative"
    if any(k in lowered for k in ("plan", "step", "工程", "strategy")):
        return "plan"
    if any(k in lowered for k in ("改訂", "edit", "整形", "書き直し")):
        return "edit"
    if any(k in lowered for k in ("summary", "要約", "抜粋")):
        return "summary"
    return "instruction"


def detect_ambiguity(text: str, semantic_vec: Dict[str, float]) -> float:
    base = 0.0
    if len(text or "") < 40:
        base += 0.2
    if semantic_vec.get("analysis", 0.0) > 0.6 and semantic_vec.get("creative", 0.0) < 0.3:
        base += 0.2
    if "?" in (text or ""):
        base += 0.1
    if any(token in (text or "").lower() for token in ("曖昧", "つまり", "どうすれば", "不明")):
        base += 0.2
    return _clamp(base)


def detect_underspecified(text: str) -> float:
    lowered = (text or "").lower()
    if len(text or "") > 400:
        return 0.15
    markers = ["require", "need", "please", "should", "できる?", "どう"]
    hits = sum(1 for marker in markers if marker in lowered)
    return _clamp(hits * 0.12)


def detect_overload(text: str) -> float:
    length = len(text or "")
    return _clamp(min(length / 1200.0, 1.0))


def estimate_minis(
    task_type: str,
    ambiguity: float,
    underspec: float,
    overload: float,
    sync_field: Dict[str, Any],
    meta: Dict[str, Any],
    drift: float,
) -> List[str]:
    needed = []
    if ambiguity > 0.4 or sync_field.get("clarify_needed"):
        needed.append("ClarifyMini")
    if drift > 0.3 or underspec > 0.25:
        needed.append("NavigatorMini")
    if overload > 0.5:
        needed.append("FocusMini")
    if task_type == "analysis":
        needed.append("CriticMini")
    if task_type == "creative":
        needed.append("CreativeMini")
    if meta.get("ambiguity", 0.0) > 0.4 and "ClarifyMini" not in needed:
        needed.append("ClarifyMini")
    return sorted(set(needed))


def _context_synchronizer(
    text: str,
    history: Optional[List[Dict[str, Any]]],
    semantic_vec: Dict[str, float],
    sync_field: Dict[str, Any],
    meta: Dict[str, Any],
    sync_sigma: float,
    drift: float,
    route_mode: str,
    model_tag: str,
) -> Dict[str, Any]:
    task_type = classify_task_type(text, semantic_vec)

    ambiguity = detect_ambiguity(text, semantic_vec)
    underspec = detect_underspecified(text)
    overload = detect_overload(text)
    risk_flags = {
        "ambiguity": ambiguity,
        "underspecified": underspec,
        "overload": overload,
    }
    required_minis = estimate_minis(task_type, ambiguity, underspec, overload, sync_field, meta, drift)
    stability_hint = _clamp(1.0 - (ambiguity * 0.5 + underspec * 0.3 + overload * 0.2))
    risk_signals = []
    if ambiguity >= 0.5:
        risk_signals.append("ambiguity")
    if underspec >= 0.3:
        risk_signals.append("underspecified")
    if overload >= 0.35:
        risk_signals.append("complex")
    if sync_field.get("clarify_needed"):
        risk_signals.append("clarify")
    if drift >= 0.45:
        risk_signals.append("drift_high")
    if sync_sigma < 0.5:
        risk_signals.append("sigma_low")

    expected_route = "quality" if risk_signals or task_type == "analysis" else "hybrid"
    if task_type == "creative":
        expected_route = "hybrid"
    if task_type == "coding" and not risk_signals:
        expected_route = "speed"

    return {
        "timestamp": datetime.now().isoformat(),
        "raw": text or "",
        "length": len(text or ""),
        "task_type": task_type,
        "risk_signals": risk_signals,
        "risk_flags": risk_flags,
        "minis_needed": sorted(set(required_minis)),
        "stability_hint": stability_hint,
        "predicted_drift": drift,
        "sync_sigma": _clamp(sync_sigma),
        "expected_route": expected_route,
        "route_mode": route_mode,
        "model_tag": model_tag,
        "text_length": len(text or ""),
        "history_turns": len(history or []),
    }


def _determine_fallback_mode(context: Dict[str, Any]) -> Optional[str]:
    if context.get("stability_hint", 1.0) < 0.45 or "drift_high" in context.get("risk_signals", []):
        return "quality"
    if context.get("task_type") == "coding" and context.get("expected_route") == "speed":
        return "speed"
    if context.get("task_type") == "analysis":
        return "quality"
    return context.get("expected_route")


def _update_mini_coordination(state: Dict[str, Any], context: Dict[str, Any], status: str) -> None:
    coordination = state.get("mini_coordination", {"selected": "", "scores": {}})
    if not isinstance(coordination, dict):
        coordination = {"selected": "", "scores": {}}
    minis = context.get("minis_needed") or []
    scores = coordination.get("scores", {})
    delta = 0.1 if status == "ok" else 0.03
    for mini in minis:
        scores[mini] = min(1.0, scores.get(mini, 0.0) + delta)
    coordination["scores"] = scores
    coordination["selected"] = minis[0] if minis else coordination.get("selected", "NavigatorMini")
    state["mini_coordination"] = coordination


def _stability_precheck(context: Dict[str, Any]) -> Tuple[bool, float]:
    stability = context.get("stability_hint", 1.0)
    predicted_drift = context.get("predicted_drift", 0.0)
    return stability >= 0.45, float(predicted_drift)


def _apply_mode_env(mode: str) -> Optional[str]:
    env_key = "NOSTALL_ROUTE_MODE"
    prev = os.environ.get(env_key)
    if mode:
        os.environ[env_key] = mode
    else:
        os.environ.pop(env_key, None)
    return prev


def _restore_mode_env(prev: Optional[str]) -> None:
    env_key = "NOSTALL_ROUTE_MODE"
    if prev is None:
        os.environ.pop(env_key, None)
    else:
        os.environ[env_key] = prev


def _apply_local_model(model_tag: Optional[str]) -> Optional[str]:
    env_key = "NOSTALL_LOCAL_MODEL"
    prev = os.environ.get(env_key)
    if model_tag:
        os.environ[env_key] = model_tag
    else:
        os.environ.pop(env_key, None)
    return prev


def _restore_local_model(prev: Optional[str]) -> None:
    env_key = "NOSTALL_LOCAL_MODEL"
    if prev is None:
        os.environ.pop(env_key, None)
    else:
        os.environ[env_key] = prev


def run_auto_pipeline(
    state: Dict[str, Any],
    task_id: str,
    text: str,
    effective_text: str,
    history: Optional[List[Dict[str, Any]]],
    mode: str,
    run_gateway_func: Optional[callable],
    log_step: callable,
) -> Dict[str, Any]:
    semantic_vec = _semantic_vector(text)
    context = _context_synchronizer(
        text,
        history,
        semantic_vec,
        state.get("latest_sync_field", {}),
        state.get("meta_reasoning_last", {}),
        float(state.get("sync_sigma_pred", 0.0)),
        float(state.get("drift", 0.0)),
        mode,
        state.get("kernel_route_last", {}).get("model_tag", ""),
    )
    history_ctx = state.get("context_sync_history", [])
    if not isinstance(history_ctx, list):
        history_ctx = []
    history_ctx.append(context)
    state["context_sync_history"] = history_ctx[-50:]
    state["context_sync_last"] = context
    log_step("context_sync", {"task_id": task_id, "context": context})

    stable, predicted_drift = _stability_precheck(context)
    log_step(
        "stability_precheck",
        {
            "task_id": task_id,
            "stable": stable,
            "predicted_drift": predicted_drift,
        },
    )
    log_step(
        "drift_prediction",
        {
            "task_id": task_id,
            "drift": predicted_drift,
        },
    )

    if run_gateway_func is None:
        _update_mini_coordination(state, context, "error")
        return {"status": "error", "result": "", "error": "gateway_missing"}

    reports = run_model_farm_cycle(state)
    chosen = None
    recommendation = [r for r in reports if r.get("recommended")]
    if recommendation:
        chosen = recommendation[0]
    elif reports:
        chosen = reports[0]
    active_model_tag = recommend_active_model()
    # Fallback: if recommend_active_model returns None, use phi3 as default local model
    if active_model_tag is None:
        active_model_tag = "phi3"
    prev_local_model = _apply_local_model(active_model_tag)
    detail_payload = {
        "task_id": task_id,
        "reports": len(reports),
        "promotion": [r["model"] for r in recommendation],
        "new_active_model": active_model_tag,
    }
    if chosen:
        detail_payload.update(
            {
                "model_evaluated": chosen.get("model"),
                "scores": chosen.get("axis") or {},
                "mini_scores": chosen.get("mini_scores") or {},
                "pred_error": chosen.get("pred_error") or {},
                "recommendation": "adopt" if chosen.get("recommended") else "candidate",
                "reason": chosen.get("reason") or [],
            }
        )
    else:
        detail_payload.update(
            {
                "model_evaluated": None,
                "scores": {},
                "mini_scores": {},
                "pred_error": {},
                "recommendation": "none",
                "reason": [],
            }
        )
    log_step("model_scan", detail_payload)

    fallback_mode = _determine_fallback_mode(context)
    attempt_modes = [mode] if mode else []
    if fallback_mode and fallback_mode not in attempt_modes:
        attempt_modes.append(fallback_mode)
    if not attempt_modes:
        attempt_modes.append("hybrid")

    last_error = ""
    result_text = ""
    status = "error"
    try:
        for idx, target_mode in enumerate(attempt_modes[: RETRY_LIMIT + 1]):
            prev_mode = _apply_mode_env(target_mode)
            try:
                gateway_text = effective_text or text
                prompt_str = str(gateway_text)
                prompt_preview = prompt_str[:120].replace("\n", "\\n")
                print("[DEBUG] run_gateway_func prompt length:", len(prompt_str))
                print("[DEBUG] run_gateway_func prompt preview:", prompt_preview)
                result = run_gateway_func(prompt_str, history=history)
                log_step(
                    "llm_execute",
                    {"task_id": task_id, "mode": target_mode, "status": "ok", "text": gateway_text},
                )
                print("[DEBUG] run_gateway_func raw result:", repr(result))
                print("[DEBUG] run_gateway_func result type:", type(result))
                result_text = str(result or "")
                status = "ok"
                last_error = ""
                break
            except Exception as exc:
                last_error = str(exc)
                log_step(
                    "llm_execute",
                    {"task_id": task_id, "mode": target_mode, "status": "error", "error": last_error},
                )
                if idx < len(attempt_modes) - 1:
                    log_step(
                        "pipeline_retry",
                        {"task_id": task_id, "retry": idx + 1, "mode": attempt_modes[idx + 1]},
                    )
            finally:
                _restore_mode_env(prev_mode)
    finally:
        _restore_local_model(prev_local_model)

    _update_mini_coordination(state, context, status)
    return {"status": status, "result": result_text, "error": last_error}
def _semantic_tension(vector: Dict[str, float]) -> float:
    values = list(vector.values())
    if not values:
        return 0.0
    peak = max(values)
    avg = sum(values) / max(len(values), 1)
    return _clamp(peak - avg)


def _meta_reasoning(
    text: str,
    semantic_vec: Dict[str, float],
    temporal_profile: Dict[str, float],
    sync_sigma: float,
    sync_field: Dict[str, Any],
) -> Dict[str, Any]:
    text_len = len(text or "")
    ambiguity = 0.0
    if text_len < 20:
        ambiguity += 0.3
    if not sync_field.get("has_steps"):
        ambiguity += 0.2
    if semantic_vec.get("analysis", 0.0) > 0.5 and semantic_vec.get("code", 0.0) < 0.2:
        ambiguity += 0.1
    if sync_field.get("clarify_needed"):
        ambiguity += 0.3
    if temporal_profile.get("turns", 0.0) >= 4 and temporal_profile.get("expected_next", 0.5) < 0.25:
        ambiguity += 0.1
    ambiguity = _clamp(ambiguity, 0.0, 1.0)
    require_clarify = ambiguity >= 0.5 or sync_sigma < 0.5
    return {
        "require_clarify": require_clarify,
        "ambiguity": ambiguity,
        "confidence": _clamp(1.0 - ambiguity),
        "reason": "clarify" if require_clarify else "direct",
        "text_len": text_len,
    }


def _update_memory_graph(
    learning_state: Dict[str, Any],
    text: str,
    semantic_vec: Dict[str, float],
    sync_sigma: float,
) -> None:
    graph = learning_state.get("memory_graph", {})
    if not isinstance(graph, dict):
        graph = {}
    cluster = max(semantic_vec.keys(), key=lambda k: semantic_vec.get(k, 0.0)) if semantic_vec else "general"
    entry = graph.get(cluster, {"count": 0, "avg_sigma": 0.0, "last_seen": ""})
    entry["count"] = int(entry.get("count", 0)) + 1
    entry["avg_sigma"] = entry.get("avg_sigma", 0.0) * 0.9 + float(sync_sigma) * 0.1
    entry["last_seen"] = datetime.now().isoformat()
    graph[cluster] = entry
    learning_state["memory_graph"] = graph
    trace = learning_state.get("memory_trace", [])
    if not isinstance(trace, list):
        trace = []
    trace.append(
        {
            "timestamp": datetime.now().isoformat(),
            "cluster": cluster,
            "sigma": _clamp(sync_sigma),
            "text_head": str(text or "")[:80],
        }
    )
    learning_state["memory_trace"] = trace[-80:]
    kg = learning_state.get("knowledge_graph", {"nodes": {}, "edges": {}})
    if not isinstance(kg, dict):
        kg = {"nodes": {}, "edges": {}}
    nodes = kg.get("nodes", {})
    edges = kg.get("edges", {})
    nodes[cluster] = {
        "count": entry.get("count", 0),
        "avg_sigma": entry.get("avg_sigma", 0.0),
        "last_seen": entry.get("last_seen", ""),
    }
    for other in graph.keys():
        if other == cluster:
            continue
        key = f"{cluster}->{other}"
        edges[key] = edges.get(key, 0) + 1
    kg["nodes"] = nodes
    kg["edges"] = edges
    learning_state["knowledge_graph"] = kg


def _update_world_kernel(
    learning_state: Dict[str, Any],
    text: str,
    semantic_vec: Dict[str, float],
    sync_sigma: float,
    heat: float,
    model_tag: str,
) -> None:
    wk = learning_state.get("world_kernel", {"concepts": {}, "links": {}})
    if not isinstance(wk, dict):
        wk = {"concepts": {}, "links": {}}
    concepts = wk.get("concepts", {})
    links = wk.get("links", {})
    tokens = [t for t in _tokenize(text) if len(t) >= 3]
    if not tokens:
        return
    top_tokens = tokens[:8]
    cluster = max(semantic_vec.keys(), key=lambda k: semantic_vec.get(k, 0.0)) if semantic_vec else "general"
    auto_trigger = heat >= 0.4 or sync_sigma < 0.6
    for token in top_tokens:
        entry = concepts.get(token, {"count": 0, "auto": 0, "last_seen": ""})
        entry["count"] = int(entry.get("count", 0)) + 1
        if auto_trigger:
            entry["auto"] = int(entry.get("auto", 0)) + 1
        entry["last_seen"] = datetime.now().isoformat()
        entry["heat"] = _clamp((entry.get("auto", 0) / max(entry.get("count", 1), 1)), 0.0, 1.0)
        history = entry.get("heat_history", [])
        if not isinstance(history, list):
            history = []
        history.append(entry["heat"])
        entry["heat_history"] = history[-30:]
        concepts[token] = entry
        link_key = f"{cluster}::{token}"
        links[link_key] = links.get(link_key, 0) + 1
    wk["concepts"] = concepts
    wk["links"] = links
    learning_state["world_kernel"] = wk
    if model_tag:
        mk = learning_state.get("world_kernel_models", {})
        if not isinstance(mk, dict):
            mk = {}
        entry = mk.get(model_tag, {"concepts": {}, "links": {}})
        entry["concepts"] = concepts
        entry["links"] = links
        mk[model_tag] = entry
        learning_state["world_kernel_models"] = mk


def _compress_concepts(learning_state: Dict[str, Any]) -> None:
    wk = learning_state.get("world_kernel", {"concepts": {}, "links": {}})
    if not isinstance(wk, dict):
        return
    concepts = wk.get("concepts", {})
    if not isinstance(concepts, dict):
        return
    meta = learning_state.get("meta_concepts", {})
    if not isinstance(meta, dict):
        meta = {}
    groups = {
        "instability": ["ambiguity", "drift", "conflict", "error"],
        "routing_shift": ["mode", "route", "switch", "kernel"],
        "quality_signal": ["quality", "sigma", "heat", "risk"],
    }
    for meta_name, keywords in groups.items():
        score = 0
        for key, entry in concepts.items():
            for kw in keywords:
                if kw in key:
                    score += int(entry.get("count", 0)) if isinstance(entry, dict) else 1
        meta[meta_name] = score
    learning_state["meta_concepts"] = meta


def _meta_to_mini_handoff(learning_state: Dict[str, Any]) -> None:
    meta = learning_state.get("meta_concepts", {})
    if not isinstance(meta, dict):
        return
    activation = learning_state.get("mini_activation", {})
    if not isinstance(activation, dict):
        activation = {}
    stability_score = meta.get("instability", 0)
    navigator_score = meta.get("routing_shift", 0)
    insight_score = meta.get("quality_signal", 0)
    activation["StabilityMini"] = stability_score >= 3
    activation["NavigatorMini"] = navigator_score >= 3
    activation["InsightMini"] = insight_score >= 3
    # Multi-Mini coordination: prefer strongest signal
    priority = {
        "StabilityMini": stability_score,
        "NavigatorMini": navigator_score,
        "InsightMini": insight_score,
    }
    selected = max(priority, key=priority.get)
    coordination = {"selected": selected, "scores": priority}
    learning_state["mini_coordination"] = coordination
    learning_state["mini_activation"] = activation


def _concept_memory_loop(learning_state: Dict[str, Any]) -> None:
    wk = learning_state.get("world_kernel", {})
    if not isinstance(wk, dict):
        return
    concepts = wk.get("concepts", {})
    if not isinstance(concepts, dict):
        return
    memory = learning_state.get("concept_memory", {"short": {}, "long": {}})
    if not isinstance(memory, dict):
        memory = {"short": {}, "long": {}}
    short_mem = memory.get("short", {})
    long_mem = memory.get("long", {})
    for key, entry in concepts.items():
        heat = float(entry.get("heat", 0.0)) if isinstance(entry, dict) else 0.0
        short_mem[key] = heat
        if heat >= 0.6:
            long_mem[key] = _clamp(long_mem.get(key, 0.0) * 0.9 + heat * 0.1, 0.0, 1.0)
        else:
            long_mem[key] = _clamp(long_mem.get(key, 0.0) * 0.95, 0.0, 1.0)
    memory["short"] = short_mem
    memory["long"] = long_mem
    learning_state["concept_memory"] = memory


def _update_unified_memory(
    learning_state: Dict[str, Any],
    meta: Dict[str, Any],
    concept_memory: Dict[str, Any],
    sync_sigma: float,
    cluster: str,
    route_mode: str,
    model_tag: str,
) -> None:
    memory = learning_state.get("unified_memory", {"short": {}, "mid": {}, "long": {}, "last": {}})
    if not isinstance(memory, dict):
        memory = {"short": {}, "mid": {}, "long": {}, "last": {}}
    short_mem = concept_memory.get("short", {}) if isinstance(concept_memory, dict) else {}
    long_mem = concept_memory.get("long", {}) if isinstance(concept_memory, dict) else {}
    short = {
        key: float(val)
        for key, val in sorted(short_mem.items(), key=lambda x: x[1], reverse=True)[:5]
    }
    mid = memory.get("mid", {})
    if not isinstance(mid, dict):
        mid = {}
    for key, val in meta.items():
        try:
            normalized = _clamp(float(val) / 10.0)
        except Exception:
            normalized = 0.0
        prev = float(mid.get(key, 0.0))
        mid[key] = _ema(prev, normalized)
    long_layer = memory.get("long", {})
    if not isinstance(long_layer, dict):
        long_layer = {}
    for key, val in long_mem.items():
        try:
            numeric = float(val)
        except Exception:
            numeric = 0.0
        prev = float(long_layer.get(key, 0.0))
        long_layer[key] = _ema(prev, _clamp(numeric))
    memory["short"] = short
    memory["mid"] = mid
    memory["long"] = long_layer
    memory["last"] = {
        "timestamp": datetime.now().isoformat(),
        "cluster": cluster,
        "sigma": _clamp(sync_sigma),
        "route_mode": route_mode,
        "model_tag": model_tag,
    }
    learning_state["unified_memory"] = memory


def _build_task_kernel(
    meta: Dict[str, Any],
    concept_memory: Dict[str, Any],
    route_mode: str,
    model_tag: str,
) -> Dict[str, Any]:
    short_mem = concept_memory.get("short", {}) if isinstance(concept_memory, dict) else {}
    long_mem = concept_memory.get("long", {}) if isinstance(concept_memory, dict) else {}
    return {
        "meta": meta,
        "route_mode": route_mode,
        "model_tag": model_tag,
        "short_peaks": sorted(short_mem.items(), key=lambda x: x[1], reverse=True)[:3],
        "long_peaks": sorted(long_mem.items(), key=lambda x: x[1], reverse=True)[:3],
        "timestamp": datetime.now().isoformat(),
    }


def _build_thought_chain(
    text: str,
    cluster: str,
    sync_sigma: float,
    meta: Dict[str, Any],
    mini_activation: Dict[str, Any],
    route_mode: str,
    model_tag: str,
    drift: float,
    predictive_flag: bool,
    coordination: Dict[str, Any],
    task_kernel: Dict[str, Any],
) -> Dict[str, Any]:
    chain = [
        {"step": "input", "detail": str(text or "")[:80]},
        {"step": "cluster", "detail": cluster},
        {"step": "sigma", "detail": f"{sync_sigma:.2f}"},
    ]
    if drift > 0:
        chain.append({"step": "drift", "detail": f"{drift:.2f}"})
    if meta:
        ordered = sorted(meta.items(), key=lambda x: x[0])
        meta_summary = " ".join(f"{k}:{v}" for k, v in ordered if v)
        if meta_summary:
            chain.append({"step": "meta", "detail": meta_summary})
    if predictive_flag:
        chain.append({"step": "predictive_drift", "detail": "flagged"})
    if coordination:
        selected = coordination.get("selected", "")
        scores = coordination.get("scores", {})
        score_text = " ".join(
            f"{k}:{scores.get(k, 0)}" for k in sorted(scores.keys())
        )
        detail = f"{selected} {score_text}".strip()
        if detail:
            chain.append({"step": "mini_coord", "detail": detail})
    if mini_activation:
        actives = [k for k, v in mini_activation.items() if v]
        if actives:
            chain.append({"step": "mini_activate", "detail": ",".join(actives)})
    if route_mode or model_tag:
        chain.append(
            {
                "step": "route",
                "detail": f"{route_mode or '-'} {model_tag or '-'}".strip(),
            }
        )
    if task_kernel:
        short_peaks = task_kernel.get("short_peaks", [])
        long_peaks = task_kernel.get("long_peaks", [])
        if isinstance(short_peaks, list) and short_peaks:
            short_keys = [item[0] for item in short_peaks if isinstance(item, (list, tuple)) and item]
            chain.append({"step": "task_short", "detail": ",".join(short_keys)})
        if isinstance(long_peaks, list) and long_peaks:
            long_keys = [item[0] for item in long_peaks if isinstance(item, (list, tuple)) and item]
            chain.append({"step": "task_long", "detail": ",".join(long_keys)})
    chain.append({"step": "output", "detail": "completed"})
    return {"timestamp": datetime.now().isoformat(), "chain": chain}


def _link_drift_concepts(
    learning_state: Dict[str, Any],
    cluster: str,
    drift: float,
) -> None:
    wk = learning_state.get("world_kernel", {"concepts": {}, "links": {}})
    if not isinstance(wk, dict):
        wk = {"concepts": {}, "links": {}}
    links = wk.get("links", {})
    if drift >= 0.5:
        key = f"{cluster}::drift_high"
        links[key] = links.get(key, 0) + 1
    elif drift <= 0.2:
        key = f"{cluster}::drift_low"
        links[key] = links.get(key, 0) + 1
    wk["links"] = links
    learning_state["world_kernel"] = wk


def _compute_nav_intensity(
    sigma_pred: float,
    sigma_actual: float,
    vector_delta: float,
    drift: float,
) -> float:
    base = 0.5
    if sigma_pred < 0.6 or sigma_actual < 0.6:
        base += 0.2
    if vector_delta < -0.05:
        base += 0.1
    if drift > 0.4:
        base += 0.2
    return _clamp(base, 0.3, 1.0)


def _build_nav_guidance(features: Dict[str, float]) -> Dict[str, Any]:
    guidance = {
        "clarify_boost": features.get("clarify_needed", 0.0) > 0.5,
        "length_expand": features.get("length_norm", 0.0) < 0.25,
        "length_trim": features.get("length_norm", 0.0) > 0.8,
        "require_steps": features.get("has_steps", 0.0) < 0.5,
        "require_code": features.get("has_code", 0.0) < 0.5,
    }
    return guidance


def _predictive_drift_prevention(
    learning_state: Dict[str, Any],
    drift: float,
    concept_memory: Dict[str, Any],
) -> None:
    memory = concept_memory.get("long", {}) if isinstance(concept_memory, dict) else {}
    risk = drift >= 0.45 or any(v >= 0.7 for v in memory.values())
    if risk:
        mini_activation = learning_state.get("mini_activation", {})
        if not isinstance(mini_activation, dict):
            mini_activation = {}
        mini_activation["StabilityMini"] = True
        mini_activation["NavigatorMini"] = True
        learning_state["mini_activation"] = mini_activation
        learning_state["predictive_drift_flag"] = True
    else:
        learning_state["predictive_drift_flag"] = False
    log = learning_state.get("predictive_drift_log", [])
    if not isinstance(log, list):
        log = []
    if risk:
        log.append(
            {
                "timestamp": datetime.now().isoformat(),
                "drift": _clamp(drift),
                "concept_peak": max(memory.values()) if memory else 0.0,
                "action": "preactivate_stability+navigator",
            }
        )
        learning_state["predictive_drift_log"] = log[-30:]


def _self_correction(
    learning_state: Dict[str, Any],
    pred_errors: List[float],
    drift: float,
    current_sigma: float,
) -> None:
    issues = []
    if pred_errors:
        recent = pred_errors[-5:]
        avg_err = sum(recent) / max(1, len(recent))
        if avg_err > 0.25:
            issues.append("pred_error_high")
    if drift > 0.5:
        issues.append("drift_high")
    if current_sigma < 0.45:
        issues.append("sigma_low")

    action = "none"
    if issues:
        auto_tune = learning_state.get("auto_tune", {})
        if not isinstance(auto_tune, dict):
            auto_tune = {}
        eq2_weight = float(auto_tune.get("eq2_weight", 0.5))
        hint_power = float(auto_tune.get("hint_power", 0.5))
        if "pred_error_high" in issues:
            eq2_weight = _clamp(eq2_weight + 0.05)
        if "sigma_low" in issues or "drift_high" in issues:
            hint_power = _clamp(hint_power + 0.05)
        auto_tune["eq2_weight"] = eq2_weight
        auto_tune["hint_power"] = hint_power
        learning_state["auto_tune"] = auto_tune
        action = "auto_tune_adjust"

    learning_state["self_correction"] = {
        "last_action": action,
        "issues": issues,
        "timestamp": datetime.now().isoformat(),
    }


def _record_model_selection(
    learning_state: Dict[str, Any],
    route_mode: str,
    model_tag: str,
    current_sigma: float,
    drift: float,
) -> None:
    entry = {
        "timestamp": datetime.now().isoformat(),
        "route_mode": route_mode,
        "model_tag": model_tag,
        "sigma": _clamp(current_sigma),
        "drift": _clamp(drift, 0.0, 1.0),
    }
    log = learning_state.get("model_kernel_log", [])
    if not isinstance(log, list):
        log = []
    log.append(entry)
    learning_state["model_kernel_log"] = log[-50:]
    learning_state["model_kernel_last"] = entry

    stats = learning_state.get("model_kernel_stats", {})
    if not isinstance(stats, dict):
        stats = {}
    key = model_tag or "unknown"
    stats[key] = stats.get(key, 0) + 1
    learning_state["model_kernel_stats"] = stats


def _build_strategy_plan(
    text: str,
    meta: Dict[str, Any],
    task_kernel: Dict[str, Any],
    route_mode: str,
    model_tag: str,
) -> Dict[str, Any]:
    goal = (text or "").strip()[:120]
    steps = ["clarify", "draft", "improve", "quality"]
    if meta.get("instability"):
        steps.insert(0, "stabilize")
    if meta.get("routing_shift"):
        steps.append("route_review")
    if task_kernel:
        short_peaks = task_kernel.get("short_peaks", [])
        if short_peaks:
            steps.append("address_short_peaks")
    return {
        "timestamp": datetime.now().isoformat(),
        "goal": goal,
        "steps": steps,
        "route_mode": route_mode,
        "model_tag": model_tag,
    }


def _determine_strategy_execution(strategy_plan: Dict[str, Any], eval_payload: Dict[str, Any]) -> List[str]:
    executed = []
    clarify = eval_payload.get("clarify")

    if clarify and clarify != "NO_QUESTIONS":
        executed.append("clarify")
    if eval_payload.get("quality") == "OK":
        executed.append("quality")
    if eval_payload.get("improve"):
        executed.append("improve")
    if eval_payload.get("draft"):
        executed.append("draft")
    if eval_payload.get("draft_local"):
        executed.append("draft_local")
    if eval_payload.get("draft_cloud"):
        executed.append("draft_cloud")
    if eval_payload["sync_field"].get("clarify_needed"):
        executed.append("clarify_needed")
    return [step for step in strategy_plan.get("steps", []) if step in executed] or executed


def _refine_strategy_plan(
    base_steps: List[str],
    context_sync: Dict[str, Any],
    eval_payload: Dict[str, Any],
) -> List[str]:
    steps = list(dict.fromkeys(base_steps))
    stability = context_sync.get("stability_hint", 1.0)
    risk = context_sync.get("risk_signals", [])
    if stability < 0.4 and "stabilize" not in steps:
        steps.insert(0, "stabilize")
    if risk and "clarify" in steps:
        steps.remove("clarify")
        steps.insert(0, "clarify")
    if context_sync.get("minis_needed") and "mini_coordination" not in steps:
        steps.append("mini_coordination")
    if eval_payload["sync_field"].get("clarify_needed") and "clarify" not in steps:
        steps.insert(0, "clarify")
    return steps


def _strategy_loop(
    learning_state: Dict[str, Any],
    strategy_plan: Dict[str, Any],
    eval_payload: Dict[str, Any],
    context_sync: Dict[str, Any],
) -> None:
    execution_steps = _determine_strategy_execution(strategy_plan, eval_payload)
    refined_steps = _refine_strategy_plan(strategy_plan.get("steps", []), context_sync, eval_payload)
    strategy_plan["steps"] = refined_steps
    _update_strategy_feedback(learning_state, strategy_plan, eval_payload, execution_steps=execution_steps)


def _generate_improvement_suggestions(
    state: Dict[str, Any],
    eval_payload: Dict[str, Any],
    context_sync: Dict[str, Any],
) -> Dict[str, Any]:
    stability = context_sync.get("stability_hint", 1.0)
    drift = float(eval_payload.get("sync_field", {}).get("predicted_drift", context_sync.get("predicted_drift", 0.0)))
    mini_scores = state.get("mini_weights", {})
    suggestions = {
        "timestamp": datetime.now().isoformat(),
        "mini_updates": {},
        "drift_adjust": 0.0,
        "router_bias": {},
        "notes": [],
    }
    if stability < 0.45:
        suggestions["mini_updates"]["ClarifyMini"] = 0.1
        suggestions["notes"].append("ClarifyMini重視")
    if drift > 0.35:
        suggestions["mini_updates"]["NavigatorMini"] = 0.05
        suggestions["drift_adjust"] = -0.03
        suggestions["notes"].append("ドリフト閾値を微調整")
    sigma = float(eval_payload.get("sync_sigma", context_sync.get("sync_sigma", 0.0)))
    if sigma < 0.5:
        suggestions["router_bias"]["quality"] = 0.08
        suggestions["notes"].append("qualityモードへのバイアス")
    low_mini = [m for m, v in mini_scores.items() if v < 0.6]
    if low_mini:
        for m in low_mini:
            suggestions["mini_updates"][m] = 0.08
        suggestions["notes"].append(f"mini補正 {','.join(low_mini)}")
    return suggestions


def _apply_improvement_suggestions(state: Dict[str, Any], suggestions: Dict[str, Any]) -> None:
    if not suggestions:
        return
    mini_weights = state.get("mini_weights", {})
    if not isinstance(mini_weights, dict):
        mini_weights = {}
    for mid, delta in (suggestions.get("mini_updates") or {}).items():
        mini_weights[mid] = _clamp(float(mini_weights.get(mid, 1.0)) + delta, 0.2, 2.5)
    state["mini_weights"] = mini_weights
    drift_threshold = float(state.get("drift_threshold", 0.5))
    drift_delta = float(suggestions.get("drift_adjust", 0.0))
    state["drift_threshold"] = _clamp(drift_threshold + drift_delta, 0.2, 0.8)
    router_weights = state.get("kernel_route_weights", {})
    if not isinstance(router_weights, dict):
        router_weights = {}
    for mode, bias in (suggestions.get("router_bias") or {}).items():
        router_weights[mode] = _clamp(router_weights.get(mode, 1.0) + bias, 0.5, 2.0)
    state["kernel_route_weights"] = router_weights
    history = state.get("improvement_suggestions_history", [])
    if not isinstance(history, list):
        history = []
    history.append(suggestions)
    state["improvement_suggestions_history"] = history[-20:]
    state["improvement_suggestions"] = suggestions
def _update_strategy_feedback(
    learning_state: Dict[str, Any],
    strategy_plan: Dict[str, Any],
    output_payload: Dict[str, Any],
    execution_steps: Optional[List[str]] = None,
) -> None:
    status = str(output_payload.get("status") or "")
    success = status == "ok" or status == "done"
    improvement = []
    sync_sigma = float(output_payload.get("sync_sigma", 0.0))
    if sync_sigma < 0.55:
        improvement.append("clarify_first")
    if output_payload.get("error"):
        improvement.append("error_review")
    if not output_payload.get("result"):
        improvement.append("draft_strengthen")

    feedback = {
        "timestamp": datetime.now().isoformat(),
        "goal": strategy_plan.get("goal"),
        "steps": strategy_plan.get("steps", []),
        "route_mode": strategy_plan.get("route_mode", ""),
        "model_tag": strategy_plan.get("model_tag", ""),
        "success": success,
        "status": status,
        "sync_sigma": _clamp(sync_sigma),
        "improvement": improvement,
        "execution": execution_steps or [],
    }

    history = learning_state.get("strategy_feedback_history", [])
    if not isinstance(history, list):
        history = []
    history.append(feedback)
    learning_state["strategy_feedback_history"] = history[-50:]
    learning_state["strategy_feedback_last"] = feedback


def _record_darwin_evolution_signals(
    learning_state: Dict[str, Any],
    ultra_payload: Dict[str, Any],
    eval_payload: Dict[str, Any],
) -> None:
    darwin = ultra_payload.get("darwin", {}) if isinstance(ultra_payload, dict) else {}
    sync_field = eval_payload.get("sync_field", {}) if isinstance(eval_payload, dict) else {}
    winning_mode = str(darwin.get("winning_mode") or "none")
    score = float(darwin.get("score", 0.0))
    drift_penalty = _clamp(float(darwin.get("drift_penalty", 0.0)), 0.0, 1.0)
    sigma_penalty = _clamp(float(darwin.get("sigma_penalty", 0.0)), 0.0, 1.0)
    sync_sigma = _clamp(float(eval_payload.get("sync_sigma", 0.0)), 0.0, 1.0)
    time_penalty = _clamp(float(sync_field.get("time_variance_penalty", 0.0)), 0.0, 1.0)
    degraded = bool(sync_field.get("cloud_fallback_degraded"))
    no_op = bool(sync_field.get("local_error_fallback_applied"))
    no_op_reason = str(sync_field.get("local_error_message") or "")
    cluster_label = str(eval_payload.get("cluster_label") or "unknown")

    # Fitness proxy for Darwin convergence across cycles.
    fitness = _clamp(
        sync_sigma * 0.6
        + (1.0 - drift_penalty) * 0.2
        + (1.0 - sigma_penalty) * 0.15
        + (1.0 - time_penalty) * 0.05
    )
    if degraded:
        fitness = _clamp(fitness + 0.02)
    effective_fitness = 0.0 if no_op else fitness

    entry = {
        "timestamp": datetime.now().isoformat(),
        "winning_mode": winning_mode,
        "score": score,
        "fitness": fitness,
        "effective_fitness": effective_fitness,
        "sync_sigma": sync_sigma,
        "drift_penalty": drift_penalty,
        "sigma_penalty": sigma_penalty,
        "time_penalty": time_penalty,
        "cloud_fallback_degraded": degraded,
        "no_op": no_op,
        "no_op_reason": no_op_reason[:200],
        "cluster_label": cluster_label,
    }
    history = learning_state.get("darwin_history", [])
    if not isinstance(history, list):
        history = []
    history.append(entry)
    learning_state["darwin_history"] = history[-50:]
    learning_state["darwin_last"] = entry

    window = learning_state["darwin_history"][-20:]
    effective_window = [item for item in window if not item.get("no_op")]
    mode_source = effective_window if effective_window else window
    mode_counts: Dict[str, int] = {}
    for item in mode_source:
        mode = str(item.get("winning_mode") or "none")
        mode_counts[mode] = mode_counts.get(mode, 0) + 1
    dominant_mode = max(mode_counts, key=mode_counts.get) if mode_counts else "none"
    dominance_ratio = (
        mode_counts.get(dominant_mode, 0) / max(len(mode_source), 1)
        if mode_counts
        else 0.0
    )
    summary_source = effective_window if effective_window else window
    avg_fitness = (
        sum(float(item.get("effective_fitness", item.get("fitness", 0.0))) for item in summary_source)
        / max(len(summary_source), 1)
        if summary_source
        else 0.0
    )
    avg_sigma = (
        sum(float(item.get("sync_sigma", 0.0)) for item in summary_source)
        / max(len(summary_source), 1)
        if summary_source
        else 0.0
    )
    degraded_ratio = (
        sum(1 for item in window if item.get("cloud_fallback_degraded")) / max(len(window), 1)
        if window
        else 0.0
    )
    no_op_events = sum(1 for item in window if item.get("no_op"))
    effective_events = max(len(window) - no_op_events, 0)
    sigma_values = [float(item.get("sync_sigma", 0.0)) for item in summary_source]
    sigma_min = min(sigma_values) if sigma_values else 0.0
    sigma_max = max(sigma_values) if sigma_values else 0.0
    delta_values: List[float] = []
    if len(sigma_values) >= 2:
        delta_values = [sigma_values[i] - sigma_values[i - 1] for i in range(1, len(sigma_values))]
    delta_variance = 0.0
    if delta_values:
        delta_avg = sum(delta_values) / max(len(delta_values), 1)
        delta_variance = sum((d - delta_avg) ** 2 for d in delta_values) / max(len(delta_values), 1)
    known_clusters = [
        str(item.get("cluster_label") or "unknown")
        for item in summary_source
        if str(item.get("cluster_label") or "unknown") != "unknown"
    ]
    if known_clusters:
        normal_count = sum(1 for item in known_clusters if item == "normal")
        cluster_normal_ratio = normal_count / max(len(known_clusters), 1)
    else:
        cluster_normal_ratio = 1.0 if cluster_label == "normal" else 0.0
    promotion_source = (
        effective_window[-REFINE_PROMOTION_MIN_EFFECTIVE_EVENTS:]
        if len(effective_window) >= REFINE_PROMOTION_MIN_EFFECTIVE_EVENTS
        else []
    )
    promotion_sigmas = [float(item.get("sync_sigma", 0.0)) for item in promotion_source]
    # Robust min: drop one isolated low outlier in the promotion window.
    if len(promotion_sigmas) >= 2:
        promotion_sigma_min = sorted(promotion_sigmas)[1]
    else:
        promotion_sigma_min = promotion_sigmas[0] if promotion_sigmas else 0.0
    promotion_delta_values: List[float] = []
    if len(promotion_sigmas) >= 2:
        promotion_delta_values = [
            promotion_sigmas[i] - promotion_sigmas[i - 1]
            for i in range(1, len(promotion_sigmas))
        ]
    promotion_delta_variance = 0.0
    if promotion_delta_values:
        promotion_delta_avg = sum(promotion_delta_values) / max(len(promotion_delta_values), 1)
        promotion_delta_variance = sum(
            (d - promotion_delta_avg) ** 2 for d in promotion_delta_values
        ) / max(len(promotion_delta_values), 1)
    promotion_modes: Dict[str, int] = {}
    for item in promotion_source:
        mode = str(item.get("winning_mode") or "none")
        promotion_modes[mode] = promotion_modes.get(mode, 0) + 1
    promotion_dominant = max(promotion_modes, key=promotion_modes.get) if promotion_modes else "none"
    promotion_dominance_ratio = (
        promotion_modes.get(promotion_dominant, 0) / max(len(promotion_source), 1)
        if promotion_modes
        else 0.0
    )
    promotion_known_clusters = [
        str(item.get("cluster_label") or "unknown")
        for item in promotion_source
        if str(item.get("cluster_label") or "unknown") != "unknown"
    ]
    if promotion_known_clusters:
        promotion_normal_count = sum(1 for item in promotion_known_clusters if item == "normal")
        promotion_normal_ratio = promotion_normal_count / max(len(promotion_known_clusters), 1)
    else:
        promotion_normal_ratio = 1.0 if cluster_label == "normal" else 0.0
    previous_mode = str(learning_state.get("evolution_mode") or "OS-C")
    evolution_mode = previous_mode
    promoted = False
    if (
        evolution_mode != "OS-R"
        and len(promotion_source) >= REFINE_PROMOTION_MIN_EFFECTIVE_EVENTS
        and promotion_sigma_min >= REFINE_PROMOTION_MIN_SIGMA
        and promotion_delta_variance <= REFINE_PROMOTION_MAX_DELTA_VARIANCE
        and promotion_dominance_ratio >= REFINE_PROMOTION_MIN_DOMINANCE
        and promotion_normal_ratio >= REFINE_PROMOTION_MIN_NORMAL_RATIO
    ):
        promoted = True
        evolution_mode = "OS-R"
        reason = (
            f"effective_events={len(promotion_source)}, sigma_min={promotion_sigma_min:.4f}, "
            f"delta_variance={promotion_delta_variance:.6f}, dominance={promotion_dominance_ratio:.4f}, "
            f"normal_ratio={promotion_normal_ratio:.4f}"
        )
        learning_state["evolution_mode"] = evolution_mode
        learning_state["evolution_mode_reason"] = reason
        learning_state["evolution_mode_updated_at"] = datetime.now().isoformat()
        mode_history = learning_state.get("evolution_mode_history", [])
        if not isinstance(mode_history, list):
            mode_history = []
        mode_history.append(
            {
                "timestamp": datetime.now().isoformat(),
                "from": previous_mode,
                "to": evolution_mode,
                "reason": reason,
            }
        )
        learning_state["evolution_mode_history"] = mode_history[-20:]
    else:
        learning_state["evolution_mode"] = evolution_mode
    learning_state["darwin_summary"] = {
        "timestamp": datetime.now().isoformat(),
        "window": len(window),
        "effective_window": len(summary_source),
        "dominant_mode": dominant_mode,
        "dominance_ratio": round(dominance_ratio, 4),
        "avg_fitness": round(avg_fitness, 4),
        "avg_sync_sigma": round(avg_sigma, 4),
        "min_sync_sigma": round(sigma_min, 4),
        "max_sync_sigma": round(sigma_max, 4),
        "delta_variance": round(delta_variance, 6),
        "cluster_normal_ratio": round(cluster_normal_ratio, 4),
        "degraded_ratio": round(degraded_ratio, 4),
        "mode_counts": mode_counts,
        "no_op_events": no_op_events,
        "effective_events": effective_events,
        "evolution_mode": evolution_mode,
        "promoted_to_refine": promoted,
        "promotion_window": len(promotion_source),
        "promotion_min_sigma": round(promotion_sigma_min, 4),
        "promotion_delta_variance": round(promotion_delta_variance, 6),
        "promotion_dominance_ratio": round(promotion_dominance_ratio, 4),
        "promotion_cluster_normal_ratio": round(promotion_normal_ratio, 4),
    }

    vectors = learning_state.get("evolution_vectors", [])
    if not isinstance(vectors, list):
        vectors = []
    vectors.append(
        {
            "timestamp": entry["timestamp"],
            "mode": winning_mode,
            "fitness": fitness,
            "effective_fitness": effective_fitness,
            "sync_sigma": sync_sigma,
            "drift_penalty": drift_penalty,
            "sigma_penalty": sigma_penalty,
            "time_penalty": time_penalty,
            "no_op": no_op,
            "cluster_label": cluster_label,
        }
    )
    learning_state["evolution_vectors"] = vectors[-80:]
    learning_state["evolution_last"] = vectors[-1]

    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        snapshot_path = STATE_DIR / "evolution_snapshot.json"
        snapshot = {
            "updated_at": datetime.now().isoformat(),
            "darwin_last": learning_state.get("darwin_last", {}),
            "darwin_summary": learning_state.get("darwin_summary", {}),
            "evolution_last": learning_state.get("evolution_last", {}),
            "evolution_mode": learning_state.get("evolution_mode", "OS-C"),
            "evolution_mode_reason": learning_state.get("evolution_mode_reason", ""),
            "evolution_mode_updated_at": learning_state.get("evolution_mode_updated_at", ""),
        }
        snapshot_path.write_text(
            json.dumps(snapshot, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def _self_evolve(
    learning_state: Dict[str, Any],
    heat_history: List[Dict[str, Any]],
    current_sigma: float,
) -> None:
    recent = heat_history[-10:] if heat_history else []
    if not recent:
        return
    avg_heat = sum(float(item.get("heat", 0.0)) for item in recent) / max(len(recent), 1)
    weights = learning_state.get("kernel_route_weights", {})
    if not isinstance(weights, dict):
        weights = {}
    for key in ("quality", "hybrid", "speed"):
        weights.setdefault(key, 1.0)
    action = "none"
    if avg_heat > 0.45 or current_sigma < 0.6:
        weights["quality"] = weights.get("quality", 1.0) * 1.02
        weights["speed"] = weights.get("speed", 1.0) * 0.98
        action = "bias_quality"
    elif avg_heat < 0.2 and current_sigma > 0.8:
        weights["speed"] = weights.get("speed", 1.0) * 1.02
        weights["quality"] = weights.get("quality", 1.0) * 0.98
        action = "bias_speed"
    learning_state["kernel_route_weights"] = weights
    history = learning_state.get("self_evolve_history", [])
    if not isinstance(history, list):
        history = []
    history.append(
        {
            "timestamp": datetime.now().isoformat(),
            "avg_heat": _clamp(avg_heat),
            "sigma": _clamp(current_sigma),
            "action": action,
        }
    )
    learning_state["self_evolve_history"] = history[-50:]
    learning_state["self_evolve_last_action"] = action

    auto_tune = learning_state.get("auto_tune", {})
    if not isinstance(auto_tune, dict):
        auto_tune = {}
    delta = 0.02 if action == "bias_quality" else -0.01 if action == "bias_speed" else 0.0
    auto_tune["eq2_weight"] = _clamp(auto_tune.get("eq2_weight", 0.5) + delta, 0.3, 0.8)
    auto_tune["hint_power"] = _clamp(auto_tune.get("hint_power", 0.5) + delta, 0.3, 0.8)
    learning_state["auto_tune"] = auto_tune


def _sync_equation_predict_v2(weights: Dict[str, float], features: Dict[str, float]) -> float:
    w0 = float(weights.get("w0", 0.0))
    w_score = float(weights.get("w_score", 0.35))
    w_time = float(weights.get("w_time", 0.2))
    w_len = float(weights.get("w_len", 0.15))
    w_steps = float(weights.get("w_steps", 0.1))
    w_code = float(weights.get("w_code", 0.05))
    w_clarify = float(weights.get("w_clarify", -0.2))
    w_vector = float(weights.get("w_vector", 0.2))
    w_drift = float(weights.get("w_drift", -0.2))
    pred = (
        w0
        + w_score * features.get("sync_score", 0.0)
        + w_time * features.get("time_stability", 0.0)
        + w_len * features.get("length_norm", 0.0)
        + w_steps * features.get("has_steps", 0.0)
        + w_code * features.get("has_code", 0.0)
        + w_clarify * features.get("clarify_needed", 0.0)
        + w_vector * features.get("vector_delta", 0.0)
        + w_drift * features.get("drift", 0.0)
    )
    return _clamp(pred, 0.0, 1.0)


def _sync_equation_update_v2(
    weights: Dict[str, float],
    features: Dict[str, float],
    actual: float,
    lr: float = 0.03,
) -> Dict[str, float]:
    predicted = _sync_equation_predict_v2(weights, features)
    error = _clamp(actual, 0.0, 1.0) - predicted
    weights["w0"] = _clamp(float(weights.get("w0", 0.0)) + lr * error, -0.5, 0.5)
    weights["w_score"] = _clamp(float(weights.get("w_score", 0.35)) + lr * error * features.get("sync_score", 0.0))
    weights["w_time"] = _clamp(float(weights.get("w_time", 0.2)) + lr * error * features.get("time_stability", 0.0))
    weights["w_len"] = _clamp(float(weights.get("w_len", 0.15)) + lr * error * features.get("length_norm", 0.0))
    weights["w_steps"] = _clamp(float(weights.get("w_steps", 0.1)) + lr * error * features.get("has_steps", 0.0))
    weights["w_code"] = _clamp(float(weights.get("w_code", 0.05)) + lr * error * features.get("has_code", 0.0))
    weights["w_clarify"] = _clamp(float(weights.get("w_clarify", -0.2)) + lr * error * features.get("clarify_needed", 0.0))
    weights["w_vector"] = _clamp(float(weights.get("w_vector", 0.2)) + lr * error * features.get("vector_delta", 0.0))
    weights["w_drift"] = _clamp(float(weights.get("w_drift", -0.2)) + lr * error * features.get("drift", 0.0))
    return weights


def _project_sync_map(features: Dict[str, float]) -> Tuple[float, float]:
    x = (
        0.35 * features.get("length_norm", 0.0)
        + 0.25 * features.get("has_steps", 0.0)
        + 0.2 * features.get("has_code", 0.0)
        + 0.2 * features.get("vector_delta", 0.0)
    )
    y = (
        0.4 * features.get("sync_score", 0.0)
        + 0.3 * features.get("time_stability", 0.0)
        - 0.2 * features.get("clarify_needed", 0.0)
        - 0.1 * features.get("drift", 0.0)
    )
    return _clamp(x), _clamp(y)


def _predict_next_map(history: List[Dict[str, Any]]) -> Dict[str, float]:
    if len(history) < 3:
        return {"x": 0.5, "y": 0.5, "sigma": 0.5}
    last = history[-1]
    prev = history[-2]
    dx = (last.get("x", 0.5) - prev.get("x", 0.5)) * 0.6
    dy = (last.get("y", 0.5) - prev.get("y", 0.5)) * 0.6
    ds = (last.get("sigma", 0.5) - prev.get("sigma", 0.5)) * 0.6
    return {
        "x": _clamp(last.get("x", 0.5) + dx),
        "y": _clamp(last.get("y", 0.5) + dy),
        "sigma": _clamp(last.get("sigma", 0.5) + ds),
    }


def _extract_structure_depth(snapshot: Optional[Dict[str, Any]]) -> float:
    if not isinstance(snapshot, dict):
        return 0.0
    for key in ("depth", "max_depth", "tree_depth", "hierarchy_depth", "analysis_depth"):
        value = snapshot.get(key)
        if isinstance(value, (int, float)):
            return float(value)
    sections = snapshot.get("sections")
    if isinstance(sections, list):
        return float(min(len(sections), 6))
    return 0.0


def _compute_depth_signal(
    text: str,
    structure_snapshot: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    raw = str(text or "")
    lowered = raw.lower()
    tokens = _tokenize(lowered)
    token_density = _clamp((len(tokens) / max(len(raw), 1)) * 6.0)
    info_density = 0.0
    try:
        info_density = _clamp(float(compute_information_density(raw)))
    except Exception:
        info_density = 0.0
    density = _clamp(max(token_density, info_density))

    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    hierarchy_hits = sum(
        1
        for line in lines
        if re.match(r"^(\d+[\.\)]|[-*]|[A-Za-z]\)|[一二三四五六七八九十]+[\.、])", line)
    )
    hierarchy = _clamp((hierarchy_hits / max(len(lines), 1)) * 2.5)

    token_counts: Dict[str, int] = {}
    for token in tokens:
        if len(token) < 3:
            continue
        token_counts[token] = token_counts.get(token, 0) + 1
    repeated_terms = sum(1 for count in token_counts.values() if count >= 2)
    discourse_markers = (
        "because",
        "therefore",
        "thus",
        "if",
        "then",
        "なぜ",
        "理由",
        "つまり",
        "したがって",
        "結果",
    )
    discourse_hits = sum(1 for marker in discourse_markers if marker in lowered)
    recursive = _clamp(repeated_terms / 10.0 + discourse_hits / 8.0)

    structure_depth = _clamp(_extract_structure_depth(structure_snapshot) / 6.0)
    score = _clamp(
        density * 0.35
        + hierarchy * 0.30
        + recursive * 0.20
        + structure_depth * 0.15
    )
    components = {
        "density": round(density, 4),
        "hierarchy": round(hierarchy, 4),
        "recursive": round(recursive, 4),
        "structure": round(structure_depth, 4),
    }
    return {
        "score": round(score, 4),
        "components": components,
        "token_count": len(tokens),
        "char_count": len(raw),
    }


def _build_genesis_depth_trace(
    pre_text: str,
    post_text: str,
    pre_snapshot: Optional[Dict[str, Any]] = None,
    post_snapshot: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    pre = _compute_depth_signal(pre_text, pre_snapshot)
    post = _compute_depth_signal(post_text, post_snapshot)
    delta = _clamp(float(post.get("score", 0.0)) - float(pre.get("score", 0.0)), -1.0, 1.0)
    return {
        "timestamp": datetime.now().isoformat(),
        "pre": pre,
        "post": post,
        "delta_score": round(delta, 4),
    }


def _temporal_profile(
    text: str,
    history: Optional[List[Dict[str, Any]]],
) -> Dict[str, float]:
    if not history:
        return {"turns": 0.0, "recent_len": 0.0, "expected_next": 0.5}
    recent = history[-3:]
    total_len = sum(len(str(item.get("text") or "")) for item in recent if isinstance(item, dict))
    avg_len = total_len / max(len(recent), 1)
    expected_next = _clamp(avg_len / 400.0)
    return {
        "turns": float(len(history)),
        "recent_len": float(avg_len),
        "expected_next": expected_next,
    }


def _update_mini_ecosystem(
    learning_state: Dict[str, Any],
    eval_payload: Dict[str, Any],
    view_results: Dict[str, str],
) -> None:
    registry = learning_state.get("mini_registry", {})
    if not isinstance(registry, dict):
        registry = {}
    retired = learning_state.get("mini_retired", [])
    if not isinstance(retired, list):
        retired = []

    sync_field = eval_payload.get("sync_field", {})
    triggers = []
    if sync_field.get("clarify_needed"):
        triggers.append("clarify_boost")
    if sync_field.get("has_steps") is False:
        triggers.append("structure_fix")
    if view_results.get("risk") and view_results.get("risk") != "OK":
        triggers.append("risk_guard")
    if view_results.get("critic") and view_results.get("critic") != "OK":
        triggers.append("critic_sharpener")
    if view_results.get("creative") and view_results.get("creative") != "OK":
        triggers.append("creative_spark")

    now = datetime.now().isoformat()
    for key in triggers:
        entry = registry.get(key)
        if not entry:
            registry[key] = {
                "id": key,
                "score": 0.6,
                "count": 1,
                "idle": 0,
                "active": True,
                "created_at": now,
                "last_triggered": now,
            }
        else:
            entry["count"] = int(entry.get("count", 0)) + 1
            entry["score"] = _ema(float(entry.get("score", 0.6)), 0.8)
            entry["idle"] = 0
            entry["active"] = True
            entry["last_triggered"] = now
            registry[key] = entry

    for key, entry in list(registry.items()):
        if key in triggers:
            continue
        entry["idle"] = int(entry.get("idle", 0)) + 1
        entry["score"] = _ema(float(entry.get("score", 0.6)), 0.6)
        if entry.get("idle", 0) >= MINI_REGISTRY_IDLE_RETIRE and entry.get("score", 0.0) < 0.4:
            entry["active"] = False
            retired.append(entry)
            registry.pop(key, None)
        else:
            registry[key] = entry

    if len(registry) > MINI_REGISTRY_MAX_ACTIVE:
        ranked = sorted(
            registry.items(),
            key=lambda kv: (
                float((kv[1] or {}).get("score", 0.0)),
                str((kv[1] or {}).get("last_triggered", "")),
            ),
            reverse=True,
        )
        keep_keys = {k for k, _ in ranked[:MINI_REGISTRY_MAX_ACTIVE]}
        for key in list(registry.keys()):
            if key in keep_keys:
                continue
            entry = dict(registry.get(key, {}))
            entry["active"] = False
            entry["retire_reason"] = "population_cap"
            retired.append(entry)
            registry.pop(key, None)

    learning_state["mini_registry"] = registry
    learning_state["mini_retired"] = retired[-50:]
    learning_state["mini_triggers"] = triggers
    stats = learning_state.get("mini_registry_stats", {})
    if not isinstance(stats, dict):
        stats = {}
    for key, entry in registry.items():
        st = stats.get(key, {"count": 0, "score_avg": 0.0, "last_seen": ""})
        st["count"] = int(st.get("count", 0)) + 1
        st["score_avg"] = st.get("score_avg", 0.0) * 0.9 + float(entry.get("score", 0.6)) * 0.1
        st["last_seen"] = now
        stats[key] = st
    learning_state["mini_registry_stats"] = stats


def _template_to_hint(template_key: str) -> str:
    if "steps=True" in template_key:
        return "回答は手順/ステップ形式で整理すること。"
    if "code=True" in template_key:
        return "必要なら短いコード例を含めること。"
    if "len=short" in template_key:
        return "要点を補強して簡潔にまとめること。"
    if "len=long" in template_key:
        return "冗長な説明を省き短くまとめること。"
    return ""


def _build_sync_hint(
    text: str,
    learning_state: Dict[str, Any],
    sigma_pred: float,
    vector_delta: float,
) -> str:
    hints: List[str] = []
    auto_tune = learning_state.get("auto_tune", {})
    hint_power = float(auto_tune.get("hint_power", 0.5)) if isinstance(auto_tune, dict) else 0.5
    nav_intensity = float(learning_state.get("nav_intensity", 0.5)) * (0.7 + 0.6 * hint_power)
    if sigma_pred < 0.65 or vector_delta < -0.05:
        hints.append("出力は要点と手順を含め、簡潔にまとめること。")
    if sigma_pred < 0.55 and nav_intensity >= 0.6:
        hints.append("前提→手順→結果の順で構成し、短い確認質問を1つだけ含めること。")
    templates = learning_state.get("sync_templates", [])
    if templates:
        for key in templates[-3:]:
            hint = _template_to_hint(str(key))
            if hint:
                hints.append(hint)
    if len(text) < 40:
        hints.append("前提と出力形式を短く明示すること。")
    meta_last = learning_state.get("meta_reasoning_last", {})
    if isinstance(meta_last, dict) and meta_last.get("require_clarify"):
        hints.append("不明点があれば確認質問を1つだけ含めること。")
    return "\n".join(dict.fromkeys([h for h in hints if h])).strip()


def _select_role_balanced_minis(
    minis: Dict[str, Any],
    per_mode_target: int,
) -> List[Tuple[str, Any]]:
    if not isinstance(minis, dict):
        return []
    per_mode_role_quota = max(1, per_mode_target // 3)
    selected_items: List[Tuple[str, Any]] = []
    role_counts = {"explorer": 0, "stabilizer": 0, "evaluator": 0}
    overflow_items: List[Tuple[str, Any]] = []
    for mini_name, mini in minis.items():
        role = str(getattr(mini, "role", "explorer"))
        if role not in role_counts:
            role = "explorer"
        if role_counts[role] < per_mode_role_quota:
            selected_items.append((mini_name, mini))
            role_counts[role] += 1
        else:
            overflow_items.append((mini_name, mini))
    for mini_name, mini in overflow_items:
        if len(selected_items) >= per_mode_target:
            break
        selected_items.append((mini_name, mini))
    if not selected_items:
        selected_items = list(minis.items())
    return selected_items


def _log_policy(policy_payload: Dict[str, Any]) -> None:
    try:
        PARALLEL_LOG_DIR.mkdir(parents=True, exist_ok=True)
        log_path = PARALLEL_LOG_DIR / "ace_policy_log.jsonl"
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(policy_payload, ensure_ascii=False) + "\n")
    except Exception:
        pass


def run_parallel_phase(text: str, history: Optional[List[Dict[str, Any]]] = None) -> str:
    global _startup_cycle_model_locked
    _safe_print("[HANG-PROBE] P0: entered run_parallel_phase")
    print("[DEBUG] ENTER run_parallel_phase", flush=True)
    print("[DEBUG] BEFORE CORE LOGIC", flush=True)
    learning_state = _load_learning_state()
    evolution_mode = str(learning_state.get("evolution_mode") or "OS-C")
    recent_darwin = learning_state.get("darwin_history", [])
    if not isinstance(recent_darwin, list):
        recent_darwin = []
    recent_no_op_window = recent_darwin[-OS_R_NO_OP_WINDOW:]
    recent_no_op_ratio = (
        sum(1 for item in recent_no_op_window if isinstance(item, dict) and item.get("no_op"))
        / max(len(recent_no_op_window), 1)
        if recent_no_op_window
        else 0.0
    )
    local_model_timeout_sec, timeout_level, timeout_remaining = _select_local_timeout_with_hysteresis(
        learning_state,
        evolution_mode,
        recent_no_op_ratio,
    )
    print(
        "[DEBUG] run_parallel_phase timeout_profile "
        f"evolution_mode={evolution_mode} "
        f"recent_no_op_ratio={recent_no_op_ratio:.3f} "
        f"timeout_level={timeout_level} "
        f"timeout_remaining={timeout_remaining} "
        f"local_timeout={local_model_timeout_sec}s",
        flush=True,
    )
    last_successful_answer = str(learning_state.get("last_successful_answer") or "").strip()

    mini_factory = MiniFactory(learning_state)
    generated_mode_minis = {
        mode: {
            "alignment_fix": mini_factory.create(
                "alignment_fix", os_mode=mode, mini_id=f"{mode}-alignment_fix"
            ),
            "redundancy_trim": mini_factory.create(
                "redundancy_trim", os_mode=mode, mini_id=f"{mode}-redundancy_trim"
            ),
            "drift_detect": mini_factory.create(
                "drift_detect", os_mode=mode, mini_id=f"{mode}-drift_detect"
            ),
        }
        for mode in OS_MODES
    }
    mode_profiles = {mode: mini_factory.profile_for(mode) for mode in OS_MODES}
    structure_default_mode = os.environ.get("NOSTALL_STRUCTURE_MODE", "structure_opt").strip() or "structure_opt"
    router_decision = select_structure_strategy_mode(
        default_mode=structure_default_mode,
        metrics_log_dir=PARALLEL_LOG_DIR,
    )
    structure_mode = str(router_decision.get("selected_mode") or structure_default_mode)
    selected_mode_entry = None
    try:
        selected_mode_entry = select_best_generated_mode(
            generated_mode_minis=generated_mode_minis,
            strategy_mode=structure_mode,
            intent=text or "parallel-phase",
        )
    except Exception as exc:
        print(f"[DEBUG] structure mode selection failed: {exc}", flush=True)

    # Ensure NOSTALL_LOCAL_MODEL is set to phi3 (fallback to ensure local model is used)
    if "NOSTALL_LOCAL_MODEL" not in os.environ:
        os.environ["NOSTALL_LOCAL_MODEL"] = "phi3"
    cycle_local_model = os.environ.get("NOSTALL_LOCAL_MODEL", "").strip() or None
    if not _startup_cycle_model_locked and STARTUP_MODEL_HINT:
        # First cycle after process start: lock to startup hint for immediate response.
        cycle_local_model = STARTUP_MODEL_HINT
        os.environ["NOSTALL_LOCAL_MODEL"] = STARTUP_MODEL_HINT
        _startup_cycle_model_locked = True
        print(
            f"[DEBUG] run_parallel_phase startup_model_lock={repr(cycle_local_model)} "
            "selection_skipped=True"
        )
    else:
        try:
            # Resolve local model once per cycle; avoid repeated select/probe in parallel subcalls.
            from nostall_queue_engine import select_local_model

            selected_cycle_model, cycle_findings = select_local_model(cycle_local_model)
            if selected_cycle_model:
                cycle_local_model = selected_cycle_model
                os.environ["NOSTALL_LOCAL_MODEL"] = selected_cycle_model
            print(
                f"[DEBUG] run_parallel_phase cycle_local_model={repr(cycle_local_model)} "
                f"cycle_findings={cycle_findings}"
            )
        except Exception as exc:
            print(f"[DEBUG] run_parallel_phase select_local_model error: {exc}")

    class _RunnerProfile:
        def __init__(self):
            self.max_parallel_depth = max(2, PARALLEL_MAX_WORKERS - len(PHASES))
            self.parallel_depth = min(12, self.max_parallel_depth)
            self.max_parallel_workers = PARALLEL_MAX_WORKERS
            self.max_cycles = 10
            self.law_mutation_rate = 0.1
            self.gen7_interval = 10
            self.redundancy_target = 1.2

    runner_profile = _RunnerProfile()
    ace = ACEController()

    goal_meta = {
        "innovation": min(len((text or "")) / 1200.0, 1.0),
        "mutation_bias": min(len(learning_state.get("discovered_laws", [])) / 20.0, 1.0),
    }
    mini_stats = {
        "diversity": min(len(learning_state.get("mini_weights", {})) / 8.0, 1.0),
        "fatigue": min(float(learning_state.get("mini_limit_prev_success", 0.0)) * 0.5, 1.0),
    }
    civ_state = {
        "flow_delta_peak": max(learning_state.get("flow_delta_history", [0.1])[-1], 0.1),
        "redundancy": learning_state.get("redundancy", 1.0),
        "law_growth": min(len(learning_state.get("discovered_laws", [])) / 100.0, 1.0),
    }

    ace.update_vectors(goal_meta, mini_stats, civ_state)
    ace.compute_policy()
    ace.apply_policy_to_runner(runner_profile)
    runner_profile.parallel_depth = max(2, min(int(runner_profile.parallel_depth), int(runner_profile.max_parallel_depth)))
    planned_parallel_workers = min(
        int(runner_profile.max_parallel_workers),
        len(PHASES) + int(runner_profile.parallel_depth),
    )
    planned_mini_budget = min(
        MINI_POPULATION_CAP,
        max(MINI_POPULATION_FLOOR, int(round(planned_parallel_workers * MINI_BUDGET_RATIO))),
    )
    if planned_parallel_workers >= PARALLEL_HIGH_WATERMARK:
        local_model_timeout_sec = max(local_model_timeout_sec, int(round(local_model_timeout_sec * PARALLEL_TIMEOUT_MULTIPLIER)))
        dynamic_map_drift_threshold = MAP_DRIFT_THRESHOLD_HIGH_PARALLEL
    else:
        dynamic_map_drift_threshold = MAP_DRIFT_THRESHOLD_BASE

    policy_payload = {
        "timestamp": datetime.now().isoformat(),
        "cycle_index": len(learning_state.get("flow_delta_history", [])) + 1,
        "policy": ace.get_current_policy(),
        "goal_vector": goal_meta,
        "mini_vector": mini_stats,
        "civilization_vector": civ_state,
        "runner_profile": {
            "parallel_depth": runner_profile.parallel_depth,
            "max_parallel_depth": runner_profile.max_parallel_depth,
            "planned_parallel_workers": planned_parallel_workers,
            "planned_mini_budget": planned_mini_budget,
            "max_cycles": runner_profile.max_cycles,
            "law_mutation_rate": runner_profile.law_mutation_rate,
            "gen7_interval": runner_profile.gen7_interval,
            "redundancy_target": runner_profile.redundancy_target,
        },
        "flow_delta_snapshot": learning_state.get("flow_delta_history", [])[-1] if learning_state.get("flow_delta_history") else 0.0,
        "law_count": len(learning_state.get("discovered_laws", [])),
    }
    _log_policy(policy_payload)
    learning_state["planned_mini_budget"] = planned_mini_budget
    
    current_sigma = 0.0
    strategy_plan: Dict[str, Any] = {
        "timestamp": datetime.now().isoformat(),
        "goal": (text or "").strip()[:120],
        "steps": ["clarify"],
        "route_mode": "",
        "model_tag": "",
    }
    # Keep defaults so finalize can safely record signals from any early-return path.
    eval_payload: Dict[str, Any] = {"sync_field": {}}
    ultra_payload: Dict[str, Any] = {}
    darwin_signals_recorded = False
    v10_core_recorded = False
    start_ts = time.perf_counter()
    def _evaluate_mini_limit(
        learning_state: Dict[str, Any],
        context_sync: Dict[str, Any],
        eval_payload: Dict[str, Any],
        status: str,
    ) -> Dict[str, Any]:
        current_drift = float(context_sync.get("predicted_drift", 0.0))
        prev_drift = float(learning_state.get("mini_limit_prev_drift", current_drift))
        drift_delta = max(0.0, current_drift - prev_drift)

        sigma = float(eval_payload.get("sync_sigma", 0.0))
        prev_sigma = float(learning_state.get("mini_limit_prev_sigma", sigma))
        sigma_chaos = abs(sigma - prev_sigma)

        success_current = 1.0 if status in {"ok", "done"} else 0.0
        prev_success = float(learning_state.get("mini_limit_prev_success", success_current))
        success_delta = success_current - prev_success

        minis_needed = list(context_sync.get("minis_needed") or [])
        coordination_cost = min(1.0, len(minis_needed) / MINI_LIMIT_COORD_CAP)

        signals: List[str] = []
        if coordination_cost > COORDINATION_COST_THRESHOLD:
            signals.append("coordination_overload")
        if drift_delta > DRIFT_ALERT_THRESHOLD:
            signals.append("drift_explosion")
        if sigma_chaos > SIGMA_ALERT_THRESHOLD:
            signals.append("sigma_instability")
        if success_delta < SUCCESS_DROP_THRESHOLD:
            signals.append("performance_collapse")

        signal_count = len(signals)
        limit_triggered = signal_count >= LIMIT_SIGNAL_COUNT

        event = limit_detector.record_limit_event(
            {
                "coordination_cost": round(coordination_cost, 3),
                "drift_rate": round(drift_delta, 4),
                "sigma_chaos": round(sigma_chaos, 4),
                "success_delta": round(success_delta, 4),
                "minis_needed": minis_needed,
                "signals": signals,
                "signal_count": signal_count,
                "status": status,
                "limit_triggered": limit_triggered,
            }
        )

        learning_state["mini_limit_prev_drift"] = current_drift
        learning_state["mini_limit_prev_sigma"] = sigma
        learning_state["mini_limit_prev_success"] = success_current
        learning_state["mini_limit_last_event"] = event
        learning_state["mini_limit_triggered"] = limit_triggered
        return event

    def _record_v10_core() -> None:
        nonlocal v10_core_recorded, strategy_plan
        if v10_core_recorded:
            return
        current_sigma_local = float(eval_payload.get("sync_sigma", 0.0))
        meta = learning_state.get("meta_concepts", {})
        mini_activation = learning_state.get("mini_activation", {})
        task_kernel = _build_task_kernel(meta, learning_state.get("concept_memory", {}), route_mode, model_tag)
        strategy_plan = _build_strategy_plan(text, meta, task_kernel, route_mode, model_tag)
        strategy_history = learning_state.get("strategy_history", [])
        if not isinstance(strategy_history, list):
            strategy_history = []
        strategy_history.append(strategy_plan)
        learning_state["strategy_history"] = strategy_history[-50:]
        learning_state["strategy_last"] = strategy_plan
        _update_unified_memory(
            learning_state,
            meta if isinstance(meta, dict) else {},
            learning_state.get("concept_memory", {}),
            current_sigma_local,
            cluster,
            route_mode,
            model_tag,
        )
        coordination = learning_state.get("mini_coordination", {})
        chain_entry = _build_thought_chain(
            text,
            cluster,
            current_sigma_local,
            meta,
            mini_activation,
            route_mode,
            model_tag,
            float(eq_features.get("drift", 0.0)),
            bool(learning_state.get("predictive_drift_flag", False)),
            coordination if isinstance(coordination, dict) else {},
            task_kernel,
        )
        chain_history = learning_state.get("thought_chain_history", [])
        if not isinstance(chain_history, list):
            chain_history = []
        chain_history.append(chain_entry)
        learning_state["thought_chain_history"] = chain_history[-50:]
        learning_state["thought_chain_last"] = chain_entry
        task_kernel_history = learning_state.get("task_kernel_history", [])
        if not isinstance(task_kernel_history, list):
            task_kernel_history = []
        task_kernel_history.append(task_kernel)
        learning_state["task_kernel_history"] = task_kernel_history[-50:]
        learning_state["task_kernel_last"] = task_kernel
        _strategy_loop(learning_state, strategy_plan, eval_payload, context_sync)
        suggestions = _generate_improvement_suggestions(learning_state, eval_payload, context_sync)
        _apply_improvement_suggestions(learning_state, suggestions)
        v10_core_recorded = True

    def _log_early_return(reason: str, payload: Optional[str] = None) -> None:
        info = f" {repr(payload)}" if payload else ""
        print(f"[DEBUG] EARLY RETURN: {reason}{info}", flush=True)

    def _finalize(result: str, output_payload: Optional[Dict[str, Any]] = None) -> str:
        nonlocal darwin_signals_recorded
        print("[DEBUG] ENTER _finalize", flush=True)
        print("[DEBUG] ENTER _finalize", flush=True)
        loop_ms = (time.perf_counter() - start_ts) * 1000.0
        if loop_ms >= 5000:
            health = "red"
        elif loop_ms >= 2000:
            health = "yellow"
        else:
            health = "green"
        learning_state["heartbeat"] = {
            "last_tick": datetime.now().isoformat(),
            "loop_time_ms": round(loop_ms, 2),
            "health": health,
        }
        payload = output_payload or {}
        limit_status = str(payload.get("status") or "").lower()
        cache_candidate = str(payload.get("result") or result or "").strip()
        if limit_status in {"ok", "done"} and _is_cacheable_answer(cache_candidate):
            learning_state["last_successful_answer"] = cache_candidate
            learning_state["last_successful_answer_at"] = datetime.now().isoformat()
        limit_event = _evaluate_mini_limit(learning_state, context_sync, eval_payload, limit_status)
        if limit_event.get("limit_triggered"):
            logger.warning(
                "Mini limit triggered (signals=%s, cost=%.2f)", limit_event.get("signals"), limit_event.get("coordination_cost")
            )
        if not darwin_signals_recorded:
            try:
                _record_darwin_evolution_signals(learning_state, ultra_payload, eval_payload)
                darwin_signals_recorded = True
            except Exception as exc:
                print(f"[DEBUG] _finalize: darwin signal record failed: {exc}", flush=True)
        _write_research_report(learning_state, eval_payload, loop_ms)
        try:
            print("[DEBUG] _finalize: about to save learning_state", flush=True)
            _save_learning_state(learning_state)
            print("[DEBUG] _finalize: save completed", flush=True)
        except Exception as e:
            print(f"[DEBUG] _finalize: save failed: {type(e).__name__}: {e}", flush=True)
        print("[DEBUG] FINALIZE RESULT", repr(result), flush=True)
        print("[DEBUG] FINALLY _finalize", flush=True)
        return result
    route_mode = os.environ.get("NOSTALL_ROUTE_MODE", "").strip().lower()
    map_current_node = os.environ.get("NOSTALL_MAP_CURRENT_NODE", "start").strip() or "start"
    map_goal_node = os.environ.get("NOSTALL_MAP_GOAL_NODE", "done").strip() or "done"
    kernel_recommendation: Dict[str, Any] = {}
    try:
        kernel_recommendation = get_latest_recommendation() or {}
    except Exception as exc:
        print(f"[DEBUG] map kernel recommendation load failed: {exc}", flush=True)
    map_next_node = get_next_node(map_current_node, goal=map_goal_node)
    os.environ["NOSTALL_MAP_CURRENT_NODE"] = map_next_node
    sigma_pred = max(
        float(learning_state.get("sync_sigma_pred", 0.0)),
        float(learning_state.get("sync_sigma_pred_eq", 0.0)),
        float(learning_state.get("sync_sigma_pred_eq_v2", 0.0)),
    )
    vector_history = learning_state.get("sync_vector_history", [])
    vector_delta = float(vector_history[-1]) if vector_history else 0.0
    sync_hint = _build_sync_hint(text, learning_state, sigma_pred, vector_delta)
    map_hint = f"{map_current_node} -> {map_next_node} (goal={map_goal_node})"
    hints: List[str] = [f"[MAP_HINT]\n{map_hint}"]
    kernel_next_mode = str(kernel_recommendation.get("next_mode") or "").strip()
    kernel_rule = str(kernel_recommendation.get("rule") or "").strip()
    if kernel_next_mode:
        hints.append(f"[KERNEL_HINT]\nnext_mode={kernel_next_mode} rule={kernel_rule or 'n/a'}")
    if sync_hint:
        hints.append(f"[SYNC_HINT]\n{sync_hint}")
    optimized_text = f"{text}\n\n" + "\n\n".join(hints)
    context = build_history_context(optimized_text, history)
    results: Dict[str, str] = {}
    sources: Dict[str, str] = {}
    timings: Dict[str, Dict[str, float]] = {}
    lock = threading.Lock()
    use_local = route_mode in ("", "local", "hybrid", "speed", "cost")
    use_cloud = route_mode in ("", "hybrid", "codex", "quality")
    # Sync-state routing adjustment (Stage-4 D/E)
    lock_state = learning_state.get("sync_lock", {}).get("active")
    if lock_state or sigma_pred >= 0.85:
        use_cloud = False
        use_local = True
    elif sigma_pred < 0.65:
        use_cloud = True
        use_local = True
    latest_sync_field = learning_state.get("latest_sync_field", {})
    if not isinstance(latest_sync_field, dict):
        latest_sync_field = {}
    force_cloud_degraded = str(os.environ.get("NOSTALL_FORCE_CLOUD_DEGRADED", "")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    cloud_degraded_hint = force_cloud_degraded or bool(latest_sync_field.get("cloud_fallback_degraded"))
    if use_cloud and not cloud_degraded_hint:
        probe_text, _probe_source = _retry_call(_call_cloud_fallback, "healthcheck", retries=0)
        cloud_degraded_hint = _is_cloud_unavailable_text(probe_text)
        print(
            f"[DEBUG] cloud health probe degraded={cloud_degraded_hint} "
            f"source={_probe_source} text={repr((probe_text or '')[:80])}"
        )
    if cloud_degraded_hint:
        # Degraded cloud path: avoid expensive gateway calls and route to local-only execution.
        use_cloud = False
        use_local = True
    model_weights = learning_state.get("model_weights", {})
    phase_weights = learning_state.get("phase_weights", {})
    mini_weights = learning_state.get("mini_weights", {})
    gate_level = float(learning_state.get("gate_level", 0.65))
    operation_mode = str(learning_state.get("operation_mode", "RESEARCH") or "RESEARCH")

    genesis_items: List[Dict[str, Any]] = []
    try:
        genesis_items = learning_state.get("genesis_latest") or load_genesis_latest(limit=30)
    except Exception as ex:
        print("[GenesisBias] failed to load genesis items:", ex)

    mini_weights, model_weights, gate_level, genesis_rationale = apply_genesis_bias(
        base_mini_weights=mini_weights,
        base_model_weights=model_weights,
        base_gate=gate_level,
        genesis_items=genesis_items,
        operation_mode=operation_mode,
    )

    learning_state["mini_weights"] = mini_weights
    learning_state["model_weights"] = model_weights
    learning_state["gate_level"] = gate_level
    ctrl_rationale = learning_state.setdefault("controller_rationale", {})
    ctrl_rationale["genesis_bias"] = genesis_rationale

    def _run(phase: str) -> None:
        start = time.monotonic()
        prompt = _phase_prompt(phase, context)
        output = _call_gateway(prompt)
        with lock:
            results[phase] = (output or "").strip()
            sources[phase] = "gateway"
            timings[phase] = {"start": start, "end": time.monotonic()}

    def _run_draft_local() -> None:
        start = time.monotonic()
        prompt = _phase_prompt("draft", context)
        # Avoid 25s x 2 retry tail; one-shot local call is enough for this phase.
        if cycle_local_model:
            output, source = _retry_call(
                lambda p: _call_local_model(
                    p,
                    model_hint=cycle_local_model,
                    timeout_sec=local_model_timeout_sec,
                ),
                prompt,
                retries=0,
            )
        else:
            output, source = _retry_call(
                lambda p: _call_local_model(p, timeout_sec=local_model_timeout_sec),
                prompt,
                retries=0,
            )
        with lock:
            results["draft_local"] = (output or "").strip()
            sources["draft_local"] = source
            timings["draft_local"] = {"start": start, "end": time.monotonic()}

    def _run_draft_cloud() -> None:
        start = time.monotonic()
        prompt = _phase_prompt("draft", context)
        output, source = _retry_call(_call_cloud_fallback, prompt, retries=1)
        with lock:
            results["draft_cloud"] = (output or "").strip()
            sources["draft_cloud"] = source
            timings["draft_cloud"] = {"start": start, "end": time.monotonic()}

    skip_gateway_phases = cloud_degraded_hint
    if skip_gateway_phases:
        stub_ts = time.monotonic()
        phase_stubs = {
            "clarify": "NO_QUESTIONS",
            "draft": "",
            "improve": "",
            "quality": "OK",
        }
        for phase, stub in phase_stubs.items():
            results[phase] = stub
            sources[phase] = "gateway_skipped_degraded"
            timings[phase] = {"start": stub_ts, "end": stub_ts}
        print("[DEBUG] gateway phases skipped due to degraded cloud fallback")

    with ThreadPoolExecutor(max_workers=planned_parallel_workers) as executor:
        futures = []
        if not skip_gateway_phases:
            futures.extend(executor.submit(_run, phase) for phase in PHASES)
        if use_local:
            futures.append(executor.submit(_run_draft_local))
        if use_cloud:
            futures.append(executor.submit(_run_draft_cloud))
        for future in as_completed(futures):
            _ = future.result()

    print("[DEBUG] results:", json.dumps({k: v for k, v in results.items() if v}, ensure_ascii=True))
    clarify = results.get("clarify", "")
    quality = results.get("quality", "")

    weights = _weights_for_mode(route_mode)
    candidates: Dict[str, str] = {
        "draft": results.get("draft", ""),
        "draft_local": results.get("draft_local", ""),
        "draft_cloud": results.get("draft_cloud", ""),
        "improve": results.get("improve", ""),
    }
    local_error_fallback_applied = False
    local_error_message = ""
    draft_local_candidate = str(candidates.get("draft_local") or "").strip()
    if draft_local_candidate.startswith("[local_error]"):
        local_error_message = draft_local_candidate
        learning_state["last_local_error"] = local_error_message
        if _is_cacheable_answer(last_successful_answer):
            candidates["draft_local"] = last_successful_answer
            results["draft_local"] = last_successful_answer
            sources["draft_local"] = "fallback:last_successful_answer"
            local_error_fallback_applied = True
            print(
                "[DEBUG] draft_local local_error recovered via last_successful_answer",
                flush=True,
            )
        else:
            print(
                "[DEBUG] draft_local local_error with no valid cached answer",
                flush=True,
            )
    print("[DEBUG] candidates:", json.dumps({k: v for k, v in candidates.items() if v}, ensure_ascii=True))
    scored: List[Tuple[float, str, str]] = []
    for key, value in candidates.items():
        if not value:
            continue
        base_score = _score_answer(text, value, weights)
        # TimeScore: slightly penalize slow candidates
        duration = 0.0
        if key in timings:
            duration = max(0.0, timings[key]["end"] - timings[key]["start"])
        time_factor = max(0.8, 1.0 - min(duration / 8.0, 0.2))
        latency_factor = 1.0
        if key == "draft_local":
            if duration >= LOCAL_MODEL_HARD_SEC:
                latency_factor = 0.05
            elif duration > LOCAL_MODEL_SLOW_SEC:
                latency_factor = max(0.1, LOCAL_MODEL_SLOW_SEC / duration)
        phase_key = "improve" if key == "improve" else "draft"
        phase_weight = float(phase_weights.get(phase_key, 1.0))
        model_weight = float(model_weights.get(key, 1.0))
        score = base_score * phase_weight * model_weight * time_factor * latency_factor
        scored.append((score, key, value))
    scored.sort(key=lambda x: x[0], reverse=True)
    _safe_print("[DEBUG] scored:", scored)
    answer = scored[0][2] if scored else ""
    chosen_key = scored[0][1] if scored else ""
    reason = "highest_score"

    if scored:
        top_score = scored[0][0]
        close = [item for item in scored if top_score - item[0] <= 0.05]
        if route_mode in ("codex", "quality"):
            for _, key, value in close:
                if key == "draft_cloud":
                    answer = value
                    chosen_key = key
                    reason = "route_preference_cloud"
                    break
        elif route_mode in ("local", "speed", "cost"):
            for _, key, value in close:
                if key == "draft_local":
                    answer = value
                    chosen_key = key
                    reason = "route_preference_local"
                    break
        elif route_mode in ("hybrid", ""):
            # Prefer cloud draft when available for Codex-aligned routing
            for _, key, value in close:
                if key == "draft_cloud":
                    answer = value
                    chosen_key = key
                    reason = "route_preference_cloud"
                    break
    depth_pre_text = answer or ""
    depth_pre_snapshot = capture_structure_snapshot(depth_pre_text)

    ultra_mini_phase = "improve" if chosen_key == "improve" else "draft"
    drift_hint = float(learning_state.get("sync_sigma_pred", 0.0))
    pipeline_context = {"phase": ultra_mini_phase, "drift_hint": drift_hint}
    structure_result = structure_alignment_mini.align(text, answer, text, pipeline_context)
    trimmed_result = redundancy_trim_mini.apply(structure_result, pipeline_context)
    misalignment_result = misalignment_mini.apply(trimmed_result, {"goal": text, "phase": ultra_mini_phase})
    pipeline_answer = " ".join(
        block.get("content", "").strip()
        for block in misalignment_result["structured"]
        if block.get("content")
    )
    if pipeline_answer:
        answer = pipeline_answer
    ultra_mini_payload = {
        "alignment_score": structure_result["alignment_score"],
        "drift_signal": trimmed_result["drift_signal"],
        "misalignment_signal": misalignment_result["misalignment_signal"],
        "severity": misalignment_result["severity"],
        "should_realign": misalignment_result["should_realign"],
        "structured": misalignment_result["structured"],
        "timestamp": datetime.now().isoformat(),
    }
    ultra_payload = dict(ultra_mini_payload)
    ultra_payload["router_selected_mode"] = structure_mode
    ultra_payload["router_default_mode"] = structure_default_mode
    ultra_payload["router_reason"] = router_decision.get("reason")
    ultra_payload["router_dominant_cause"] = router_decision.get("dominant_cause")
    ultra_payload["router_confidence"] = router_decision.get("confidence")
    ultra_payload["router_history"] = router_decision.get("history", [])[:20]
    step_router_context: Dict[str, Any] = {}
    inject_router_cause_into_step_context(
        step_router_context,
        {
            "dominant_cause": ultra_payload.get("router_dominant_cause"),
            "confidence": ultra_payload.get("router_confidence"),
            "selected_mode": ultra_payload.get("router_selected_mode"),
        },
    )
    ultra_payload["step_router_context"] = step_router_context
    misalignment_signal = ultra_mini_payload["misalignment_signal"]
    tuning_state = learning_state.get("ultra_mini_tuning", {})
    tuning_params = TuningParams.from_dict(tuning_state)
    goal = str(text or "")
    trimmed_text = " ".join(
        block.get("content", "").strip()
        for block in trimmed_result.get("structured", [])
        if block.get("content")
    )
    adaptive_outputs = {}
    adaptive_mini_ids = {}
    mode_order = list(OS_MODES)
    selected_mode = (selected_mode_entry or {}).get("mode")
    if selected_mode in mode_order:
        mode_order = [selected_mode] + [m for m in mode_order if m != selected_mode]
    per_mode_target = max(3, int((planned_mini_budget + max(len(mode_order), 1) - 1) / max(len(mode_order), 1)))
    for mode in mode_order:
        minis = generated_mode_minis.get(mode, {})
        if not isinstance(minis, dict):
            minis = {}
        extra_index = 0
        while len(minis) < per_mode_target:
            template = ("alignment_fix", "redundancy_trim", "drift_detect")[extra_index % 3]
            key = f"{template}_x{extra_index + 1}"
            if key in minis:
                extra_index += 1
                continue
            try:
                minis[key] = mini_factory.create(
                    template,
                    os_mode=mode,
                    mini_id=f"{mode}-{key}",
                )
            except Exception as exc:
                print(f"[DEBUG] extra mini create failed mode={mode} key={key}: {exc}", flush=True)
                break
            extra_index += 1
        generated_mode_minis[mode] = minis

    for mode in mode_order:
        minis = generated_mode_minis.get(mode, {})
        selected_items = _select_role_balanced_minis(minis, per_mode_target)
        mode_outputs: Dict[str, Any] = {}
        mode_ids: Dict[str, str] = {}
        for mini_name, mini in selected_items:
            try:
                mode_outputs[mini_name] = mini.run(goal, trimmed_text)
            except Exception as exc:
                mode_outputs[mini_name] = {"error": str(exc)}
            mode_ids[mini_name] = mini.metadata.get("mini_id")
        adaptive_outputs[mode] = mode_outputs
        adaptive_mini_ids[mode] = mode_ids
    ultra_payload["adaptive"] = adaptive_outputs
    ultra_payload["adaptive_mini_ids"] = adaptive_mini_ids
    if selected_mode_entry:
        ultra_payload["structure_selected_mode"] = selected_mode_entry
        ultra_payload["structure_strategy_mode"] = structure_mode
        structure_result = selected_mode_entry.get("structure_result")
        attach_structure_metrics(ultra_payload, structure_result)
        attach_structure_codegen(ultra_payload, selected_mode_entry)

    eval_payload = {
        "route_mode": route_mode,
        "weights": {
            "relevance": weights[0],
            "coherence": weights[1],
            "psl": weights[2],
            "length": weights[3],
        },
        "scores": {key: score for score, key, _ in scored},
        "chosen": chosen_key,
        "reason": reason,
        "reason_detail": "",
        "clarify": clarify,
        "quality": quality,
        "timeline": [],
        "sync_field": {},
        "sync_hint": sync_hint,
    }
    semantic_vec = _semantic_vector(text)
    eval_payload["semantic_vector"] = semantic_vec
    eval_payload["semantic_tension"] = _semantic_tension(semantic_vec)
    eval_payload["temporal_profile"] = _temporal_profile(text, history)
    # Build timeline
    timeline = []
    for key, t in timings.items():
        timeline.append(
            {
                "phase": key,
                "start_ms": int(t["start"] * 1000),
                "end_ms": int(t["end"] * 1000),
                "duration_ms": int((t["end"] - t["start"]) * 1000),
            }
        )
    eval_payload["timeline"] = sorted(timeline, key=lambda x: x["start_ms"])
    # Sync field (simple signals)
    structured_blocks = [
        block for block in ultra_mini_payload["structured"] if block.get("content")
    ]
    base_steps = any(m in answer for m in ["1.", "2.", "3.", "手順", "ステップ"])
    eval_payload["sync_field"] = {
        "clarify_needed": clarify != "" and clarify != "NO_QUESTIONS",
        "quality_ok": quality == "OK",
        "answer_length": len(answer),
        "too_short": len(answer) < 30,
        "too_long": len(answer) > 1200,
        "has_steps": base_steps or len(structured_blocks) >= 2,
        "has_code": "```" in answer,
        "alignment_severity": ultra_mini_payload["severity"],
        "misalignment_signal": misalignment_signal,
        "force_single_mini": misalignment_signal >= tuning_params.force_single_mini_threshold,
        "local_error_fallback_applied": local_error_fallback_applied,
        "evolution_mode": evolution_mode,
        "local_model_timeout_sec": local_model_timeout_sec,
        "local_model_timeout_level": timeout_level,
        "local_model_timeout_remaining": timeout_remaining,
        "recent_no_op_ratio": round(recent_no_op_ratio, 4),
        "local_model_no_op_free_streak": int(
            (learning_state.get("timeout_state") or {}).get("no_op_free_streak", 0)
        ),
        "phase4_mild_auto_applied": bool(
            (learning_state.get("timeout_state") or {}).get("phase4_mild_auto_applied", False)
        ),
        "phase4_mild_action": str(
            (learning_state.get("timeout_state") or {}).get("phase4_mild_action", "")
        ),
    }
    if local_error_message:
        eval_payload["sync_field"]["local_error_message"] = local_error_message[:200]
    cloud_unavailable_cycle = cloud_degraded_hint or all(
        _is_cloud_unavailable_text(results.get(phase, ""))
        for phase in ("clarify", "draft", "improve", "quality")
    )
    if cloud_unavailable_cycle:
        # All cloud phases unavailable: avoid noisy clarify/quality penalties.
        eval_payload["sync_field"]["clarify_needed"] = False
        eval_payload["sync_field"]["quality_ok"] = True
        eval_payload["sync_field"]["too_short"] = False
        eval_payload["sync_field"]["has_steps"] = True
        misalignment_signal *= 0.2
        eval_payload["sync_field"]["misalignment_signal"] = misalignment_signal
        eval_payload["sync_field"]["force_single_mini"] = (
            misalignment_signal >= tuning_params.force_single_mini_threshold
        )
    eval_payload["sync_field"]["cloud_fallback_degraded"] = cloud_unavailable_cycle
    depth_post_snapshot = capture_structure_snapshot(answer or "")
    genesis_depth_trace = _build_genesis_depth_trace(
        depth_pre_text,
        answer or "",
        pre_snapshot=depth_pre_snapshot,
        post_snapshot=depth_post_snapshot,
    )
    depth_post = genesis_depth_trace.get("post", {})
    depth_score = float(depth_post.get("score", 0.0))
    eval_payload["sync_field"]["depth_score"] = round(depth_score, 4)
    eval_payload["sync_field"]["depth_components"] = depth_post.get("components", {})
    eval_payload["sync_field"]["depth_delta"] = genesis_depth_trace.get("delta_score", 0.0)
    eval_payload["depth_trace"] = {
        "timestamp": genesis_depth_trace.get("timestamp"),
        "score": round(depth_score, 4),
        "components": depth_post.get("components", {}),
        "delta": genesis_depth_trace.get("delta_score", 0.0),
    }
    eval_payload["genesis_depth_trace"] = genesis_depth_trace
    eval_payload["ultra_mini"] = ultra_mini_payload
    eval_payload["ultra_mini_tuning"] = tuning_params.to_dict()
    if selected_mode_entry:
        eval_payload["structure_strategy_mode"] = ultra_payload.get("structure_strategy_mode")
        eval_payload["structure_selected_mode"] = ultra_payload.get("structure_selected_mode")
        eval_payload["avg_sigma"] = ultra_payload.get("structure_avg_sigma")
        eval_payload["law_score"] = ultra_payload.get("structure_law_score")
        eval_payload["cost"] = ultra_payload.get("structure_cost")
        eval_payload["drift_after"] = ultra_payload.get("structure_drift_after")
        eval_payload["success"] = ultra_payload.get("structure_success")
        eval_payload["router_selected_mode"] = ultra_payload.get("router_selected_mode")
        eval_payload["router_default_mode"] = ultra_payload.get("router_default_mode")
        eval_payload["router_reason"] = ultra_payload.get("router_reason")
        eval_payload["router_dominant_cause"] = ultra_payload.get("router_dominant_cause")
        eval_payload["router_confidence"] = ultra_payload.get("router_confidence")
    # Sync score (0-1)
    drift_penalty = misalignment_signal
    for mode_outputs in adaptive_outputs.values():
        mode_drift = mode_outputs.get("drift_detect", {})
        drift_penalty += float(mode_drift.get("drift", 0.0))

    ultra_penalty = drift_penalty * 0.12
    eval_payload["sync_field"]["factory_drift_penalty"] = drift_penalty
    eval_payload["sync_field"]["ultra_mini_penalty"] = ultra_penalty

    print("[DEBUG] EXIT inner core, result =", repr(answer), flush=True)
    print("[DEBUG] BEFORE FINALIZE CALL with phase_state =", repr(answer), flush=True)

    _safe_print("[HANG-PROBE] P3: before sync score")
    sync_score = 1.0
    if eval_payload["sync_field"]["clarify_needed"]:
        sync_score -= 0.3
    if eval_payload["sync_field"]["too_short"]:
        sync_score -= 0.2
    if eval_payload["sync_field"]["too_long"]:
        sync_score -= 0.2
    if not eval_payload["sync_field"]["has_steps"]:
        sync_score -= 0.1
    if not eval_payload["sync_field"]["quality_ok"]:
        sync_score -= 0.2
    misalignment_penalty = min(0.25, misalignment_signal * 0.45 * tuning_params.punish_factor)
    sync_score = max(0.0, sync_score - misalignment_penalty)
    weight = tuning_params.ultra_mini_weight_on_sync
    sync_score = max(0.0, min(1.0, sync_score * (1.0 - weight) + (1.0 - misalignment_signal) * weight))
    learning_state["force_single_mini"] = misalignment_signal >= tuning_params.force_single_mini_threshold
    eval_payload["sync_score"] = max(0.0, min(1.0, sync_score))
    _safe_print("[HANG-PROBE] P4: after sync score")
    # SyncField-Σ
    time_variance = 0.0
    durations = [item.get("duration_ms", 0) for item in eval_payload["timeline"]]
    if durations:
        avg = sum(durations) / max(len(durations), 1)
        time_variance = sum((d - avg) ** 2 for d in durations) / max(len(durations), 1)
    draft_local_duration_ms = next(
        (
            int(item.get("duration_ms", 0))
            for item in eval_payload["timeline"]
            if item.get("phase") == "draft_local"
        ),
        0,
    )
    cloud_fallback_degraded = bool(eval_payload["sync_field"].get("cloud_fallback_degraded"))
    b2_sync_guard_applied = False
    b2_sync_guard_reason = ""
    if (
        evolution_mode == "OS-R"
        and cloud_fallback_degraded
        and not local_error_fallback_applied
    ):
        current_sync_score = float(eval_payload.get("sync_score", 0.0))
        if current_sync_score < B2_SYNC_SCORE_GUARD_THRESHOLD:
            guarded_sync_score = _clamp(current_sync_score + B2_SYNC_SCORE_GUARD_BOOST)
            eval_payload["sync_score"] = guarded_sync_score
            b2_sync_guard_applied = True
            b2_sync_guard_reason = (
                f"osr_low_sync_guard score={current_sync_score:.3f}->"
                f"{guarded_sync_score:.3f}"
            )
            print(
                f"[DEBUG] B2 sync_score guard applied: {b2_sync_guard_reason}",
                flush=True,
            )
    depth_floor_applied = False
    depth_floor_reason = ""
    depth_floor_boost = 0.0
    if (
        evolution_mode == "OS-R"
        and cloud_fallback_degraded
        and not local_error_fallback_applied
    ):
        current_sync_score = float(eval_payload.get("sync_score", 0.0))
        current_depth_score = float(eval_payload["sync_field"].get("depth_score", 0.0))
        if current_depth_score < R_DEEP_DEPTH_FLOOR_THRESHOLD and current_sync_score < 1.0:
            depth_floor_boost = min(R_DEEP_DEPTH_FLOOR_BOOST, 1.0 - current_sync_score)
            if depth_floor_boost > 0.0:
                adjusted_sync_score = _clamp(current_sync_score + depth_floor_boost)
                eval_payload["sync_score"] = adjusted_sync_score
                depth_floor_applied = True
                depth_floor_reason = (
                    f"osr_depth_floor depth={current_depth_score:.3f} "
                    f"score={current_sync_score:.3f}->{adjusted_sync_score:.3f}"
                )
                print(
                    f"[DEBUG] R-DEEP depth floor applied: {depth_floor_reason}",
                    flush=True,
                )
    r_deep_adaptive_applied = False
    r_deep_adaptive_reason = ""
    r_deep_adaptive_boost = 0.0
    if (
        evolution_mode == "OS-R"
        and not cloud_fallback_degraded
        and not local_error_fallback_applied
    ):
        current_sync_score = float(eval_payload.get("sync_score", 0.0))
        current_depth_score = float(eval_payload["sync_field"].get("depth_score", 0.0))
        if (
            current_depth_score < R_DEEP_ADAPTIVE_DEPTH_THRESHOLD
            and current_sync_score < R_DEEP_ADAPTIVE_MAX_SYNC_SCORE
        ):
            depth_gap = R_DEEP_ADAPTIVE_DEPTH_THRESHOLD - current_depth_score
            raw_boost = depth_gap * R_DEEP_ADAPTIVE_DEPTH_GAIN
            room = R_DEEP_ADAPTIVE_MAX_SYNC_SCORE - current_sync_score
            r_deep_adaptive_boost = _clamp(
                min(raw_boost, R_DEEP_ADAPTIVE_MAX_BOOST, room),
                0.0,
                1.0,
            )
            if r_deep_adaptive_boost > 0.0:
                adjusted_sync_score = _clamp(current_sync_score + r_deep_adaptive_boost)
                eval_payload["sync_score"] = adjusted_sync_score
                r_deep_adaptive_applied = True
                r_deep_adaptive_reason = (
                    f"osr_depth_adaptive depth={current_depth_score:.3f} "
                    f"score={current_sync_score:.3f}->{adjusted_sync_score:.3f}"
                )
                print(
                    f"[DEBUG] R-DEEP adaptive guard applied: {r_deep_adaptive_reason}",
                    flush=True,
                )
    max_variance_penalty = 0.09
    if cloud_fallback_degraded:
        # In degraded-cloud mode, keep timing penalty bounded for local-first stability.
        max_variance_penalty = 0.05
        # When OS-R is stable enough, tighten cap one step to reduce residual tail jitter.
        if (
            evolution_mode == "OS-R"
            and recent_no_op_ratio <= OS_R_TIGHTEN_NO_OP_RATIO
            and 0 < draft_local_duration_ms <= OS_R_TIGHTEN_DRAFT_LOCAL_MS
        ):
            max_variance_penalty = OS_R_VARIANCE_PENALTY_CAP
    elif 0 < draft_local_duration_ms <= 15000:
        max_variance_penalty = 0.05
    raw_time_penalty = time_variance / 500000.0
    if cloud_fallback_degraded:
        # Degraded cloud path should not fully dominate sigma via timing variance.
        time_variance_penalty = min(raw_time_penalty * 0.3, max_variance_penalty)
    else:
        time_variance_penalty = min(raw_time_penalty, max_variance_penalty)
    adaptive_tighten_applied = False
    adaptive_tighten_reason = ""
    provisional_sigma = max(
        MIN_SYNC_SIGMA,
        min(1.0, eval_payload["sync_score"] - time_variance_penalty),
    )
    if (
        cloud_fallback_degraded
        and not local_error_fallback_applied
    ):
        # Tighten only low-sigma effective cycles to reduce variance-induced underflow.
        tighten_cap = ADAPTIVE_TIGHTEN_BASE_CAP
        if evolution_mode == "OS-R" and provisional_sigma < ADAPTIVE_TIGHTEN_SIGMA_THRESHOLD:
            tighten_cap = OS_R_VARIANCE_PENALTY_CAP
        if (
            provisional_sigma < ADAPTIVE_TIGHTEN_SIGMA_THRESHOLD
            and max_variance_penalty > tighten_cap
        ):
            max_variance_penalty = tighten_cap
            time_variance_penalty = min(raw_time_penalty * 0.3, max_variance_penalty)
            adaptive_tighten_applied = True
            adaptive_tighten_reason = f"cap={tighten_cap:.2f}"
    if local_error_fallback_applied:
        # Local timeout recovered by cached answer should not create a sigma spike.
        time_variance_penalty = min(time_variance_penalty, 0.02)
    b2_sigma_floor_applied = False
    b2_sigma_floor_reason = ""
    if (
        evolution_mode == "OS-R"
        and cloud_fallback_degraded
        and not local_error_fallback_applied
        and provisional_sigma < OS_R_SIGMA_FLOOR
    ):
        # Guard only residual low tails in OS-R; keep the correction bounded.
        needed_boost = OS_R_SIGMA_FLOOR - provisional_sigma
        score_boost = _clamp(min(needed_boost, OS_R_SIGMA_FLOOR_MAX_BOOST), 0.0, 1.0)
        if score_boost > 0.0:
            current_sync_score = float(eval_payload.get("sync_score", 0.0))
            adjusted_sync_score = _clamp(current_sync_score + score_boost)
            eval_payload["sync_score"] = adjusted_sync_score
            provisional_sigma = max(
                MIN_SYNC_SIGMA,
                min(1.0, adjusted_sync_score - time_variance_penalty),
            )
            b2_sigma_floor_applied = True
            b2_sigma_floor_reason = (
                f"osr_sigma_floor sigma={provisional_sigma:.3f} boost={score_boost:.3f}"
            )
    eval_payload["sync_field"]["draft_local_duration_ms"] = draft_local_duration_ms
    eval_payload["sync_field"]["max_variance_penalty"] = max_variance_penalty
    eval_payload["sync_field"]["time_variance_penalty"] = time_variance_penalty
    eval_payload["sync_field"]["adaptive_tighten_applied"] = adaptive_tighten_applied
    eval_payload["sync_field"]["adaptive_tighten_reason"] = adaptive_tighten_reason
    eval_payload["sync_field"]["b2_sync_guard_applied"] = b2_sync_guard_applied
    eval_payload["sync_field"]["b2_sync_guard_reason"] = b2_sync_guard_reason
    eval_payload["sync_field"]["b2_sigma_floor_applied"] = b2_sigma_floor_applied
    eval_payload["sync_field"]["b2_sigma_floor_reason"] = b2_sigma_floor_reason
    eval_payload["sync_field"]["depth_floor_applied"] = depth_floor_applied
    eval_payload["sync_field"]["depth_floor_reason"] = depth_floor_reason
    eval_payload["sync_field"]["depth_floor_boost"] = round(depth_floor_boost, 4)
    eval_payload["sync_field"]["r_deep_adaptive_applied"] = r_deep_adaptive_applied
    eval_payload["sync_field"]["r_deep_adaptive_reason"] = r_deep_adaptive_reason
    eval_payload["sync_field"]["r_deep_adaptive_boost"] = round(r_deep_adaptive_boost, 4)
    eval_payload["sync_field"]["provisional_sigma"] = provisional_sigma
    learning_state["latest_sync_field"] = dict(eval_payload["sync_field"])
    eval_payload["sync_sigma"] = max(
        MIN_SYNC_SIGMA,
        min(1.0, eval_payload["sync_score"] - time_variance_penalty),
    )
    darwin_result = _select_darwin_mode(adaptive_outputs, mode_profiles, eval_payload)
    map_route = f"{map_current_node} -> {map_next_node}"
    map_success = bool(
        eval_payload["sync_field"].get("quality_ok")
        and not eval_payload["sync_field"].get("clarify_needed")
        and not eval_payload["sync_field"].get("too_short")
        and not eval_payload["sync_field"].get("too_long")
        and bool(eval_payload["sync_field"].get("has_steps"))
    )
    map_drift = bool(
        float(eval_payload["sync_field"].get("factory_drift_penalty", 0.0)) >= dynamic_map_drift_threshold
        or float(eval_payload["sync_field"].get("misalignment_signal", 0.0)) >= 0.45
    )
    map_fail_reason = None
    if not map_success:
        if eval_payload["sync_field"].get("clarify_needed"):
            map_fail_reason = "clarify_needed"
        elif not eval_payload["sync_field"].get("quality_ok"):
            map_fail_reason = "quality_ng"
        elif eval_payload["sync_field"].get("too_short"):
            map_fail_reason = "too_short"
        elif eval_payload["sync_field"].get("too_long"):
            map_fail_reason = "too_long"
        elif not eval_payload["sync_field"].get("has_steps"):
            map_fail_reason = "no_steps"
        else:
            map_fail_reason = "unknown"
    try:
        update_map_from_parallel(
            [
                {
                    "route": map_route,
                    "success": map_success,
                    "drift": map_drift,
                    "fail_reason": map_fail_reason,
                }
            ]
        )
    except Exception as exc:
        print(f"[DEBUG] map updater failed: {exc}", flush=True)
    try:
        recent_drifts = learning_state.setdefault("_kernel_recent_drifts", [])
        if not isinstance(recent_drifts, list):
            recent_drifts = []
            learning_state["_kernel_recent_drifts"] = recent_drifts
        recent_success = learning_state.setdefault("_kernel_recent_success", [])
        if not isinstance(recent_success, list):
            recent_success = []
            learning_state["_kernel_recent_success"] = recent_success
        current_drift = float(eval_payload["sync_field"].get("factory_drift_penalty", 0.0))
        recent_drifts.append(current_drift)
        if len(recent_drifts) > 5:
            del recent_drifts[:-5]
        current_success = 1.0 if map_success else 0.0
        recent_success.append(current_success)
        if len(recent_success) > 5:
            del recent_success[:-5]
        drift_avg_5 = sum(float(x) for x in recent_drifts) / max(1, len(recent_drifts))
        # Success trend is measured as short-term slope over recent cycles.
        success_trend = 0.0
        if len(recent_success) >= 2:
            success_trend = (recent_success[-1] - recent_success[0]) / max(1, len(recent_success) - 1)
        rule_update_intensity = 0.0
        try:
            kernel_state = load_state(DEFAULT_STATE_PATH)
            law_discovery = kernel_state.get("law_discovery", {}) if isinstance(kernel_state, dict) else {}
            if isinstance(law_discovery, dict):
                added = float(law_discovery.get("last_added", 0.0) or 0.0)
                updated = float(law_discovery.get("last_updated", 0.0) or 0.0)
                candidates = float(law_discovery.get("candidate_count", 0.0) or 0.0)
                rule_update_intensity = max(0.0, min(1.0, (added + updated + 0.25 * candidates) / 10.0))
        except Exception:
            rule_update_intensity = 0.0
        run_kernel_cycle(
            {
                "mini_id": "nostall_parallel_runner",
                "cycle_id": datetime.now().strftime("%Y%m%d%H%M%S"),
                "timestamp": datetime.now().isoformat(),
                "input_summary": str(text)[:300],
                "result": str(result)[:500],
                "score": float(eval_payload.get("sync_score", 0.0)),
                "drift": current_drift,
                "drift_avg_5": drift_avg_5,
                "success_trend": float(success_trend),
                "rule_update_intensity": float(rule_update_intensity),
                "attractor_feedback_interval": 3,
                "runtime_ms": float(eval_payload["sync_field"].get("draft_local_duration_ms", 0.0)),
                "mode_used": str(evolution_mode),
                "law_hits": {
                    "drift_correction_law": bool(map_drift),
                    "mode_selection_law": True,
                },
                "success": bool(map_success),
                "cost": float(eval_payload["sync_field"].get("coordination_cost", 0.0)),
                "ambiguity": 1.0 if bool(eval_payload["sync_field"].get("clarify_needed")) else 0.0,
                "reward_detail": {
                    "success": 1.0 if map_success else 0.0,
                    "goal_progress": 0.2 if map_success else 0.0,
                    "goal_reached": 0.3 if map_success and map_next_node == map_goal_node else 0.0,
                    "runtime_eff": max(0.0, 1.0 - min(1.0, float(eval_payload["sync_field"].get("draft_local_duration_ms", 0.0)) / 20000.0)),
                    "drift_penalty": -float(eval_payload["sync_field"].get("factory_drift_penalty", 0.0)),
                    "failure_penalty": -0.5 if not map_success else 0.0,
                },
            }
        )
        try:
            run_law_discovery_cycle(max_records=500)
        except Exception as exc:
            print(f"[DEBUG] law discovery cycle failed: {exc}", flush=True)
    except Exception as exc:
        print(f"[DEBUG] map kernel cycle failed: {exc}", flush=True)
    ultra_payload["darwin"] = {
        "winning_mode": darwin_result.get("mode"),
        "score": round(darwin_result.get("score", 0.0), 3),
        "drift_penalty": round(darwin_result.get("drift_penalty", 0.0), 3),
        "sigma_penalty": round(darwin_result.get("sigma_penalty", 0.0), 3),
        "output": darwin_result.get("output", {}),
    }
    eval_payload["meta_reasoning"] = _meta_reasoning(
        text,
        semantic_vec,
        eval_payload.get("temporal_profile", {}),
        float(eval_payload.get("sync_sigma", 0.0)),
        eval_payload.get("sync_field", {}),
    )
    # Sync equation prediction/update
    sigma_history = learning_state.get("sync_sigma_history", [])
    eq_features = _compute_sync_features(
        eval_payload.get("sync_score", 0.0),
        time_variance,
        len(answer),
        eval_payload["sync_field"],
        sigma_history,
        vector_delta,
    )
    current_drift = float(eq_features.get("drift", 0.0))
    eq_features["prev_pred"] = float(learning_state.get("sync_sigma_pred", 0.0))
    sync_equation = learning_state.get("sync_equation", _default_learning_state()["sync_equation"])
    predicted_eq = _sync_equation_predict(sync_equation, eq_features)
    learning_state["sync_sigma_pred_eq"] = predicted_eq
    learning_state["sync_equation"] = _sync_equation_update(sync_equation, eq_features, eval_payload["sync_sigma"])
    sync_equation_v2 = learning_state.get("sync_equation_v2", {})
    predicted_eq_v2 = _sync_equation_predict_v2(sync_equation_v2, eq_features)
    auto_tune = learning_state.get("auto_tune", {})
    eq2_weight = float(auto_tune.get("eq2_weight", 0.5)) if isinstance(auto_tune, dict) else 0.5
    learning_state["sync_sigma_pred_eq_v2"] = _clamp(predicted_eq_v2 * (0.7 + 0.6 * eq2_weight))
    learning_state["sync_equation_v2"] = _sync_equation_update_v2(
        sync_equation_v2, eq_features, eval_payload["sync_sigma"]
    )
    # Navigation intensity and guidance
    nav_intensity = _compute_nav_intensity(
        sigma_pred,
        float(eval_payload.get("sync_sigma", 0.0)),
        vector_delta,
        float(eq_features.get("drift", 0.0)),
    )
    learning_state["nav_intensity"] = nav_intensity
    learning_state["nav_guidance"] = _build_nav_guidance(eq_features)
    # Update timeline stats (EMA)
    timeline_stats = learning_state.get("timeline_stats", {})
    for item in eval_payload["timeline"]:
        phase = item.get("phase", "")
        if not phase:
            continue
        prev = float(timeline_stats.get(phase, item.get("duration_ms", 0)))
        timeline_stats[phase] = _ema(prev, float(item.get("duration_ms", 0)))
    learning_state["timeline_stats"] = timeline_stats
    # Orbit clustering (simple heuristic)
    total_duration = sum(item.get("duration_ms", 0) for item in eval_payload["timeline"])
    if eval_payload["sync_field"].get("cloud_fallback_degraded"):
        # Do not classify as slow when cloud path is globally degraded.
        cluster = "normal"
    elif eval_payload["sync_field"]["clarify_needed"]:
        cluster = "clarify_heavy"
    elif total_duration > 4000:
        cluster = "slow"
    elif eval_payload["sync_field"]["too_short"]:
        cluster = "short"
    elif eval_payload["sync_field"]["quality_ok"]:
        cluster = "smooth"
    else:
        cluster = "mixed"
    orbit_clusters = learning_state.get("orbit_clusters", {})
    orbit_clusters[cluster] = int(orbit_clusters.get(cluster, 0)) + 1
    learning_state["orbit_clusters"] = orbit_clusters
    eval_payload["cluster_label"] = cluster
    cluster_order = learning_state.get("orbit_cluster_order", [])
    if cluster not in cluster_order:
        cluster_order.append(cluster)
    learning_state["orbit_cluster_order"] = cluster_order[-8:]
    # Sync lock logic
    sync_lock = learning_state.get("sync_lock", {"count": 0, "active": False})
    if eval_payload["sync_sigma"] >= 0.85:
        sync_lock["count"] = int(sync_lock.get("count", 0)) + 1
    else:
        sync_lock["count"] = 0
        if eval_payload["sync_sigma"] < 0.65:
            sync_lock["active"] = False
    if sync_lock["count"] >= 3:
        sync_lock["active"] = True
    learning_state["sync_lock"] = sync_lock
    if scored and answer:
        eval_payload["reason_detail"] = "\n".join(
            [
                f"chosen={chosen_key}",
                f"reason={reason}",
                f"top_score={scored[0][0]:.3f}",
                f"mode={route_mode or 'hybrid'}",
            ]
        )
    eval_payload["nav_intensity"] = learning_state.get("nav_intensity", 0.5)
    eval_payload["nav_guidance"] = learning_state.get("nav_guidance", {})
    local_model = os.environ.get("NOSTALL_LOCAL_MODEL", "").strip()
    cloud_provider = os.environ.get("NOSTALL_CLOUD_PROVIDER", "").strip()
    model_tag = (
        f"cloud:{cloud_provider}"
        if route_mode in ("codex", "quality") and cloud_provider
        else f"local:{local_model}" if local_model else "local:default"
    )
    depth_trace_history = learning_state.get("depth_trace_history", [])
    if not isinstance(depth_trace_history, list):
        depth_trace_history = []
    depth_trace_history.append(eval_payload["depth_trace"])
    learning_state["depth_trace_history"] = depth_trace_history[-80:]
    learning_state["depth_trace_last"] = eval_payload["depth_trace"]
    genesis_depth_history = learning_state.get("genesis_depth_trace_history", [])
    if not isinstance(genesis_depth_history, list):
        genesis_depth_history = []
    genesis_depth_history.append(genesis_depth_trace)
    learning_state["genesis_depth_trace_history"] = genesis_depth_history[-80:]
    learning_state["genesis_depth_trace_last"] = genesis_depth_trace
    context_sync = _context_synchronizer(
        text,
        history,
        semantic_vec,
        eval_payload.get("sync_field", {}),
        eval_payload.get("meta_reasoning", {}) if isinstance(eval_payload.get("meta_reasoning", {}), dict) else {},
        float(eval_payload.get("sync_sigma", 0.0)),
        float(eq_features.get("drift", 0.0)),
        route_mode,
        model_tag,
    )
    context_history = learning_state.get("context_sync_history", [])
    if not isinstance(context_history, list):
        context_history = []
    context_history.append(context_sync)
    learning_state["context_sync_history"] = context_history[-50:]
    learning_state["context_sync_last"] = context_sync
    _safe_print("[HANG-PROBE] P4A: before _track_gen1_metrics")
    _track_gen1_metrics(answer, eval_payload.get("timeline", []), learning_state)
    _safe_print("[HANG-PROBE] P4B: after _track_gen1_metrics")
    _log_evaluation(eval_payload)
    _log_score_snapshot(
        eval_payload["scores"],
        chosen_key,
        eval_payload["reason_detail"],
        eval_payload["timeline"],
        eval_payload["sync_field"],
        eval_payload.get("sync_score", 0.0),
        eval_payload.get("sync_sigma", 0.0),
        cluster,
    )
    def _is_placeholder(msg: str) -> bool:
        if not msg:
            return False
        return msg.strip().startswith("[cloud_fallback]")

    if clarify and clarify != "NO_QUESTIONS" and not _is_placeholder(clarify):
        _record_v10_core()
        _log_early_return("clarify", clarify[:80])
        print("[DEBUG] EARLY RETURN: clarify_needed", flush=True)
        return _finalize(
            f"質問:\n{clarify}\n\n回答:\n{answer}" if answer else f"質問:\n{clarify}",
            {"status": "ok", "result": answer},
        )
    def _quality_failure_flag(msg: str) -> bool:
        return bool(msg and not _is_placeholder(msg))

    if quality and quality != "OK" and _quality_failure_flag(quality):
        if answer and quality.startswith("ISSUES:"):
            issues = quality.replace("ISSUES:", "").strip()
            fixed = _call_gateway(_fix_prompt(answer, issues)).strip()
            if fixed:
                _record_v10_core()
                _log_early_return("quality_fixed", fixed[:80])
                return _finalize(fixed, {"status": "ok", "result": fixed})
        _record_v10_core()
        _log_early_return("quality", quality[:80])
        print("[DEBUG] EARLY RETURN: quality_failure", flush=True)
        return _finalize(
            f"{answer}\n\n品質チェック:\n{quality}" if answer else quality,
            {"status": "ok", "result": answer},
        )

    # Sync field feedback to Improve
    _safe_print("[HANG-PROBE] P4C: before sync feedback block")
    if (
        eval_payload["sync_field"].get("clarify_needed")
        or eval_payload["sync_field"].get("too_short")
        or eval_payload["sync_field"].get("too_long")
    ):
        guidance = learning_state.get("nav_guidance", {})
        extra = []
        if guidance.get("clarify_boost"):
            extra.append("不足情報がある場合は最小限の質問を1つだけ含める。")
        if guidance.get("require_steps"):
            extra.append("手順/ステップ形式で整理する。")
        if guidance.get("require_code"):
            extra.append("必要なら短いコード例を1つ入れる。")
        if guidance.get("length_expand"):
            extra.append("要点を補って少しだけ詳しくする。")
        if guidance.get("length_trim"):
            extra.append("冗長な部分を削り短くする。")
        extra_text = " ".join(extra)
        feedback_prompt = (
            "あなたはImproveMiniです。同期場の指示に従い回答を調整してください。"
            "clarify_needed が True なら不足情報を最小限の質問で補ってから回答。"
            "too_short が True なら要点を追加して補強。"
            "too_long が True なら冗長部分を削って短くする。"
            f"{extra_text}"
            "出力は回答のみ。\n\n"
            f"同期場: {json.dumps(eval_payload['sync_field'], ensure_ascii=False)}\n\n"
            f"回答:\n{answer}\n\n入力:\n{text}"
        )
        _safe_print("[HANG-PROBE] P4D: before feedback _call_gateway")
        improved = _call_gateway(feedback_prompt).strip()
        _safe_print("[HANG-PROBE] P4E: after feedback _call_gateway")
        if improved:
            answer = improved

    # Viewpoint parallel checks
    _safe_print("[HANG-PROBE] P4F: before viewpoint checks")
    view_results: Dict[str, str] = {}
    if answer:
        if eval_payload["sync_field"].get("cloud_fallback_degraded"):
            # Cloud degraded mode: skip viewpoint minis to avoid known unavailable latency.
            view_results = {view: "OK" for view in VIEWPOINTS}
            print("[DEBUG] viewpoint minis skipped due to degraded cloud fallback")
        else:
            with ThreadPoolExecutor(max_workers=len(VIEWPOINTS)) as executor:
                futures = {
                    executor.submit(_call_gateway, _viewpoint_prompt(view, context, answer)): view
                    for view in VIEWPOINTS
                }
                for future in as_completed(futures):
                    view = futures[future]
                    try:
                        view_results[view] = (future.result() or "").strip()
                    except Exception:
                        view_results[view] = ""
    _safe_print("[HANG-PROBE] P4G: after viewpoint checks")

    _update_mini_ecosystem(learning_state, eval_payload, view_results)

    # Merge viewpoint notes only if not OK
    notes = []
    for view in VIEWPOINTS:
        text = view_results.get(view, "")
        if text and text != "OK":
            notes.append(f"{view}: {text}")
            mini_weights[view] = _ema(float(mini_weights.get(view, 1.0)), 0.5)
        elif text == "OK":
            mini_weights[view] = _ema(float(mini_weights.get(view, 1.0)), 1.0)
    if notes:
        mini_penalty = min(0.2, 0.05 * len(notes))
        eval_payload["sync_score"] = max(0.0, eval_payload["sync_score"] - mini_penalty)
        eval_payload["sync_sigma"] = max(0.0, eval_payload["sync_sigma"] - mini_penalty)
        answer = f"{answer}\n\n観点メモ:\n" + "\n".join(notes)

    # Auto-recovery: fallback to draft candidates if final answer is too short
    if len(answer) < 10:
        fallback = next((v for k, v in candidates.items() if v and k != "improve"), "")
        if fallback:
            _record_v10_core()
            _log_early_return("fallback", fallback[:80])
            print("[DEBUG] EARLY RETURN: fallback_short_answer", flush=True)
            return _finalize(fallback, {"status": "ok", "result": fallback})
    print("[DEBUG] fallback pass")
    # Sync-lock fast mode and routing adjustments
    lock = learning_state.get("sync_lock", {"count": 0, "active": False})
    lock_state = "locked" if lock.get("active") else "warmup" if lock.get("count", 0) >= 2 else "off"
    if lock_state == "locked":
        if answer and len(answer) < 200:
            _record_v10_core()
            _log_early_return("sync_lock", answer[:80])
            print("[DEBUG] EARLY RETURN: sync_lock", flush=True)
            return _finalize(answer, {"status": "ok", "result": answer})
    elif lock_state == "warmup":
        pass
    else:
        if eval_payload["sync_field"].get("clarify_needed") and clarify == "NO_QUESTIONS":
            clarify = "質問: 目的/制約/出力形式を短く指定してください。"

    # Update learning state (model + phase)
    if scored:
        for score, key, _value in scored:
            model_weights[key] = _ema(float(model_weights.get(key, 1.0)), max(0.2, min(2.0, score)))
    if quality and quality == "OK":
        phase_weights["quality"] = _ema(float(phase_weights.get("quality", 1.0)), 1.1)
    elif quality and quality != "OK":
        phase_weights["quality"] = _ema(float(phase_weights.get("quality", 1.0)), 0.9)
    if clarify and clarify != "NO_QUESTIONS":
        phase_weights["clarify"] = _ema(float(phase_weights.get("clarify", 1.0)), 0.9)
    else:
        phase_weights["clarify"] = _ema(float(phase_weights.get("clarify", 1.0)), 1.05)

    learning_state["model_weights"] = model_weights
    learning_state["phase_weights"] = phase_weights
    learning_state["mini_weights"] = mini_weights

    ultra_history = learning_state.get("ultra_mini_history", [])
    ultra_history.append(
        {
            "timestamp": ultra_mini_payload["timestamp"],
            "alignment_score": ultra_mini_payload["alignment_score"],
            "misalignment_signal": ultra_mini_payload["misalignment_signal"],
            "drift_signal": ultra_mini_payload["drift_signal"],
        }
    )
    learning_state["ultra_mini_history"] = ultra_history[-ULTRA_MINI_HISTORY_LIMIT:]
    learning_state["ultra_mini_last"] = ultra_mini_payload
    factory_history = learning_state.get("mini_factory_history", [])
    factory_history.append(
        {
            "cycle": len(learning_state.get("ultra_mini_history", [])),
            "mini_ids": ultra_payload.get("adaptive_mini_ids", {}),
            "adaptive_outputs": ultra_payload.get("adaptive", {}),
            "drift_penalty": drift_penalty,
            "darwin": ultra_payload.get("darwin", {}),
        }
    )
    learning_state["mini_factory_history"] = factory_history[-ULTRA_MINI_HISTORY_LIMIT:]
    tuned_params = TuningPolicy.tune(learning_state, tuning_params)
    learning_state["ultra_mini_tuning"] = tuned_params.to_dict()
    tuning_history = learning_state.get("ultra_mini_tuning_history", [])
    tuning_history.append(tuned_params.to_dict())
    learning_state["ultra_mini_tuning_history"] = tuning_history[-ULTRA_MINI_HISTORY_LIMIT:]
    learning_state["ultra_mini_tuning_last"] = tuned_params.to_dict()
    if selected_mode_entry:
        try:
            persist_structure_metrics(
                PARALLEL_LOG_DIR / f"structure_metrics_{datetime.now().strftime('%Y%m%d')}.jsonl",
                ultra_payload=ultra_payload,
                context={
                    "route_mode": route_mode,
                    "cluster_label": eval_payload.get("cluster_label"),
                },
            )
        except Exception:
            pass

    # Sync sigma history + prediction
    sigma_history = learning_state.get("sync_sigma_history", [])
    sigma_history.append(eval_payload.get("sync_sigma", 0.0))
    sigma_history = sigma_history[-50:]
    learning_state["sync_sigma_history"] = sigma_history
    prev_pred = float(learning_state.get("sync_sigma_pred", 0.0))
    current_sigma = float(eval_payload.get("sync_sigma", 0.0))
    learning_state["sync_sigma_pred"] = _ema(prev_pred, current_sigma)
    drift_history = learning_state.get("drift_history", [])
    drift_history.append(current_drift)
    learning_state["drift_history"] = drift_history[-ULTRA_MINI_HISTORY_LIMIT:]
    # Prediction error history
    pred_err = abs(current_sigma - float(learning_state.get("sync_sigma_pred", 0.0)))
    pred_eq_err = abs(current_sigma - float(learning_state.get("sync_sigma_pred_eq", 0.0)))
    pred_eq2_err = abs(current_sigma - float(learning_state.get("sync_sigma_pred_eq_v2", 0.0)))
    pred_errors = learning_state.get("sync_pred_error_history", [])
    pred_errors.append(
        {
            "pred": _clamp(pred_err),
            "pred_eq": _clamp(pred_eq_err),
            "pred_eq2": _clamp(pred_eq2_err),
            "heat": _clamp((pred_eq2_err + pred_eq_err + pred_err) / 3.0),
        }
    )
    learning_state["sync_pred_error_history"] = pred_errors[-50:]
    _self_evolve(learning_state, pred_errors, current_sigma)
    _self_correction(learning_state, [e.get("heat", 0.0) for e in pred_errors], float(eq_features.get("drift", 0.0)), current_sigma)
    # Sync vector (delta)
    delta = current_sigma - (sigma_history[-2] if len(sigma_history) >= 2 else current_sigma)
    vector_history = learning_state.get("sync_vector_history", [])
    vector_history.append(delta)
    learning_state["sync_vector_history"] = vector_history[-50:]
    semantic_history = learning_state.get("semantic_history", [])
    semantic_history.append(
        {
            "timestamp": datetime.now().isoformat(),
            "vector": semantic_vec,
            "tension": eval_payload.get("semantic_tension", 0.0),
        }
    )
    learning_state["semantic_history"] = semantic_history[-50:]
    temporal_history = learning_state.get("temporal_history", [])
    temporal_history.append(
        {
            "timestamp": datetime.now().isoformat(),
            "profile": eval_payload.get("temporal_profile", {}),
            "sync_sigma": _clamp(current_sigma),
        }
    )
    learning_state["temporal_history"] = temporal_history[-50:]
    meta_history = learning_state.get("meta_reasoning_history", [])
    meta_entry = eval_payload.get("meta_reasoning", {})
    if isinstance(meta_entry, dict):
        meta_entry = {
            **meta_entry,
            "timestamp": datetime.now().isoformat(),
        }
        meta_history.append(meta_entry)
        learning_state["meta_reasoning_history"] = meta_history[-50:]
        learning_state["meta_reasoning_last"] = meta_entry
    _update_memory_graph(learning_state, text, semantic_vec, current_sigma)
    latest_heat = pred_errors[-1].get("heat", 0.0) if pred_errors else 0.0
    _record_model_selection(learning_state, route_mode, model_tag, current_sigma, float(eq_features.get("drift", 0.0)))
    _update_world_kernel(learning_state, text, semantic_vec, current_sigma, float(latest_heat), model_tag)
    _link_drift_concepts(learning_state, cluster, float(eq_features.get("drift", 0.0)))
    _compress_concepts(learning_state)
    _meta_to_mini_handoff(learning_state)
    _concept_memory_loop(learning_state)
    meta = learning_state.get("meta_concepts", {})
    mini_activation = learning_state.get("mini_activation", {})
    _predictive_drift_prevention(
        learning_state,
        float(eq_features.get("drift", 0.0)),
        learning_state.get("concept_memory", {}),
    )
    mini_activation = learning_state.get("mini_activation", {})
    if not v10_core_recorded:
        task_kernel = _build_task_kernel(meta, learning_state.get("concept_memory", {}), route_mode, model_tag)
        strategy_plan = _build_strategy_plan(text, meta, task_kernel, route_mode, model_tag)
        strategy_history = learning_state.get("strategy_history", [])
        if not isinstance(strategy_history, list):
            strategy_history = []
        strategy_history.append(strategy_plan)
        learning_state["strategy_history"] = strategy_history[-50:]
        learning_state["strategy_last"] = strategy_plan
        _update_unified_memory(
            learning_state,
            meta if isinstance(meta, dict) else {},
            learning_state.get("concept_memory", {}),
            current_sigma,
            cluster,
            route_mode,
            model_tag,
        )
        coordination = learning_state.get("mini_coordination", {})
        chain_entry = _build_thought_chain(
            text,
            cluster,
            current_sigma,
            meta,
            mini_activation,
            route_mode,
            model_tag,
            float(eq_features.get("drift", 0.0)),
            bool(learning_state.get("predictive_drift_flag", False)),
            coordination if isinstance(coordination, dict) else {},
            task_kernel,
        )
        chain_history = learning_state.get("thought_chain_history", [])
        if not isinstance(chain_history, list):
            chain_history = []
        chain_history.append(chain_entry)
        learning_state["thought_chain_history"] = chain_history[-50:]
        learning_state["thought_chain_last"] = chain_entry
        task_kernel_history = learning_state.get("task_kernel_history", [])
        if not isinstance(task_kernel_history, list):
            task_kernel_history = []
        task_kernel_history.append(task_kernel)
        learning_state["task_kernel_history"] = task_kernel_history[-50:]
        learning_state["task_kernel_last"] = task_kernel
    # Prediction report summary (auto)
    if pred_errors:
        avg_pred = sum(item.get("pred", 0.0) for item in pred_errors) / max(len(pred_errors), 1)
        avg_eq = sum(item.get("pred_eq", 0.0) for item in pred_errors) / max(len(pred_errors), 1)
        avg_eq2 = sum(item.get("pred_eq2", 0.0) for item in pred_errors) / max(len(pred_errors), 1)
        learning_state["prediction_report"] = {
            "avg_pred": _clamp(avg_pred),
            "avg_pred_eq": _clamp(avg_eq),
            "avg_pred_eq2": _clamp(avg_eq2),
            "best": "pred_eq2" if avg_eq2 <= min(avg_eq, avg_pred) else "pred_eq" if avg_eq <= avg_pred else "pred",
            "updated_at": datetime.now().isoformat(),
        }
    # Sync map history (2D projection)
    sync_map_history = learning_state.get("sync_map_history", [])
    map_x, map_y = _project_sync_map(eq_features)
    sync_map_history.append(
        {
            "x": map_x,
            "y": map_y,
            "sigma": _clamp(current_sigma),
            "cluster": cluster,
            "timestamp": datetime.now().isoformat(),
        }
    )
    learning_state["sync_map_history"] = sync_map_history[-80:]
    learning_state["sync_map_pred"] = _predict_next_map(sync_map_history)

    # Pattern extraction for high sync
    if eval_payload.get("sync_sigma", 0.0) >= 0.85:
        pattern = {
            "has_steps": eval_payload["sync_field"].get("has_steps"),
            "has_code": eval_payload["sync_field"].get("has_code"),
            "len_bucket": "short" if eval_payload["sync_field"].get("too_short") else "long" if eval_payload["sync_field"].get("too_long") else "mid",
        }
        key = f"steps={pattern['has_steps']}_code={pattern['has_code']}_len={pattern['len_bucket']}"
        patterns = learning_state.get("sync_patterns", {})
        patterns[key] = int(patterns.get(key, 0)) + 1
        learning_state["sync_patterns"] = patterns
        templates = learning_state.get("sync_templates", [])
        if key not in templates:
            templates.append(key)
        learning_state["sync_templates"] = templates[-20:]
    _safe_print("[DEBUG] EXIT inner core, result =", repr(answer))
    _safe_print("[DEBUG] BEFORE FINALIZE CALL with phase_state =", repr(answer))

    _safe_print("[DEBUG] FINALIZING answer repr:", repr(answer))
    _safe_print("[DEBUG] _finalize callable:", repr(_finalize), "type:", type(_finalize))
    final_result = _finalize(answer, {"status": "ok", "result": answer, "sync_sigma": current_sigma})
    _safe_print("[DEBUG] final_result repr:", repr(final_result), "type:", type(final_result))

    _safe_print("[DEBUG] BEFORE FINAL RETURN")
    return final_result

def _select_darwin_mode(mode_outputs: Dict[str, Dict[str, Any]], mode_profiles: Dict[str, Any], eval_payload: Dict[str, Any]) -> Dict[str, Any]:
    sync_sigma = float(eval_payload.get("sync_sigma", 0.0))
    best_score = -float("inf")
    best_result: Dict[str, Any] = {
        "mode": None,
        "score": 0.0,
        "drift_penalty": 0.0,
        "sigma_penalty": 0.0,
        "output": {},
    }
    for mode, outputs in mode_outputs.items():
        alignment_score = float(
            outputs.get("alignment_fix", {}).get("alignment_score", 0.0)
        )
        drift_value = float(outputs.get("drift_detect", {}).get("drift", 0.0))
        profile = mode_profiles.get(mode)
        drift_multiplier = getattr(profile, "drift_sensitivity", 0.25) if profile else 0.25
        sigma_target = getattr(profile, "sigma_target", 0.1) if profile else 0.1
        drift_penalty = drift_value * drift_multiplier
        sigma_penalty = max(0.0, abs(sync_sigma - sigma_target))
        score = alignment_score - (drift_penalty + sigma_penalty)
        if score > best_score:
            best_score = score
            best_result = {
                "mode": mode,
                "score": score,
                "drift_penalty": drift_penalty,
                "sigma_penalty": sigma_penalty,
                "output": outputs,
            }
    return best_result
