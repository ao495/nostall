from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List


SensorScores = Dict[str, float]
Thresholds = Dict[str, float]
LLMCallback = Callable[[str], str]

INTERNAL_LAW_CORRECTION_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "law_consistency": {
        "prompt": "回答の一貫性を優先し、前後文脈の矛盾を排除して再構築せよ。",
        "bias": {"consistency": 0.30},
    },
    "law_goal_alignment": {
        "prompt": "長期ゴールとの整合を優先し、目的からの逸脱を修正せよ。",
        "bias": {"goal_dist": -0.20},
    },
    "law_structure_density": {
        "prompt": "構造密度を高め、必要情報を過不足なく再構成せよ。",
        "bias": {"structure": 0.25},
    },
}


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _default_law_template_path() -> Path:
    return Path(__file__).resolve().parents[1] / "laws" / "law_correction_templates.yaml"


def _deep_merge_law_templates(
    internal: Dict[str, Dict[str, Any]],
    external: Dict[str, Dict[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    merged: Dict[str, Dict[str, Any]] = {}
    keys = set(internal.keys()) | set(external.keys())
    for law in sorted(keys):
        base = dict(internal.get(law, {}) or {})
        ext = dict(external.get(law, {}) or {})
        # prompt fallback
        if "prompt" in ext and str(ext.get("prompt", "")).strip():
            base["prompt"] = str(ext["prompt"])
        # bias fallback/merge
        base_bias = dict(base.get("bias", {}) or {})
        ext_bias_raw = ext.get("bias", {}) or {}
        if isinstance(ext_bias_raw, dict):
            for k, v in ext_bias_raw.items():
                base_bias[str(k)] = _safe_float(v, _safe_float(base_bias.get(str(k), 0.0), 0.0))
        base["bias"] = base_bias
        merged[law] = base
    return merged


def _load_law_templates_from_yaml(path: Path) -> Dict[str, Dict[str, Any]]:
    try:
        import yaml  # type: ignore
    except Exception:
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    out: Dict[str, Dict[str, Any]] = {}
    for k, v in data.items():
        if isinstance(v, dict):
            out[str(k)] = dict(v)
    return out


def _load_law_templates(context: Dict[str, Any]) -> tuple[Dict[str, Dict[str, Any]], str]:
    path_raw = context.get("law_templates_path")
    path = Path(str(path_raw)) if path_raw else _default_law_template_path()
    if path.exists():
        external = _load_law_templates_from_yaml(path)
        if external:
            return (
                _deep_merge_law_templates(INTERNAL_LAW_CORRECTION_TEMPLATES, external),
                "external",
            )
    return INTERNAL_LAW_CORRECTION_TEMPLATES, "internal"


def _normalize_scores(scores: Dict[str, Any]) -> SensorScores:
    out: SensorScores = {}
    for k, v in scores.items():
        out[str(k)] = _safe_float(v, 0.0)
    return out


def _failed_sensors(scores: SensorScores, thresholds: Thresholds) -> List[str]:
    failed: List[str] = []
    for name, value in scores.items():
        if value < _safe_float(thresholds.get(name, 0.0), 0.0):
            failed.append(name)
    return sorted(failed)


def _safe_structural_field(v: Any) -> Dict[str, Any]:
    if not isinstance(v, dict):
        return {}
    active = v.get("active_nodes", []) or []
    laws = v.get("dominant_laws", []) or []
    traj = v.get("trajectory", []) or []
    if not active and not laws and not traj:
        return {}
    out = {"active_nodes": active, "dominant_laws": laws, "trajectory": traj}
    return out


def _default_structural_drift(current: Dict[str, Any], previous: Dict[str, Any]) -> float:
    if not current or not previous:
        return 0.0
    cur_nodes = set(map(str, current.get("active_nodes", []) or []))
    prev_nodes = set(map(str, previous.get("active_nodes", []) or []))
    cur_laws = set(map(str, current.get("dominant_laws", []) or []))
    prev_laws = set(map(str, previous.get("dominant_laws", []) or []))
    if not cur_nodes and not prev_nodes and not cur_laws and not prev_laws:
        return 0.0

    node_union = len(cur_nodes | prev_nodes) or 1
    law_union = len(cur_laws | prev_laws) or 1

    node_jaccard = len(cur_nodes & prev_nodes) / node_union
    law_jaccard = len(cur_laws & prev_laws) / law_union
    # 0.0 means same / stable, 1.0 means fully different.
    return max(0.0, min(1.0, 1.0 - (0.5 * node_jaccard + 0.5 * law_jaccard)))


def _safe_law_priority(v: Any) -> Dict[str, float]:
    if not isinstance(v, dict):
        return {}
    out: Dict[str, float] = {}
    for k, val in v.items():
        out[str(k)] = _safe_float(val, 1.0)
    return out


def _build_law_guidance(
    dominant_laws: List[str] | None,
    law_templates: Dict[str, Dict[str, Any]],
    law_priority: Dict[str, float] | None = None,
) -> Dict[str, Any]:
    prompts: List[str] = []
    biases: Dict[str, float] = {}
    priorities = _safe_law_priority(law_priority)

    ordered: List[tuple[int, str]] = list(enumerate([str(x) for x in (dominant_laws or [])]))
    ordered.sort(key=lambda x: (-_safe_float(priorities.get(x[1], 1.0), 1.0), x[0]))

    applied: List[str] = []
    effective_priority: Dict[str, float] = {}
    for _, law in ordered:
        tpl = law_templates.get(str(law))
        if not tpl:
            continue
        applied.append(str(law))
        p = _safe_float(priorities.get(str(law), 1.0), 1.0)
        effective_priority[str(law)] = p
        prompt = str(tpl.get("prompt", "")).strip()
        if prompt:
            prompts.append(prompt)
        for k, v in (tpl.get("bias", {}) or {}).items():
            key = str(k)
            biases[key] = biases.get(key, 0.0) + _safe_float(v, 0.0) * p
    return {
        "applied_laws": applied,
        "applied_laws_priority_order": applied,
        "priority": effective_priority,
        "prompt_block": "\n".join(prompts),
        "bias_after_priority": biases,
        "bias": biases,
    }


def _build_repair_prompt(
    *,
    original_prompt: str,
    failed: List[str],
    scores: SensorScores,
    thresholds: Thresholds,
    previous_output: str,
    structural_field: Dict[str, Any] | None = None,
    law_prompt_block: str = "",
) -> str:
    if not failed:
        return original_prompt

    lines = [
        "以下のセンサーが閾値未達です。未達項目のみを改善し、元の意図は維持してください。",
    ]
    for sensor in failed:
        lines.append(
            f"- {sensor}: {_safe_float(scores.get(sensor, 0.0), 0.0):.4f} < "
            f"{_safe_float(thresholds.get(sensor, 0.0), 0.0):.4f}"
        )
    lines.extend(
        [
            "",
            "制約:",
            "1. 未達項目以外は変更しない",
            "2. 回答を簡潔かつ整合的にする",
            "",
            "[元の指示]",
            original_prompt,
            "",
            "[直前の回答]",
            previous_output,
        ]
    )
    sf = _safe_structural_field(structural_field)
    if law_prompt_block:
        lines.extend(
            [
                "",
                "[LAW-GUIDED CORRECTION]",
                law_prompt_block,
            ]
        )
    if sf:
        lines.extend(
            [
                "",
                "[構造フィールド指針]",
                f"- active_nodes: {sf.get('active_nodes', [])}",
                f"- dominant_laws: {sf.get('dominant_laws', [])}",
                f"- trajectory: {sf.get('trajectory', [])}",
                "修正は上記構造を維持し、構造破壊を避けること。",
            ]
        )
    return "\n".join(lines)


def _next_scores_from_context(
    *,
    context: Dict[str, Any],
    output_text: str,
    previous_scores: SensorScores,
    loop: int,
) -> SensorScores:
    evaluator = context.get("sensor_evaluator")
    if not callable(evaluator):
        return previous_scores
    try:
        new_scores = evaluator(output_text, previous_scores, loop, context)
    except TypeError:
        new_scores = evaluator(output_text)  # type: ignore[misc]
    if not isinstance(new_scores, dict):
        return previous_scores
    return _normalize_scores(new_scores)


def _next_structural_field_from_context(
    *,
    context: Dict[str, Any],
    output_text: str,
    previous_structural_field: Dict[str, Any],
    loop: int,
) -> Dict[str, Any]:
    evaluator = context.get("structural_field_evaluator")
    if not callable(evaluator):
        return previous_structural_field
    try:
        out = evaluator(output_text, previous_structural_field, loop, context)
    except TypeError:
        out = evaluator(output_text)  # type: ignore[misc]
    return _safe_structural_field(out)


def _compute_structural_drift(
    *,
    context: Dict[str, Any],
    current: Dict[str, Any],
    previous: Dict[str, Any],
    loop: int,
) -> float:
    evaluator = context.get("structural_drift_evaluator")
    if callable(evaluator):
        try:
            value = evaluator(current, previous, loop, context)
        except TypeError:
            value = evaluator(current, previous)  # type: ignore[misc]
        return _safe_float(value, 0.0)
    return _safe_float(_default_structural_drift(current, previous), 0.0)


def recover_reasoning(
    prompt: str,
    sensor_scores: dict,
    thresholds: dict,
    llm_callback: LLMCallback,
    max_loops: int = 3,
    context: dict | None = None,
) -> dict:
    """
    揺らぎのある推論を、センサー閾値に収束するまで再推論で補正する。

    max_loops:
      - 0: 補正なし
      - 1..n: 最大補正回数
      - -1: 無限モード（context["max_unbounded_loops"] で安全上限、既定12）
    """

    ctx = dict(context or {})
    thresholds_n = _normalize_scores(thresholds or {})
    scores = _normalize_scores(sensor_scores or {})
    struct_threshold = _safe_float(ctx.get("struct_threshold", 0.10), 0.10)
    hard_cap = int(ctx.get("max_unbounded_loops", 12))
    hard_cap = max(1, hard_cap)
    structural_field = _safe_structural_field(ctx.get("structural_field", {}))
    dominant_laws_from_context = ctx.get("dominant_laws")
    law_priority = _safe_law_priority(ctx.get("law_priority", {}))
    law_templates, law_template_source = _load_law_templates(ctx)
    parallel_sensor_feedback = (
        ctx.get("parallel_sensor_feedback", {})
        if isinstance(ctx.get("parallel_sensor_feedback"), dict)
        else {}
    )
    if isinstance(dominant_laws_from_context, list):
        dominant_laws = [str(x) for x in dominant_laws_from_context]
    else:
        dominant_laws = [str(x) for x in (structural_field.get("dominant_laws", []) or [])]
    law_guidance = _build_law_guidance(dominant_laws, law_templates, law_priority)
    structural_enabled = bool(
        structural_field
        or callable(ctx.get("structural_field_evaluator"))
        or callable(ctx.get("structural_drift_evaluator"))
    )

    initial_output = str(ctx.get("initial_output", ""))
    if not initial_output:
        initial_output = llm_callback(prompt)

    failed = _failed_sensors(scores, thresholds_n)
    drift_trace: List[Dict[str, Any]] = [
        {
            "loop": 0,
            "sensor_scores": scores,
            "failed": failed,
            "stability_score": _safe_float(
                parallel_sensor_feedback.get("stability_score"),
                (
                    sum(_safe_float(v, 0.0) for v in scores.values()) / len(scores)
                    if scores
                    else 0.0
                ),
            ),
            "sensor_trace": (
                parallel_sensor_feedback.get("trace", {})
                if isinstance(parallel_sensor_feedback.get("trace"), dict)
                else {}
            ),
            "structural_snapshot": structural_field,
            "structural_drift": 0.0,
            "law_correction": {
                "applied_laws": law_guidance["applied_laws"],
                "applied_laws_priority_order": law_guidance["applied_laws_priority_order"],
                "priority": law_guidance["priority"],
                "bias_after_priority": law_guidance["bias_after_priority"],
                "bias": law_guidance["bias"],
                "law_template_source": law_template_source,
            },
            "prompt_used": prompt,
        }
    ]

    if not failed or max_loops == 0:
        return {
            "final_output": initial_output,
            "loop_count": 0,
            "stabilized": not failed,
            "drift_trace": drift_trace,
        }

    unbounded = max_loops == -1
    max_retry = hard_cap if unbounded else max(0, int(max_loops))
    final_output = initial_output

    for loop in range(1, max_retry + 1):
        repair_prompt = _build_repair_prompt(
            original_prompt=prompt,
            failed=failed,
            scores=scores,
            thresholds=thresholds_n,
            previous_output=final_output,
            structural_field=structural_field,
            law_prompt_block=str(law_guidance["prompt_block"]),
        )
        final_output = llm_callback(repair_prompt)
        scores = _next_scores_from_context(
            context=ctx, output_text=final_output, previous_scores=scores, loop=loop
        )
        next_structural_field = structural_field
        structural_drift = 0.0
        if structural_enabled:
            next_structural_field = _next_structural_field_from_context(
                context=ctx,
                output_text=final_output,
                previous_structural_field=structural_field,
                loop=loop,
            )
            structural_drift = _compute_structural_drift(
                context=ctx,
                current=next_structural_field,
                previous=structural_field,
                loop=loop,
            )
        failed = _failed_sensors(scores, thresholds_n)
        if structural_enabled and structural_drift > struct_threshold:
            failed.append("structural_drift")
        failed = sorted(set(failed))
        drift_trace.append(
            {
                "loop": loop,
                "sensor_scores": scores,
                "failed": failed,
                "stability_score": (
                    sum(_safe_float(v, 0.0) for v in scores.values()) / len(scores) if scores else 0.0
                ),
                "structural_snapshot": next_structural_field,
                "structural_drift": structural_drift,
                "law_correction": {
                    "applied_laws": law_guidance["applied_laws"],
                    "applied_laws_priority_order": law_guidance["applied_laws_priority_order"],
                    "priority": law_guidance["priority"],
                    "bias_after_priority": law_guidance["bias_after_priority"],
                    "bias": law_guidance["bias"],
                    "law_template_source": law_template_source,
                },
                "prompt_used": repair_prompt,
            }
        )
        structural_field = next_structural_field
        if not failed:
            return {
                "final_output": final_output,
                "loop_count": loop,
                "stabilized": True,
                "drift_trace": drift_trace,
            }

    return {
        "final_output": final_output,
        "loop_count": max_retry,
        "stabilized": False,
        "drift_trace": drift_trace,
    }
