from typing import Any, Dict, Optional

from no_stall.day5_runtime import update_status
from no_stall.predictive_drift import DriftPrediction


class EvolutionScheduler:
    """Simple skeleton scheduler that binds drift, clusters and phases."""

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        self.config = config or {}
        self.phases = self.config.get("phases", {})
        self.current_phase = "exploration"
        self.last_decision: Dict[str, Any] = {}

    def decide(self, prediction: DriftPrediction, cluster_info: Optional[Any] = None) -> Dict[str, Any]:
        band = prediction.risk_band
        if band in {"critical", "high"}:
            self.current_phase = "consolidation"
        elif band == "medium":
            self.current_phase = "validation"
        else:
            self.current_phase = "exploration"

        phase_cfg = self.phases.get(self.current_phase, {})
        lr_level = phase_cfg.get("lr_level", phase_cfg.get("lr_level", "medium"))
        lr_policy = self.config.get("lr_policy", {})
        suggested_lr = lr_policy.get(band, lr_policy.get(lr_level, prediction.suggested_lr))

        decision = {
            "phase": self.current_phase,
            "lr": float(suggested_lr),
            "rollback_tolerance": phase_cfg.get("rollback_tolerance", "moderate"),
            "band": band,
        }
        self.last_decision = decision
        update_status(self.current_phase, band, float(suggested_lr))
        return decision
