from __future__ import annotations


def compute_propagation_bias(global_stability_index: float | int | None) -> float:
    """Return a small multiplicative bias from global stability.

    The bias is intentionally tiny (0.00-0.04) so E5/E6 scoring remains dominant.
    """
    try:
        gsi = float(global_stability_index)
    except (TypeError, ValueError):
        gsi = 0.0

    if gsi >= 0.85:
        return 0.04
    if gsi >= 0.70:
        return 0.02
    if gsi >= 0.50:
        return 0.01
    return 0.0

