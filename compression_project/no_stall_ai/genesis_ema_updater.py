from __future__ import annotations
from typing import Any, Dict, List

from genesis_ema import update_seed_ema


def update_ema_for_applied_seeds(
    learning_state: Dict[str, Any],
    kpi_latest: Dict[str, Any],
    genesis_items_latest: List[Dict[str, Any]],
    alpha: float = 0.12,
) -> Dict[str, Any]:
    gb = (learning_state.get("controller_rationale") or {}).get("genesis_bias") or {}
    seed_ids = gb.get("genesis_ids") or []
    if not seed_ids:
        return {"updated": 0, "ids": [], "notes": ["no applied genesis ids"], "alpha": alpha}

    mode = (
        (kpi_latest.get("run_context") or {}).get("operation_mode_snapshot")
        or (learning_state.get("operation_mode") or "RESEARCH").upper()
    )

    neg_params = dict((kpi_latest.get("ema") or {}).get("neg_params") or {})
    if mode == "FAST":
        neg_params.setdefault("neg_floor", 0.10)

    outcome = {"health": float(kpi_latest.get("health", 70)), "mode": mode, **neg_params}

    idset = set(str(x) for x in seed_ids)
    updated = []
    for g in genesis_items_latest or []:
        gid = str(g.get("id", ""))
        if gid in idset:
            update_seed_ema(g, outcome, alpha=alpha)
            updated.append(gid)

    return {
        "updated": len(updated),
        "ids": updated,
        "alpha": alpha,
        "health": outcome["health"],
        "mode": mode,
    }
