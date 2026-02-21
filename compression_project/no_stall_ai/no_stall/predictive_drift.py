from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, Iterable, List, Optional

from collections import deque


@dataclass(frozen=True)
class DriftPrediction:
    predicted_drift: float
    risk_band: str
    suggested_lr: float
    spike: bool
    history: List[float]


@dataclass
class PredictorState:
    ema: float = 0.0
    history: Deque[float] = field(default_factory=lambda: deque(maxlen=32))
    last_prediction: float = 0.0
    last_band: str = "low"


class DriftPredictor:
    """EMA-based drift predictor that also classifies risk bands."""

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        config = config or {}
        self.alpha = float(config.get("ema_alpha", 0.35))
        self.history_size = int(config.get("history_size", 32))
        self.risk_bands = config.get("risk_bands", {"low": 0.10, "medium": 0.25, "high": 0.40, "critical": 0.55})
        self.lr_policy = config.get("lr_policy", {"low": 1.0, "medium": 0.5, "high": 0.25, "critical": 0.1})
        self.state = PredictorState(ema=0.0, history=deque(maxlen=self.history_size))

    def update(self, drift_value: float) -> float:
        """Update EMA with the latest drift measurement."""
        if not self.state.history:
            self.state.ema = drift_value
        else:
            self.state.ema = self.alpha * drift_value + (1 - self.alpha) * self.state.ema
        self.state.history.append(drift_value)
        return self.state.ema

    def predict_next(self) -> float:
        """One-step ahead prediction using a simple delta heuristic."""
        history = self.state.history
        if len(history) < 2:
            prediction = self.state.ema
        else:
            delta = history[-1] - history[-2]
            prediction = self.state.ema + delta * 0.5
        self.state.last_prediction = prediction
        return prediction

    def _spike_detected(self, value: float) -> bool:
        history = list(self.state.history)
        if len(history) < 3:
            return False
        mean = statistics.mean(history)
        stdev = statistics.pstdev(history)
        if stdev <= 0:
            return False
        z = abs(value - mean) / stdev
        return z > 2.0

    def classify_risk(self, drift_value: float) -> str:
        """Map drift value to risk band using configured thresholds."""
        sorted_bands = sorted(self.risk_bands.items(), key=lambda pair: pair[1])
        for band, threshold in sorted_bands:
            if drift_value <= threshold:
                self.state.last_band = band
                return band
        self.state.last_band = "critical"
        return "critical"

    def suggest_lr(self, band: str) -> float:
        """Return the configured learning rate for the risk band."""
        lr = self.lr_policy.get(band)
        if lr is None:
            lr = self.lr_policy.get("medium", 0.5)
        return float(lr)

    def inspect(self) -> PredictorState:
        """Expose the current predictor state for telemetry/UI."""
        return self.state

    def snapshot(self) -> Dict[str, Any]:
        """Return a serializable snapshot of the predictor for debugging."""
        return {
            "ema": self.state.ema,
            "last_prediction": self.state.last_prediction,
            "last_band": self.state.last_band,
            "history": list(self.state.history),
        }

    def analyze(self, drift_value: float, sync_metrics: Optional[Dict[str, Any]] = None) -> DriftPrediction:
        """Full update flow: drift smoothing → prediction → risk classification."""
        ema = self.update(drift_value)
        next_value = self.predict_next()
        band = self.classify_risk(abs(next_value))
        spike = self._spike_detected(next_value)
        lr = self.suggest_lr(band)
        return DriftPrediction(
            predicted_drift=next_value,
            risk_band=band,
            suggested_lr=lr,
            spike=spike,
            history=list(self.state.history),
        )
