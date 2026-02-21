from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.mini_policy_bridge import (
    build_mini_policy_snapshot,
    load_mini_policy_snapshot,
)


def test_build_and_load_mini_policy_snapshot(tmp_path: Path) -> None:
    ws = tmp_path / "scheduler_weights.json"
    plan = tmp_path / "scheduler_plan.json"
    out = tmp_path / "mini_policy.json"

    ws.write_text(
        json.dumps(
            {
                "weights": {
                    "drift_variance": 0.42,
                    "match_rate": 0.18,
                    "role_ratio_diff": 0.12,
                    "revision_recent": 0.16,
                    "failure_count_recent": 0.12,
                },
                "alpha": 0.055,
            }
        ),
        encoding="utf-8",
    )
    plan.write_text(
        json.dumps(
            {
                "inputs": {
                    "zero_api_match_rate": 0.72,
                    "role_ratio_diff": 0.08,
                    "revision_recent": 1,
                    "failure_count_recent": 0,
                }
            }
        ),
        encoding="utf-8",
    )

    p = build_mini_policy_snapshot(weights_state_json=ws, scheduler_plan_json=plan, out_json=out)
    assert p.exists()
    payload = load_mini_policy_snapshot(mini_policy_json=out)
    assert "scheduler_weights" in payload
    assert abs(float(payload.get("alpha", 0.0)) - 0.055) < 1e-9
    assert abs(float(payload["context"]["match_rate"]) - 0.72) < 1e-9

