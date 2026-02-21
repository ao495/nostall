"""Civilization -> Mini Ecosystem adapter engine (49th line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _phase_to_drift(mode: str) -> float:
    m = {
        "Stabilize": -0.20,
        "Reconstruct": 0.10,
        "Expand": 0.30,
        "PreserveCore": -0.35,
    }
    return m.get(mode, -0.10)


def build_adapter(
    structural_field: Dict[str, Any],
    behavioral: Dict[str, Any],
    feedback: Dict[str, Any],
    feedback_summary: Dict[str, Any],
    mini_source: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    field_phase = str(structural_field.get("field_phase", "Collapse"))
    behavior_phase = str(behavioral.get("behavior_phase", "Stabilize"))
    behavior_vec = behavioral.get("behavior_vector", {}) if isinstance(behavioral.get("behavior_vector"), dict) else {}
    feedback_metrics = feedback.get("feedback_metrics", {}) if isinstance(feedback.get("feedback_metrics"), dict) else {}

    feedback_confidence = _clip(
        _safe_float(feedback_metrics.get("feedback_confidence"), _safe_float(feedback_summary.get("feedback_confidence"), 0.0)),
        0.0,
        1.0,
    )
    expected_ci_shift = _clip(
        _safe_float(feedback_metrics.get("expected_ci_shift"), _safe_float(feedback_summary.get("expected_ci_shift"), 0.0)),
        0.0,
        1.0,
    )
    behavior_strength = _clip(_safe_float(behavioral.get("behavior_strength"), 0.0), 0.0, 1.0)

    civ_adaptive_coefficient = round(
        _clip(
            0.45 * feedback_confidence
            + 0.35 * expected_ci_shift
            + 0.20 * behavior_strength,
            0.0,
            1.0,
        ),
        4,
    )

    mini_count = int(_safe_float(mini_source.get("mini_count"), 8))
    if mini_count <= 0:
        mini_count = 8
    minis = [f"mini_{i+1:02d}" for i in range(mini_count)]

    base_drift = _phase_to_drift(behavior_phase)
    drift_control = round(_clip(base_drift * (0.6 + 0.8 * civ_adaptive_coefficient), -1.0, 1.0), 4)

    action_bias = {
        "signal": round(_clip(_safe_float(behavior_vec.get("signal"), 0.0) * civ_adaptive_coefficient, -1.0, 1.0), 4),
        "constraint": round(_clip(_safe_float(behavior_vec.get("constraint"), 0.0) * civ_adaptive_coefficient, -1.0, 1.0), 4),
        "delta": round(_clip(_safe_float(behavior_vec.get("delta"), 0.0) * civ_adaptive_coefficient, -1.0, 1.0), 4),
    }

    xp_gain = round(_clip(0.05 + 0.35 * feedback_confidence + 0.30 * expected_ci_shift, 0.0, 1.0), 4)
    evolution_bias = round(_clip(0.10 + 0.60 * expected_ci_shift + 0.20 * civ_adaptive_coefficient, 0.0, 1.0), 4)
    darwin_bias = {
        "survival_bonus": round(_clip(0.10 + 0.50 * feedback_confidence, 0.0, 1.0), 4),
        "mutation_pressure": round(_clip(0.10 + 0.50 * abs(action_bias["delta"]), 0.0, 1.0), 4),
        "selection_focus": "stability" if behavior_phase in {"Stabilize", "PreserveCore"} else "expansion",
    }

    mini_adjustments = []
    for mini_id in minis:
        mini_adjustments.append(
            {
                "mini_id": mini_id,
                "drift_adjust": drift_control,
                "xp_gain": xp_gain,
                "evolution_bias": evolution_bias,
                "action_bias": action_bias,
            }
        )

    output = {
        "timestamp": ts,
        "field_phase": field_phase,
        "behavior_phase": behavior_phase,
        "civ_adaptive_coefficient": civ_adaptive_coefficient,
        "civilization_influence_strength": round(_clip((feedback_confidence + expected_ci_shift + civ_adaptive_coefficient) / 3.0, 0.0, 1.0), 4),
        "mini_count": mini_count,
        "mini_drift_control": drift_control,
        "mini_action_bias": action_bias,
        "mini_xp_gain": xp_gain,
        "mini_evolution_bias": evolution_bias,
        "darwin_bias": darwin_bias,
        "mini_adjustments": mini_adjustments,
    }
    summary = {
        "field_phase": field_phase,
        "behavior_phase": behavior_phase,
        "civilization_influence_strength": output["civilization_influence_strength"],
        "civ_adaptive_coefficient": civ_adaptive_coefficient,
        "mini_count": mini_count,
        "dominant_bias_axis": max(action_bias, key=lambda k: abs(action_bias[k])) if action_bias else "",
    }
    history_row = {
        "timestamp": ts,
        "field_phase": field_phase,
        "behavior_phase": behavior_phase,
        "civilization_influence_strength": output["civilization_influence_strength"],
        "mini_drift_control": drift_control,
        "mini_xp_gain": xp_gain,
        "mini_evolution_bias": evolution_bias,
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization -> Mini adapter engine.")
    parser.add_argument("--civilization-structural-field-json", default="no_stall/research/civilization_structural_field.json")
    parser.add_argument("--civilization-behavioral-dynamics-json", default="no_stall/research/civilization_behavioral_dynamics.json")
    parser.add_argument("--civilization-behavior-evolution-feedback-json", default="no_stall/research/civilization_behavior_evolution_feedback.json")
    parser.add_argument("--civilization-behavior-evolution-feedback-summary-json", default="no_stall/research/civilization_behavior_evolution_feedback_summary.json")
    parser.add_argument("--mini-source-json", default="no_stall/research/mini_ecosystem_state.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_mini_adapter.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_mini_adapter_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_mini_adapter_history.jsonl")
    args = parser.parse_args()

    rows = build_adapter(
        structural_field=_read_json(Path(args.civilization_structural_field_json)),
        behavioral=_read_json(Path(args.civilization_behavioral_dynamics_json)),
        feedback=_read_json(Path(args.civilization_behavior_evolution_feedback_json)),
        feedback_summary=_read_json(Path(args.civilization_behavior_evolution_feedback_summary_json)),
        mini_source=_read_json(Path(args.mini_source_json)),
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.output_summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_mini_adapter_json={p_out}")
    print(f"civilization_mini_adapter_summary_json={p_summary}")
    print(f"civilization_mini_adapter_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
