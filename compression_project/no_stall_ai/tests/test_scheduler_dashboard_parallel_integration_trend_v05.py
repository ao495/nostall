from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_renders_parallel_integration_trend_panel(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    parallel_hist = tmp_path / "parallel_outputs_history_v05.jsonl"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(
        json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}),
        encoding="utf-8",
    )
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": []}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    history.write_text(json.dumps({"date": "2026-02-20"}, ensure_ascii=False) + "\n", encoding="utf-8")
    parallel_hist.write_text(
        "\n".join(
            json.dumps(
                {
                    "timestamp": f"2026-02-{14+i:02d}T00:00:00+00:00",
                    "version": "v0.5",
                    "input_count": 4,
                    "pre_group_count": 3,
                    "group_count": 2,
                    "integration_merges": 1,
                    "output_count": 2,
                    "centroid_distance_mean_avg": 0.18 + 0.01 * i,
                    "centroid_distance_std_avg": 0.05 + 0.005 * i,
                    "centroid_representative_distance_avg": 0.07 + 0.004 * i,
                },
                ensure_ascii=False,
            )
            for i in range(7)
        )
        + "\n",
        encoding="utf-8",
    )

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        history_jsonl=history,
        parallel_outputs_history_jsonl=parallel_hist,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Parallel Semantic Integration Trend (v0.5)" in html
    assert "parallelIntegrationTrendChart" in html
    assert "latest_merges" in html
    assert "latest_centroid_mean" in html

