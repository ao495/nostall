from pathlib import Path
import importlib.util


def _load_root_drift_forecast():
    root = Path(__file__).resolve().parents[1]
    mf = root / "drift_forecast.py"
    spec = importlib.util.spec_from_file_location("drift_forecast", str(mf))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    return mod


def test_alpha_adapts_and_bias_converges(tmp_path):
    df = _load_root_drift_forecast()
    df.FEEDBACK_PATH = tmp_path / "fb.jsonl"
    df.MODEL_STATE_PATH = tmp_path / "state.json"

    # initialize model state with higher alpha and explicit decay
    init = {"bias_correction": 0.0, "ema_alpha": 0.4, "alpha_decay": 0.05, "observations": 0}
    df._save_model_state(init)

    # apply a sequence of identical positive errors (under-prediction)
    for i in range(10):
        ok = df.ingest_feedback({"timestamp": str(i), "forecast_drift": 0.0, "drift_final": 0.1})
        assert ok

    st = df.get_model_state()
    assert st.get("observations", 0) >= 10
    # bias should have moved toward ~0.1
    assert 0.01 < float(st.get("bias_correction", 0.0)) < 0.2
    # last_alpha_used should be lower than initial (alpha decays)
    assert float(st.get("last_alpha_used", 0.0)) < 0.4
