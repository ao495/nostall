from typing import Dict

from no_stall.day2_mini_loop import SyncFieldState


class AdaptiveSyncField:
    """Wraps SyncFieldState and exposes an LR-aware apply interface."""

    def __init__(self, sync_state: SyncFieldState) -> None:
        self.state = sync_state

    def apply_with_lr(self, quality: float, lr: float) -> Dict[str, float]:
        scaled_quality = quality * lr
        return self.state.apply(scaled_quality)
