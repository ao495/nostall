from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _run(tmp_path: Path, stability: str) -> dict:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    out = tmp_path / "scheduler_plan.json"

    _write(status, {"summary": {"failed": 0}, "tasks": []})
    _write(heal, {"summary": {"retry_failed": 0}})
    history.write_text(
        json.dumps({"date": "2026-02-19", "evolution_reasoning_stability": stability}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    _write(zero, {"match_rate": 0.8})
    _write(
        longi,
        {
            "drift": {"variance": [0.05]},
            "role_ratios": {"explorer": [0.34], "stabilizer": [0.33], "evaluator": [0.33]},
            "revision": {"applied": [0], "rejected": [0], "hold": [0]},
        },
    )

    build_scheduler_plan(
        status_json=status,
        heal_json=heal,
        history_jsonl=history,
        zero_api_json=zero,
        longitudinal_json=longi,
        output_json=out,
    )
    return json.loads(out.read_text(encoding="utf-8"))


def test_low_selects_safe(tmp_path: Path) -> None:
    payload = _run(tmp_path, "low")
    assert payload["reasoning_mode_selected"] == "safe"


def test_mid_selects_stable(tmp_path: Path) -> None:
    payload = _run(tmp_path, "mid")
    assert payload["reasoning_mode_selected"] == "stable"


def test_high_selects_fast(tmp_path: Path) -> None:
    payload = _run(tmp_path, "high")
    assert payload["reasoning_mode_selected"] == "fast"

