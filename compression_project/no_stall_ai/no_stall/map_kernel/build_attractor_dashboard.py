from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .map_kernel_state_manager import DEFAULT_STATE_PATH, load_state


DEFAULT_ATTRACTOR_STATE_PATH = Path("no_stall/map_kernel/attractor_state.json")
DEFAULT_DASHBOARD_HTML_PATH = Path("no_stall/map_kernel/attractor_dashboard.html")
DEFAULT_DASHBOARD_DATA_PATH = Path("no_stall/map_kernel/attractor_dashboard_data.json")


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _tail(items: List[Dict[str, Any]], n: int = 5) -> List[Dict[str, Any]]:
    if len(items) <= n:
        return items
    return items[-n:]


def _recommendation(attractor: str) -> str:
    if attractor == "growth":
        return "Mini世代は成長モード。探索比率を5〜10%維持しつつ、一貫性法則を強化してください。"
    if attractor == "collapse":
        return "崩壊傾向を検出。ドリフト補正法則を優先し、探索率を0.3以下へ調整してください。"
    if attractor == "exploration":
        return "探索フェーズです。軽い法則更新は有効ですが、更新過多によるドリフト増大に注意。"
    return "安定状態です。法則更新頻度を抑え、深層進化の評価サイクルを優先してください。"


def _state_css_class(attractor: str) -> str:
    if attractor in {"growth", "collapse", "exploration", "stability"}:
        return attractor
    return "stability"


def _load_input_state(path: Path | None) -> Dict[str, Any]:
    # 1) Prefer explicit attractor_state.json if present.
    target = path or DEFAULT_ATTRACTOR_STATE_PATH
    if target.exists():
        try:
            obj = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(obj, dict):
                return obj
        except (OSError, json.JSONDecodeError):
            pass

    # 2) Fallback to kernel state and convert.
    st = load_state(DEFAULT_STATE_PATH)
    af = st.get("attractor_forecast", {}) if isinstance(st, dict) else {}
    ratio = st.get("explore_stabilize_ratio", {}) if isinstance(st, dict) else {}
    hist = af.get("history", []) if isinstance(af, dict) else []
    if not isinstance(hist, list):
        hist = []
    recent = _tail([h for h in hist if isinstance(h, dict)], 5)
    latest = recent[-1] if recent else {}
    return {
        "timestamp": latest.get("ts", ""),
        "attractor": af.get("last_state", "stability"),
        "success_trend": _safe_float(latest.get("success_trend"), 0.0),
        "rule_update_intensity": _safe_float(latest.get("rule_update_intensity"), 0.0),
        "explore_stabilize_ratio": {
            "explore": _safe_float(ratio.get("explore"), 0.5),
            "stabilize": _safe_float(ratio.get("stabilize"), 0.5),
        },
        "recent_drift_avg_5": _safe_float(latest.get("drift_avg_5"), 0.0),
        "recent_success_5": [],
        "kernel_effect": {
            "drift_correction_law": _safe_float(
                ((st.get("laws", {}) or {}).get("drift_correction_law", {}) or {}).get("weight"), 1.0
            ),
            "consistency_law": _safe_float(
                ((st.get("laws", {}) or {}).get("consistency_law", {}) or {}).get("weight"), 1.0
            ),
            "law_update_interval": int(_safe_float(st.get("law_update_interval"), 10)),
        },
        "feedback_action": af.get("last_feedback", ""),
        "recent_history": recent,
    }


def _normalize_payload(src: Dict[str, Any]) -> Dict[str, Any]:
    attractor = str(src.get("attractor", "stability"))
    ratio = src.get("explore_stabilize_ratio", {})
    if not isinstance(ratio, dict):
        ratio = {}
    kernel_effect = src.get("kernel_effect", {})
    if not isinstance(kernel_effect, dict):
        kernel_effect = {}
    recent_history = src.get("recent_history", [])
    if not isinstance(recent_history, list):
        recent_history = []
    payload = {
        "timestamp": str(src.get("timestamp", "")),
        "attractor": attractor,
        "success_trend": _safe_float(src.get("success_trend"), 0.0),
        "rule_update_intensity": _safe_float(src.get("rule_update_intensity"), 0.0),
        "explore_stabilize_ratio": {
            "explore": _safe_float(ratio.get("explore"), 0.5),
            "stabilize": _safe_float(ratio.get("stabilize"), 0.5),
        },
        "recent_drift_avg_5": _safe_float(src.get("recent_drift_avg_5"), 0.0),
        "recent_success_5": src.get("recent_success_5", []) if isinstance(src.get("recent_success_5", []), list) else [],
        "kernel_effect": {
            "drift_correction_law": _safe_float(kernel_effect.get("drift_correction_law"), 1.0),
            "consistency_law": _safe_float(kernel_effect.get("consistency_law"), 1.0),
            "law_update_interval": int(_safe_float(kernel_effect.get("law_update_interval"), 10)),
        },
        "feedback_action": str(src.get("feedback_action", "")),
        "recent_history": [h for h in recent_history if isinstance(h, dict)],
        "recommendation": _recommendation(attractor),
    }
    return payload


def build_attractor_dashboard(
    *,
    state_path: Path | None = None,
    output_data: Path | None = None,
    output_html: Path | None = None,
)-> Tuple[Path, Path]:
    src = _load_input_state(state_path)
    payload = _normalize_payload(src)
    out_html = output_html or DEFAULT_DASHBOARD_HTML_PATH
    out_data = output_data or DEFAULT_DASHBOARD_DATA_PATH
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_data.parent.mkdir(parents=True, exist_ok=True)

    out_data.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    attractor = payload["attractor"]
    state_class = _state_css_class(attractor)
    ratio = payload.get("explore_stabilize_ratio", {})
    kernel = payload.get("kernel_effect", {})
    recommendation = payload.get("recommendation", "")

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Kernel Attractor Dashboard</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:16px}}
table{{border-collapse:collapse;width:100%;margin-top:10px}}
th,td{{border:1px solid #ddd;padding:6px 8px;font-size:12px}}
th{{background:#f3f3f3;text-align:left}}
.kpi{{display:flex;gap:12px;margin-bottom:12px}}
.card{{border:1px solid #ddd;border-radius:6px;padding:8px 10px;min-width:180px}}
.state{{padding:4px 8px;border-radius:6px;color:#fff;font-weight:600;display:inline-block}}
.state.growth{{background:#2e7d32}}
.state.collapse{{background:#c62828}}
.state.exploration{{background:#1565c0}}
.state.stability{{background:#455a64}}
.note{{margin-top:10px;padding:10px;border:1px solid #d9e0ea;background:#f8fbff;border-radius:8px}}
</style></head><body>
<h2>Kernel Attractor Dashboard</h2>
<div class="kpi">
  <div class="card"><b>state</b><div class="state {state_class}">{attractor}</div></div>
  <div class="card"><b>success_trend</b><div>{payload.get('success_trend', 0.0):.4f}</div></div>
  <div class="card"><b>rule_update_intensity</b><div>{payload.get('rule_update_intensity', 0.0):.4f}</div></div>
  <div class="card"><b>recent_drift_avg_5</b><div>{payload.get('recent_drift_avg_5', 0.0):.4f}</div></div>
  <div class="card"><b>feedback</b><div>{payload.get('feedback_action','')}</div></div>
</div>
<div class="kpi">
  <div class="card"><b>explore</b><div>{_safe_float(ratio.get('explore'), 0.5):.4f}</div></div>
  <div class="card"><b>stabilize</b><div>{_safe_float(ratio.get('stabilize'), 0.5):.4f}</div></div>
  <div class="card"><b>drift_correction_law</b><div>{_safe_float(kernel.get('drift_correction_law'), 1.0):.4f}</div></div>
  <div class="card"><b>consistency_law</b><div>{_safe_float(kernel.get('consistency_law'), 1.0):.4f}</div></div>
  <div class="card"><b>law_update_interval</b><div>{int(_safe_float(kernel.get('law_update_interval'), 10))}</div></div>
</div>
<div class="note"><b>推奨アクション:</b> {recommendation}</div>
<table>
<thead><tr><th>ts</th><th>state</th><th>drift_avg_5</th><th>explore_ratio</th><th>success_trend</th><th>rule_update_intensity</th><th>feedback</th></tr></thead>
<tbody id="history_rows"></tbody>
</table>
<script>
const DATA = {json.dumps(payload, ensure_ascii=False)};
const rows = (DATA.recent_history || []).map(h => {{
  return `<tr>
    <td>${{h.ts || ""}}</td>
    <td>${{h.state || ""}}</td>
    <td>${{(h.drift_avg_5 ?? "")}}</td>
    <td>${{(h.explore_ratio ?? "")}}</td>
    <td>${{(h.success_trend ?? "")}}</td>
    <td>${{(h.rule_update_intensity ?? "")}}</td>
    <td>${{h.feedback || ""}}</td>
  </tr>`;
}}).join("");
document.getElementById("history_rows").innerHTML = rows;
</script>
</body></html>"""
    out_html.write_text(html, encoding="utf-8")
    return out_html, out_data


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state-path", default=str(DEFAULT_ATTRACTOR_STATE_PATH))
    parser.add_argument("--output-html", default=str(DEFAULT_DASHBOARD_HTML_PATH))
    parser.add_argument("--output-data", default=str(DEFAULT_DASHBOARD_DATA_PATH))
    args = parser.parse_args()
    out_html, out_data = build_attractor_dashboard(
        state_path=Path(args.state_path),
        output_html=Path(args.output_html),
        output_data=Path(args.output_data),
    )
    print(f"attractor_dashboard_html={out_html}")
    print(f"attractor_dashboard_data={out_data}")


if __name__ == "__main__":
    main()
