from dataclasses import dataclass


@dataclass
class Day5Status:
    phase: str = "exploration"
    risk_band: str = "low"
    suggested_lr: float = 1.0


runtime_status = Day5Status()


def update_status(phase: str, risk_band: str, suggested_lr: float) -> None:
    runtime_status.phase = phase
    runtime_status.risk_band = risk_band
    runtime_status.suggested_lr = suggested_lr


def get_status() -> Day5Status:
    return runtime_status
