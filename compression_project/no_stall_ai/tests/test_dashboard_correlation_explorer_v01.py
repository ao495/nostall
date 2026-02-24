import json
from pathlib import Path
import importlib.util


def _load_builder():
    root = Path(__file__).resolve().parents[1]
    mf = root / "no_stall" / "dashboard" / "build_civilization_evolution_dashboard_v01.py"
    spec = importlib.util.spec_from_file_location("build_civ", str(mf))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    return mod.build_civilization_evolution_dashboard


def test_correlation_summary_structure_and_rank(tmp_path):
    build = _load_builder()
    hist = tmp_path / "hist.jsonl"
    out_html = tmp_path / "dash.html"
    out_json = tmp_path / "dash.json"

    from datetime import datetime, timezone, timedelta
    now = datetime.now(timezone.utc)
    rows = []
    # create synthetic rows where forecast correlates with actual
    for i in range(6):
        f = 0.05 * i + 0.1
        a = f + (0.01 if i % 2 == 0 else -0.01)
        ts = (now - timedelta(days=(5 - i))).isoformat()
        rows.append({
            "timestamp": ts,
            "cycle_id": i + 1,
            "drift_final": a,
            "evolution": {"strategy_score": float(i) },
            "reinforce": {"latest_global_c_index": 0.1 * i},
            "signals": {"drift_forecast": {"forecast_drift": f, "forecast_confidence": 0.5}},
        })
    hist.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    summary = build(str(hist), str(out_html), output_json=str(out_json), window_days=7)
    assert isinstance(summary, dict)
    assert "correlation" in summary
    corr = summary["correlation"]
    assert isinstance(corr, dict)
    assert "variables" in corr and "ranked" in corr and "count" in corr
    assert corr["count"] == 6
    assert isinstance(corr["ranked"], list)
    if corr["ranked"]:
        top = corr["ranked"][0]
        assert "name" in top and "pearson" in top and "slope" in top
        assert isinstance(top["pearson"], float)
        assert isinstance(top["slope"], float)

    # also verify windows payload contains correlation for '7'
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert "windows" in data and "7" in data["windows"]
    assert "correlation" in data["windows"]["7"]
