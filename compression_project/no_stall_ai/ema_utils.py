from typing import Mapping, MutableMapping

from ema_state import load_ema, save_ema


def apply_ema(current_avg: Mapping[str, float], alpha: float = 0.3) -> dict[str, float]:
    ema_state: MutableMapping[str, float] = load_ema()
    updated: dict[str, float] = {}

    for mini, value in current_avg.items():
        prev = ema_state.get(mini, value)
        updated[mini] = alpha * value + (1 - alpha) * prev

    for mini, prev in ema_state.items():
        if mini not in updated:
            updated[mini] = prev * (1 - alpha)

    save_ema(updated)
    return updated
