from dataclasses import dataclass
from typing import Dict


@dataclass
class TuningParams:
    alignment_threshold: float
    trim_lower_bound: float
    trim_upper_bound: float
    misalignment_lower_bound: float

    @classmethod
    def from_dict(cls, d: Dict[str, float]):
        return cls(
            alignment_threshold=d.get("alignment_threshold", 0.80),
            trim_lower_bound=d.get("trim_lower_bound", 0.25),
            trim_upper_bound=d.get("trim_upper_bound", 0.55),
            misalignment_lower_bound=d.get("misalignment_lower_bound", 0.15),
        )


class UltraMiniTuningAdapter:
    def __init__(self, learning_state: dict):
        self.learning_state = learning_state

    def get_current_params(self) -> TuningParams:
        raw = self.learning_state.get("ultra_mini_tuning_last", {})
        return TuningParams.from_dict(raw if isinstance(raw, dict) else {})
