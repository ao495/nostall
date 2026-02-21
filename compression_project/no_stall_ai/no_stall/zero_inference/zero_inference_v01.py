from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _clamp01(v: float) -> float:
    if v < 0.0:
        return 0.0
    if v > 1.0:
        return 1.0
    return v


def _tokenize(text: str) -> List[str]:
    parts = [p.strip().lower() for p in text.replace("\n", " ").replace("\t", " ").split(" ")]
    return [p for p in parts if p]


def normalize_input_v01(raw_input: Dict[str, Any] | str) -> Dict[str, Any]:
    if isinstance(raw_input, str):
        raw_text = raw_input
        input_type = "text"
        hints: List[str] = []
    elif isinstance(raw_input, dict):
        raw_text = str(raw_input.get("raw") or raw_input.get("text") or raw_input.get("surface") or "")
        input_type = str(raw_input.get("type") or "structured")
        hints = raw_input.get("hints", [])
        if not isinstance(hints, list):
            hints = []
        hints = [str(x).strip().lower() for x in hints if str(x).strip()]
    else:
        raw_text = str(raw_input)
        input_type = "unknown"
        hints = []

    tokens = _tokenize(raw_text)
    surface = "-".join(tokens[:12]) if tokens else "empty-input"
    language = "unknown"
    if any(x in raw_text.lower() for x in ["def ", "import ", "python", ".py"]):
        language = "python"
    elif any(x in raw_text.lower() for x in ["function ", "const ", "let ", "javascript", ".js"]):
        language = "javascript"

    return {
        "surface": surface,
        "type": input_type,
        "raw": raw_text,
        "hints": sorted(set(hints + ([language] if language != "unknown" else []))),
        "tokens": tokens,
        "token_count": len(tokens),
        "version": "v0.1",
    }


def run_mini_civilization_v01(surface_payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = str(surface_payload.get("raw", ""))
    tokens = surface_payload.get("tokens", [])
    if not isinstance(tokens, list):
        tokens = []
    token_count = len(tokens)

    has_code = any(k in raw.lower() for k in ["def ", "class ", "function ", "return ", "{", "}"])
    has_constraint = any(k in raw.lower() for k in ["must", "should", "制約", "要件", "禁止"])
    has_error = any(k in raw.lower() for k in ["error", "exception", "traceback", "failed", "失敗"])
    has_example = any(k in raw.lower() for k in ["example", "for instance", "例えば", "例"])

    minis: List[Dict[str, Any]] = []
    minis.append(
        {
            "mini": "logic_mini",
            "output": "問題を分解し、入力→処理→出力の論理骨格を構築",
            "confidence": _clamp01(0.55 + (0.15 if token_count > 6 else 0.0)),
        }
    )
    minis.append(
        {
            "mini": "structure_mini",
            "output": "構造（関数/モジュール/責務）を優先して解決案を組み立てる",
            "confidence": _clamp01(0.5 + (0.25 if has_code else 0.0)),
        }
    )
    minis.append(
        {
            "mini": "error_mini",
            "output": "失敗条件と例外経路を先に洗い出して安全策を提案",
            "confidence": _clamp01(0.45 + (0.35 if has_error else 0.0)),
        }
    )
    minis.append(
        {
            "mini": "example_mini",
            "output": "最小実例を添えて挙動確認しやすい形式へ変換",
            "confidence": _clamp01(0.45 + (0.25 if has_example else 0.0)),
        }
    )
    minis.append(
        {
            "mini": "constraint_mini",
            "output": "制約違反を避けるためのガード条件を追加",
            "confidence": _clamp01(0.45 + (0.3 if has_constraint else 0.0)),
        }
    )
    return minis


def compute_sensors_v01(mini_outputs: List[Dict[str, Any]]) -> Dict[str, float]:
    if not mini_outputs:
        return {"drift": 1.0, "coherence": 0.0, "stability": 0.0}

    confs = [_clamp01(_safe_float(x.get("confidence", 0.0), 0.0)) for x in mini_outputs]
    avg_conf = statistics.mean(confs)
    drift = statistics.pstdev(confs) if len(confs) > 1 else 0.0
    coherence = _clamp01(avg_conf * (1.0 - drift))
    stability = _clamp01((coherence * 0.65) + ((1.0 - drift) * 0.35))
    return {
        "drift": round(_clamp01(drift), 6),
        "coherence": round(coherence, 6),
        "stability": round(stability, 6),
    }


def fuse_outputs_v01(mini_outputs: List[Dict[str, Any]], sensors: Dict[str, Any]) -> Dict[str, Any]:
    drift = _clamp01(_safe_float(sensors.get("drift", 1.0), 1.0))
    coherence = _clamp01(_safe_float(sensors.get("coherence", 0.0), 0.0))
    stability = _clamp01(_safe_float(sensors.get("stability", 0.0), 0.0))

    scored: List[Dict[str, Any]] = []
    for item in mini_outputs:
        conf = _clamp01(_safe_float(item.get("confidence", 0.0), 0.0))
        weight = (coherence * stability * conf) / (1.0 + drift)
        scored.append({**item, "weight": round(weight, 6)})

    if not scored:
        return {
            "fusion_answer": "",
            "trace": {"best_mini": "none"},
            "weights": [],
        }

    best = max(scored, key=lambda x: _safe_float(x.get("weight", 0.0), 0.0))
    return {
        "fusion_answer": str(best.get("output", "")),
        "trace": {"best_mini": str(best.get("mini", "unknown"))},
        "weights": [
            {"mini": str(x.get("mini", "")), "weight": _safe_float(x.get("weight", 0.0), 0.0)}
            for x in scored
        ],
    }


def build_zero_inference_v01(raw_input: Dict[str, Any] | str) -> Dict[str, Any]:
    normalized = normalize_input_v01(raw_input)
    mini_outputs = run_mini_civilization_v01(normalized)
    sensors = compute_sensors_v01(mini_outputs)
    fusion = fuse_outputs_v01(mini_outputs, sensors)

    output_layer = {
        "final_answer": fusion.get("fusion_answer", ""),
        "final_trace": fusion.get("trace", {}),
        "next_steps": [
            "constraintsを確認",
            "最小テストを実行",
            "必要ならerror pathを追加",
        ],
        "constraint_report": {
            "has_constraint_hint": any(h in ("constraint", "制約") for h in normalized.get("hints", [])),
            "drift": sensors.get("drift", 1.0),
        },
    }

    return {
        "version": "v0.1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "input": normalized,
        "mini_outputs": mini_outputs,
        "sensors": sensors,
        "fusion": fusion,
        "output": output_layer,
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Zero Inference v0.1 runner")
    parser.add_argument("--input-text", default="", help="Raw input text")
    parser.add_argument("--input-json", default="", help="Raw input json path")
    parser.add_argument("--output-json", required=True, help="Output json path")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    raw: Dict[str, Any] | str
    if args.input_json:
        payload = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
        raw = payload if isinstance(payload, (dict, str)) else str(payload)
    else:
        raw = args.input_text

    result = build_zero_inference_v01(raw)
    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"zero_inference_output={out}")
    print(f"zero_inference_best_mini={result.get('fusion', {}).get('trace', {}).get('best_mini', 'none')}")
    print(f"zero_inference_drift={_safe_float(result.get('sensors', {}).get('drift', 1.0), 1.0):.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

