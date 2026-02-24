"""
Drift Forecast v0.1
文明の未来ドリフト予測エンジン（最小仕様）
"""
import json
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
from typing import List, Dict

# 入力データ例（history: 14〜30日分）
# [
#   { drift_final, drift_initial, refine_iterations, drift_delta, zero_stability, ... },
#   ...
# ]
def weighted_avg(values: List[float], weights: List[float]) -> float:
    values = np.array(values)
    weights = np.array(weights)
    return float(np.sum(values * weights) / np.sum(weights))

def forecast_drift(history: List[Dict]) -> Dict:
    # 最新3日分を抽出
    last_3 = history[-3:] if len(history) >= 3 else history
    drift_final = [d.get('drift_final', 0.0) for d in last_3]
    refine_iterations = [d.get('refine_iterations', 0.0) for d in last_3]
    drift_ratio = [d.get('drift_ratio', 0.0) for d in last_3]
    zero_stability = [d.get('zero_stability', 0.0) for d in last_3]

    # 重み付け平均（仕様通り）
    drift_score = weighted_avg([
        np.mean(drift_final),
        np.mean(refine_iterations) * 0.1,
        np.mean(drift_ratio) * 0.3,
        np.mean(zero_stability) * -0.4
    ], [1, 1, 1, 1])

    # delta傾向から補正
    drift_delta = [d.get('drift_delta', 0.0) for d in last_3]
    delta_trend = np.mean(drift_delta)
    drift_score += delta_trend * 0.2

    # 信頼度（history長・安定度で算出）
    confidence = min(1.0, 0.5 + 0.02 * len(history) + 0.2 * np.mean(zero_stability))


    # Apply persistent bias correction learned from feedback
    try:
        st = _load_model_state()
        bias = float(st.get("bias_correction", 0.0))
    except Exception:
        bias = 0.0
    # incorporate law-based bias (if PoC law vector available)
    try:
        law_bias = _load_law_bias()
    except Exception:
        law_bias = 0.0
    # bias is average(actual - forecast); to correct, add bias to forecast
    # dampen factor to avoid over-correction; law_bias has smaller influence
    correction_weight = 0.6
    drift_score = drift_score + bias * correction_weight + law_bias * 0.5
    # clamp to sensible range
    drift_score = max(0.0, min(1.0, float(drift_score)))

    # リスクレベル判定（補正後）
    if drift_score > 0.5:
        risk_level = 'high'
    elif drift_score > 0.2:
        risk_level = 'med'
    else:
        risk_level = 'low'

    # 推奨モード
    if risk_level == 'high':
        recommended_mode = 'rigid'
        recommended_heal_factor = 1.5
    elif risk_level == 'med':
        recommended_mode = 'stable'
        recommended_heal_factor = 1.2
    else:
        recommended_mode = 'exploration'
        recommended_heal_factor = 1.0

    # Adjust heal recommendation based on recent feedback trend
    try:
        recommended_heal_factor = _adjust_recommended_heal(recommended_heal_factor)
    except Exception:
        pass

    # expose model introspection values for logging
    last_alpha_used = None
    try:
        last_alpha_used = float(st.get("last_alpha_used", None)) if isinstance(st, dict) else None
    except Exception:
        last_alpha_used = None

    return {
        'forecast_drift': round(drift_score, 3),
        'forecast_confidence': round(confidence, 3),
        'risk_level': risk_level,
        'recommended_mode': recommended_mode,
        'recommended_heal_factor': recommended_heal_factor,
        'bias_correction': float(bias) if bias is not None else 0.0,
        'law_bias': float(law_bias) if law_bias is not None else 0.0,
        'model_last_alpha': last_alpha_used,
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }


FEEDBACK_PATH = Path("no_stall/scheduler/forecast_feedback.jsonl")

# Small persistent state for online correction
MODEL_STATE_PATH = Path("no_stall/scheduler/drift_forecast_state.json")

LAW_PATH = Path("artifacts/poc_5x3_law.json")
DEFAULT_LAW_SCALE = 0.25


def _load_law_bias() -> float:
    """Load law vector summary if present and return a small bias scalar.
    Use `proj_scalar` from the PoC law JSON, clamp and scale to a safe influence range.
    """
    try:
        if not LAW_PATH.exists():
            return 0.0
        j = json.loads(LAW_PATH.read_text(encoding="utf-8"))
        ps = float(j.get("proj_scalar", 0.0))
        ps = max(-1.0, min(1.0, ps))
        return float(ps * DEFAULT_LAW_SCALE)
    except Exception:
        return 0.0


def _load_model_state() -> Dict:
    if not MODEL_STATE_PATH.exists():
        return {"bias_correction": 0.0, "ema_alpha": 0.2, "observations": 0}
    try:
        return json.loads(MODEL_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"bias_correction": 0.0, "ema_alpha": 0.2, "observations": 0}


def _save_model_state(state: Dict) -> None:
    try:
        MODEL_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        MODEL_STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception:
        return


def get_model_state() -> Dict:
    return dict(_load_model_state())


def _update_model_online(error: float) -> Dict:
    """Update simple EMA bias_correction with observed error and return new state."""
    st = _load_model_state()
    bias = float(st.get("bias_correction", 0.0))
    initial_alpha = float(st.get("ema_alpha", 0.2))
    alpha_decay = float(st.get("alpha_decay", 0.02))
    obs = int(st.get("observations", 0))
    # adaptive alpha: decrease as observations grow, but keep a floor
    min_alpha = 0.005
    max_alpha = 0.5
    adaptive_alpha = max(min_alpha, min(max_alpha, initial_alpha / (1.0 + obs * alpha_decay)))
    # compute EMA update
    new_bias = bias * (1.0 - adaptive_alpha) + error * adaptive_alpha
    st["bias_correction"] = float(new_bias)
    st["observations"] = obs + 1
    st["ema_alpha"] = float(initial_alpha)
    # store last used alpha for introspection
    st["last_alpha_used"] = float(adaptive_alpha)
    _save_model_state(st)
    return st


def ingest_feedback(feedback: Dict) -> bool:
    """Append a feedback record (forecast vs actual) for later learning.

    Expected keys: forecast_drift, forecast_confidence, recommended_heal_factor,
    drift_final, timestamp, applied_actions (optional)
    """
    try:
        FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
        with FEEDBACK_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(feedback, ensure_ascii=False) + "\n")
        # Online update: if drift_final and forecast_drift present, update simple EMA bias
        try:
            fval = feedback.get("forecast_drift")
            aval = feedback.get("drift_final")
            if fval is not None and aval is not None:
                err = float(aval) - float(fval)
                _update_model_online(err)
        except Exception:
            pass
        return True
    except Exception:
        return False


def _read_recent_feedback(n: int = 10) -> List[Dict]:
    if not FEEDBACK_PATH.exists():
        return []
    out: List[Dict] = []
    try:
        for line in FEEDBACK_PATH.read_text(encoding="utf-8").splitlines()[-n:]:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if isinstance(obj, dict):
                out.append(obj)
    except Exception:
        return []
    return out


# Simple online adjuster: if recent feedback shows systematic under/over prediction,
# nudge the recommended_heal_factor returned by `forecast_drift` when feedback exists.
def _adjust_recommended_heal(rec_heal: float) -> float:
    fb = _read_recent_feedback(12)
    if not fb:
        return rec_heal
    errs: List[float] = []
    for r in fb:
        f = r.get("forecast_drift")
        a = r.get("drift_final")
        try:
            if f is None or a is None:
                continue
            errs.append(float(a) - float(f))
        except Exception:
            continue
    if not errs:
        return rec_heal
    avg_err = float(sum(errs)) / len(errs)
    # If we under-predicted (avg_err > 0), increase heal factor slightly; opposite for over-predict
    factor = 1.0 + max(-0.5, min(0.5, avg_err * 1.5))
    new = rec_heal * (1.0 + (factor - 1.0) * 0.5)
    return max(0.6, min(2.0, float(new)))


# テスト用（historyを渡すと翌日予測を返す）
if __name__ == '__main__':
    import json
    import sys
    if len(sys.argv) > 1:
        with open(sys.argv[1], 'r', encoding='utf-8') as f:
            history = json.load(f)
    else:
        history = []
    result = forecast_drift(history)
    print(json.dumps(result, ensure_ascii=False, indent=2))
