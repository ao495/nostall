from __future__ import annotations
import time
from typing import Any, Dict, List, Tuple


def _f(x, d=0.0) -> float:
    try:
        return float(x)
    except Exception:
        return float(d)


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _pick_top(items: List[Dict[str, Any]], k: int = 3) -> List[Dict[str, Any]]:
    def score(g: Dict[str, Any]) -> float:
        conf = _clamp(_f(g.get("confidence", 0.0), 0.0), 0.0, 1.0)
        gain = _f(g.get("predicted_gain", 0.0), 0.0)
        gain01 = _clamp((gain + 1.0) / 2.0, 0.0, 1.0)
        origin = (g.get("origin") or {}).get("field_peak") or {}
        strength = _clamp(_f(origin.get("strength", 0.5), 0.5), 0.0, 1.0)
        ema = _clamp(_f(g.get("ema_score", 0.5), 0.5), 0.0, 1.0)
        ema_boost = 0.12 * ema
        return 0.58 * conf + 0.32 * gain01 + 0.10 * strength + ema_boost

    ranked = sorted(items or [], key=score, reverse=True)
    return ranked[: max(0, int(k))]


def summarize_genesis_signal(genesis_items: List[Dict[str, Any]]) -> Dict[str, Any]:
    top = _pick_top(genesis_items, k=3)
    if not top:
        return {
            "active": False,
            "best_gain": 0.0,
            "best_conf": 0.0,
            "mean_gain": 0.0,
            "mean_conf": 0.0,
            "model_bias": "balanced",
            "mini_votes": {},
            "ids": [],
        }

    gains = [_f(g.get("predicted_gain", 0.0), 0.0) for g in top]
    confs = [_clamp(_f(g.get("confidence", 0.0), 0.0), 0.0, 1.0) for g in top]
    best_i = max(range(len(top)), key=lambda i: (confs[i], gains[i]))
    best = top[best_i]

    bias_votes: Dict[str, int] = {}
    for g in top:
        b = str(g.get("model_bias", "balanced"))
        bias_votes[b] = bias_votes.get(b, 0) + 1
    model_bias = max(bias_votes.items(), key=lambda kv: kv[1])[0] if bias_votes else str(best.get("model_bias", "balanced"))

    mini_votes: Dict[str, int] = {}
    ids: List[str] = []
    for g in top:
        ids.append(str(g.get("id", "genesis_unknown")))
        minis = g.get("mini_suggestions") or []
        if isinstance(minis, list):
            for m in minis:
                ms = str(m)
                mini_votes[ms] = mini_votes.get(ms, 0) + 1

    return {
        "active": True,
        "best_gain": _f(best.get("predicted_gain", 0.0), 0.0),
        "best_conf": _clamp(_f(best.get("confidence", 0.0), 0.0), 0.0, 1.0),
        "mean_gain": sum(gains) / max(1, len(gains)),
        "mean_conf": sum(confs) / max(1, len(confs)),
        "model_bias": model_bias,
        "mini_votes": mini_votes,
        "ids": ids,
    }


def filter_fresh_genesis(genesis_items: List[Dict[str, Any]], max_age_sec: int = 1800) -> List[Dict[str, Any]]:
    """
    Keep only recent genesis items.
    """
    now = int(time.time())
    out: List[Dict[str, Any]] = []
    for g in genesis_items or []:
        ts = g.get("created_at") or g.get("timestamp") or g.get("ts")
        try:
            ts_i = int(ts)
        except Exception:
            ts_i = None

        if ts_i is None:
            continue

        # MSEC compatibility: if timestamp looks like milliseconds, convert to seconds
        if ts_i > 10_000_000_000:
            ts_i = ts_i // 1000

        if now - ts_i <= int(max_age_sec):
            out.append(g)
    return out


def mode_thresholds(mode: str) -> Dict[str, float]:
    m = (mode or "RESEARCH").upper()
    if m == "SAFE":
        return {"gain_on": 0.75, "conf_on": 0.80, "gate_step": 0.02, "mini_boost": 0.18, "model_boost": 0.15}
    if m == "FAST":
        return {"gain_on": 0.60, "conf_on": 0.55, "gate_step": 0.03, "mini_boost": 0.28, "model_boost": 0.25}
    return {"gain_on": 0.70, "conf_on": 0.70, "gate_step": 0.025, "mini_boost": 0.22, "model_boost": 0.20}


def apply_genesis_bias(
    base_mini_weights: Dict[str, float],
    base_model_weights: Dict[str, float],
    base_gate: float,
    genesis_items: List[Dict[str, Any]],
    operation_mode: str = "RESEARCH",
) -> Tuple[Dict[str, float], Dict[str, float], float, Dict[str, Any]]:
    mini = dict(base_mini_weights or {})
    model = dict(base_model_weights or {})
    gate = float(base_gate) if base_gate is not None else 0.6

    TTL_SEC = 1800
    raw_count = len(genesis_items or [])
    genesis_items = filter_fresh_genesis(genesis_items, max_age_sec=TTL_SEC)
    fresh_count = len(genesis_items)

    sig = summarize_genesis_signal(genesis_items)
    thr = mode_thresholds(operation_mode)
    rationale: Dict[str, Any] = {
        "genesis_active": sig["active"],
        "genesis_ids": sig.get("ids", []),
        "signal": sig,
        "mode": (operation_mode or "RESEARCH").upper(),
        "freshness": {"raw": raw_count, "fresh": fresh_count, "ttl_sec": TTL_SEC},
        "applied": False,
        "notes": [],
    }

    if raw_count != fresh_count:
        rationale["notes"].append(
            f"freshness filter: kept {fresh_count}/{raw_count} (ttl={TTL_SEC}s)"
        )

    if not sig["active"]:
        rationale["notes"].append("no genesis items")
        return mini, model, gate, rationale

    best_gain = float(sig["best_gain"])
    best_conf = float(sig["best_conf"])

    if not (best_gain >= thr["gain_on"] and best_conf >= thr["conf_on"]):
        rationale["notes"].append(
            f"genesis below thresholds (gain {best_gain:.2f}<{thr['gain_on']}, conf {best_conf:.2f}<{thr['conf_on']}) -> bias suppressed"
        )
        return mini, model, gate, rationale

    boost = thr["mini_boost"] * _clamp((best_gain - thr["gain_on"]) / max(1e-6, (1.0 - thr["gain_on"])), 0.0, 1.0)
    votes: Dict[str, int] = sig.get("mini_votes", {}) or {}
    if votes:
        maxv = max(votes.values()) or 1
        for mname, v in votes.items():
            add = boost * (v / maxv)
            mini[mname] = float(mini.get(mname, 1.0)) * (1.0 + add)
        rationale["notes"].append(f"mini boosted by votes (boost={boost:.3f})")

    mb = str(sig.get("model_bias", "balanced"))
    mboost = thr["model_boost"] * _clamp((best_conf - thr["conf_on"]) / max(1e-6, (1.0 - thr["conf_on"])), 0.0, 1.0)
    if mb in model:
        model[mb] = float(model.get(mb, 1.0)) * (1.0 + mboost)
        rationale["notes"].append(f"model_bias '{mb}' boosted (mboost={mboost:.3f})")
    else:
        if "balanced" in model:
            model["balanced"] = float(model.get("balanced", 1.0)) * (1.0 + 0.5 * mboost)
            rationale["notes"].append("model_bias key not found; nudged 'balanced'")

    step = thr["gate_step"] * _clamp((best_gain - thr["gain_on"]) / max(1e-6, (1.0 - thr["gain_on"])), 0.0, 1.0)
    modeU = (operation_mode or "RESEARCH").upper()
    if modeU == "SAFE":
        gate = _clamp(gate + 0.5 * step, 0.0, 1.0)
        rationale["notes"].append(f"SAFE mode: gate tightened +{0.5 * step:.3f}")
    else:
        gate = _clamp(gate - step, 0.0, 1.0)
        rationale["notes"].append(f"{modeU} mode: gate opened -{step:.3f}")

    rationale["applied"] = True
    return mini, model, gate, rationale
