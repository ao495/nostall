import json
from pathlib import Path
import importlib.util


def _load_root_drift_forecast():
    root = Path(__file__).resolve().parents[1]
    mf = root / "drift_forecast.py"
    spec = importlib.util.spec_from_file_location("drift_forecast", str(mf))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    return mod


def test_ingest_and_model_update(tmp_path):
    drift_forecast = _load_root_drift_forecast()
    # isolate paths
    fb = tmp_path / "feedback.jsonl"
    st = tmp_path / "state.json"
    drift_forecast.FEEDBACK_PATH = fb
    drift_forecast.MODEL_STATE_PATH = st

    # initial state
    s0 = drift_forecast.get_model_state()
    assert "bias_correction" in s0

    # simulate a forecast that under-predicted (actual > forecast)
    feedback = {"timestamp": "t", "forecast_drift": 0.10, "drift_final": 0.20}
    ok = drift_forecast.ingest_feedback(feedback)
    assert ok is True

    # feedback file created
    assert fb.exists()
    lines = fb.read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 1

    # model state updated
    s1 = drift_forecast.get_model_state()
    assert s1.get("observations", 0) >= 1
    # bias should move in direction of positive error (actual - forecast = 0.1)
    assert float(s1.get("bias_correction", 0.0)) != float(s0.get("bias_correction", 0.0))
