from pathlib import Path
from typing import Any, Dict

import yaml

DEFAULT_CONFIG: Dict[str, Any] = {
    "drift": {"ema_alpha": 0.4, "risk_bands": {"low": 0.1, "medium": 0.25, "high": 0.4, "critical": 0.55}},
    "lr_policy": {"low": 1.0, "medium": 0.5, "high": 0.25, "critical": 0.1},
    "clusters": {"similarity_threshold": 0.65, "min_cluster_size": 3, "decay_factor": 0.85},
    "phases": {
        "exploration": {"duration": 20, "lr_level": "low", "rollback_tolerance": "lenient", "drift_threshold": 0.35},
        "validation": {"duration": 15, "lr_level": "medium", "rollback_tolerance": "moderate", "drift_threshold": 0.2},
        "consolidation": {"duration": 10, "lr_level": "critical", "rollback_tolerance": "strict", "drift_threshold": 0.12},
    },
    "phase_scheduler": {
        "thresholds": {
            "drift_high": 0.15,
            "drift_low": 0.04,
            "sigma_unstable": 0.45,
            "sigma_stable": 0.62,
            "law_dense": 0.20,
        },
        "presets": {
            "lr_scale": {"Explore": 1.4, "Refine": 0.9, "Stabilize": 0.6}
        },
        "rollback": {"Explore": 0.20, "Refine": 0.08, "Stabilize": 0.03},
        "weighting": {
            "Explore": {"mini": 0.55, "hub": 0.25, "law": 0.1, "driver": 0.1},
            "Refine": {"mini": 0.30, "hub": 0.40, "law": 0.20, "driver": 0.10},
            "Stabilize": {"mini": 0.10, "hub": 0.25, "law": 0.45, "driver": 0.20},
        },
        "log_path": "logs/phase_transition_log.ndjson",
        "auto_tune_enabled": True,
        "auto_tune_every": 50,
    },
}


def load_day5_config() -> Dict[str, Any]:
    root = Path(__file__).resolve().parents[1]
    cfg_path = root / "configs" / "day5_adaptive.yaml"
    if cfg_path.exists():
        try:
            content = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
            if isinstance(content, dict):
                merged = DEFAULT_CONFIG.copy()
                merged.update(content)
                return merged
        except Exception:
            pass
    return DEFAULT_CONFIG
