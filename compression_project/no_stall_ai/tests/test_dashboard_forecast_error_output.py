import json
from pathlib import Path
import tempfile

import importlib.util


def _load_builder():
    root = Path(__file__).resolve().parents[1]
    mf = root / "no_stall" / "dashboard" / "build_civilization_evolution_dashboard_v01.py"
    spec = importlib.util.spec_from_file_location("build_civ", str(mf))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    return mod.build_civilization_evolution_dashboard


def test_dashboard_includes_forecast_and_model_state(tmp_path):
    build_civilization_evolution_dashboard = _load_builder()
    hist = tmp_path / "hist.jsonl"
    out_html = tmp_path / "dash.html"
    out_json = tmp_path / "dash.json"

    # create simple history with three rows
    rows = []
    from datetime import datetime, timezone, timedelta
    now = datetime.now(timezone.utc)
    for i, (f, a) in enumerate([(0.1, 0.12), (0.08, 0.07), (0.2, 0.18) ]):
        ts = (now - timedelta(days= (2 - i))).isoformat()
        rows.append({
            "timestamp": ts,
            "cycle_id": i+1,
            "drift_final": a,
            "signals": {"drift_forecast": {"forecast_drift": f, "forecast_confidence": 0.4, "risk_level": "low", "recommended_mode": "exploration", "recommended_heal_factor": 1.0}}
        })
    hist.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    summary = build_civilization_evolution_dashboard(str(hist), str(out_html), output_json=str(out_json), window_days=7)
    assert isinstance(summary, dict)
    assert "windows" in summary
    # read generated json
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert "windows" in data
    assert "7" in data["windows"]
    w = data["windows"]["7"]
    assert "timeline" in w
    assert len(w["timeline"]) == 3
    for item in w["timeline"]:
        assert "drift_forecast" in item
        assert "drift_final" in item
        assert "forecast_error" in item
    assert "model_state" in w
