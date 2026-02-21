from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any, Dict, List


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _extract_eq_delta(learning_state: Dict[str, Any]) -> Dict[str, float]:
    sync_history = learning_state.get("sync_map_history", [])
    if not isinstance(sync_history, list) or len(sync_history) < 2:
        return {"density": 0.0, "resonance": 0.0, "curvature": 0.0, "drift": 0.0, "mini_diff": 0.0}

    prev = sync_history[-2] or {}
    curr = sync_history[-1] or {}
    delta_x = _safe_float(curr.get("x")) - _safe_float(prev.get("x"))
    delta_y = _safe_float(curr.get("y")) - _safe_float(prev.get("y"))
    delta_sigma = _safe_float(curr.get("sigma")) - _safe_float(prev.get("sigma"))

    return {
        "density": round(delta_x, 6),
        "resonance": round(delta_y, 6),
        "curvature": round(delta_sigma, 6),
        "drift": round((abs(delta_x) + abs(delta_y) + abs(delta_sigma)) / 3.0, 6),
        "mini_diff": round(abs(delta_x - delta_y), 6),
    }


def enrich_edges(
    edges: List[Dict[str, Any]],
    eq_delta: Dict[str, Any],
    prediction: Dict[str, Any],
    gate: float,
) -> List[Dict[str, Any]]:
    """
    Add per-edge metadata.
    - weight: 0..1 (line width)
    - drift: -1..1 (line color)
    - confidence: 0..1 (blink threshold)
    """

    dd = _safe_float(eq_delta.get("density", eq_delta.get("d_density", 0.0)), 0.0)
    dr = _safe_float(eq_delta.get("drift", eq_delta.get("d_drift", 0.0)), 0.0)

    conf_g = prediction.get("certainty", prediction.get("confidence", None))
    if conf_g is None:
        conf_g = _clamp((_safe_float(gate, 0.6) - 0.4) / 0.5, 0.0, 1.0)
    conf_g = _clamp(_safe_float(conf_g, 0.5), 0.0, 1.0)

    base_w = _clamp(abs(dd), 0.0, 1.0)
    type_mul = {
        "eq->prediction": 1.00,
        "prediction->weights": 0.90,
        "eq->weights": 1.15,
        "weights->decision": 1.00,
        "decision->gate": 1.25,
        "gate->outcome": 1.10,
    }

    out: List[Dict[str, Any]] = []
    for edge in edges or []:
        etype = str(edge.get("type", "") or "").strip()
        mul = float(type_mul.get(etype, 1.0))

        e2 = dict(edge)
        if "weight" not in e2:
            e2["weight"] = _clamp(base_w * mul, 0.0, 1.0)
        if "drift" not in e2:
            e2["drift"] = _clamp(dr, -1.0, 1.0)
        if "confidence" not in e2:
            c = conf_g * (0.9 if "prediction" in etype else 1.0)
            e2["confidence"] = _clamp(c, 0.0, 1.0)
        out.append(e2)
    return out


def build_chain_payload(base_dir: Path) -> Dict[str, Any]:
    state_path = base_dir / "state" / "learning_state.json"
    latest_path = base_dir / "parallel_logs" / "parallel_latest.json"
    chain_path = base_dir / "state" / "delta_link_chain.json"

    learning_state = _load_json(state_path, {})
    latest = _load_json(latest_path, {})

    eq_delta = _extract_eq_delta(learning_state)
    gate = _safe_float(learning_state.get("gate_level", 0.65), 0.65)

    prediction = {
        "confidence": _clamp(_safe_float((latest.get("sync_score", 0.0)), 0.0), 0.0, 1.0),
        "certainty": _clamp(_safe_float((latest.get("sync_sigma", 0.0)), 0.0), 0.0, 1.0),
    }

    chosen_model = str(latest.get("chosen", "unknown") or "unknown")
    mini_activation = learning_state.get("mini_activation", {})
    if isinstance(mini_activation, dict):
        chosen_minis = [name for name, active in mini_activation.items() if bool(active)]
    else:
        chosen_minis = []

    outcome = {
        "success": bool(latest.get("scores")),
        "delta_score": _safe_float(latest.get("sync_score", 0.0), 0.0),
        "cluster_label": str(latest.get("cluster_label", "")),
    }

    nodes: List[Dict[str, Any]] = [
        {"id": "eq_delta", "type": "equation", "label": "CreativeEquation Δ", "metrics": eq_delta},
        {"id": "future_pred", "type": "prediction", "label": "Prediction", "metrics": prediction},
        {"id": "weight_shift", "type": "weights", "label": "Weight Shift", "metrics": {"model": chosen_model}},
        {"id": "model_choice", "type": "decision", "label": "Model Choice", "metrics": {"chosen": chosen_model}},
        {"id": "mini_choice", "type": "decision", "label": "Mini Choice", "metrics": {"chosen": chosen_minis}},
        {"id": "gate", "type": "gate", "label": "Gate", "metrics": {"level": gate}},
        {"id": "outcome", "type": "outcome", "label": "Outcome", "metrics": outcome},
    ]

    edges: List[Dict[str, Any]] = [
        {"from": "eq_delta", "to": "future_pred", "type": "eq->prediction"},
        {"from": "future_pred", "to": "weight_shift", "type": "prediction->weights"},
        {"from": "eq_delta", "to": "weight_shift", "type": "eq->weights"},
        {"from": "weight_shift", "to": "model_choice", "type": "weights->decision"},
        {"from": "weight_shift", "to": "mini_choice", "type": "weights->decision"},
        {"from": "model_choice", "to": "gate", "type": "decision->gate"},
        {"from": "mini_choice", "to": "gate", "type": "decision->gate"},
        {"from": "gate", "to": "outcome", "type": "gate->outcome"},
    ]

    edges = enrich_edges(edges, eq_delta=eq_delta, prediction=prediction, gate=gate)

    payload = {
        "gen_id": int(len(learning_state.get("flow_delta_history", [])) or 0),
        "updated_at": int(datetime.now().timestamp()),
        "eq_delta": eq_delta,
        "prediction": prediction,
        "gate": gate,
        "nodes": nodes,
        "edges": edges,
    }

    chain_path.parent.mkdir(parents=True, exist_ok=True)
    chain_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def load_chain(base_dir: Path) -> Dict[str, Any]:
    chain_path = base_dir / "state" / "delta_link_chain.json"
    return _load_json(chain_path, {})
