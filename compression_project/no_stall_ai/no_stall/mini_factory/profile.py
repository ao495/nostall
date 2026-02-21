import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional


@dataclass
class OSModeProfile:
    mode: str
    role: str
    description: str
    mutation_rate: float
    exploration_bias: float
    selection_weight: float
    drift_tolerance: float
    sigma_target: float
    factory: Dict[str, float]

    @classmethod
    def load(cls, mode: str, config_root: Optional[Path] = None) -> "OSModeProfile":
        root = config_root or Path(__file__).resolve().parents[2] / "configs" / "implementation"
        identifier = mode.split("-")[-1].lower()
        path = root / f"os_{identifier}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        factory = {k: float(v) for k, v in data.get("factory", {}).items()}
        return cls(
            mode=data.get("id", mode),
            role=data.get("role", "adaptive"),
            description=data.get("description", ""),
            mutation_rate=float(data.get("mutation_rate", 0.1)),
            exploration_bias=float(data.get("exploration_bias", 0.2)),
            selection_weight=float(data.get("selection_weight", 0.3)),
            drift_tolerance=float(data.get("drift_tolerance", 0.2)),
            sigma_target=float(data.get("sigma_target", 0.1)),
            factory=factory,
        )

    def factory_value(self, key: str, default: float) -> float:
        return float(self.factory.get(key, default))
