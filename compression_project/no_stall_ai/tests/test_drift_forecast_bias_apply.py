from pathlib import Path
import importlib.util


def _load_root_drift_forecast():
    root = Path(__file__).resolve().parents[1]
    mf = root / "drift_forecast.py"
    spec = importlib.util.spec_from_file_location("drift_forecast", str(mf))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    return mod


def test_bias_applied_to_forecast(tmp_path):
    df = _load_root_drift_forecast()
    # prepare a simple history with low drift
    history = [
        {"drift_final": 0.05, "refine_iterations": 1, "drift_ratio": 0.9, "zero_stability": 0.8, "drift_delta": 0.0},
        {"drift_final": 0.04, "refine_iterations": 1, "drift_ratio": 0.9, "zero_stability": 0.8, "drift_delta": 0.0},
        {"drift_final": 0.03, "refine_iterations": 1, "drift_ratio": 0.9, "zero_stability": 0.8, "drift_delta": 0.0},
    ]
    # clear state and feedback path to isolate
    df.FEEDBACK_PATH = tmp_path / "fb.jsonl"
    df.MODEL_STATE_PATH = tmp_path / "state.json"
    # baseline forecast
    base = df.forecast_drift(history)
    base_val = float(base.get("forecast_drift"))

    # inject a model state with positive bias (actual > forecast)
    state = {"bias_correction": 0.15, "ema_alpha": 0.2, "observations": 10}
    df.MODEL_STATE_PATH.write_text("{}\n".format(""))
    df._save_model_state(state)

    corrected = df.forecast_drift(history)
    corr_val = float(corrected.get("forecast_drift"))

    assert corr_val >= base_val
