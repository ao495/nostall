from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_attractor_dashboard import build_attractor_dashboard


def test_c7_attractor_dashboard_build(tmp_path: Path) -> None:
    state_path = tmp_path / "attractor_state.json"
    state_path.write_text(
        json.dumps(
            {
                "timestamp": "2026-02-18T12:00:00Z",
                "attractor": "growth",
                "success_trend": 0.32,
                "rule_update_intensity": 0.67,
                "explore_stabilize_ratio": {"explore": 0.45, "stabilize": 0.55},
                "recent_drift_avg_5": 0.23,
                "recent_success_5": [1, 0, 1, 1, 0],
                "kernel_effect": {
                    "drift_correction_law": 1.11,
                    "consistency_law": 1.04,
                    "law_update_interval": 10,
                },
                "feedback_action": "consistency_law.weight += 0.03",
                "recent_history": [],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    out_html = tmp_path / "attractor_dashboard.html"
    out_data = tmp_path / "attractor_dashboard_data.json"
    html_path, data_path = build_attractor_dashboard(
        state_path=state_path,
        output_html=out_html,
        output_data=out_data,
    )
    assert html_path.exists()
    assert data_path.exists()

    html = html_path.read_text(encoding="utf-8")
    assert "Kernel Attractor Dashboard" in html
    assert "growth" in html
    assert "0.3200" in html


def test_c7_attractor_dashboard_state_class(tmp_path: Path) -> None:
    state_path = tmp_path / "attractor_state.json"
    state_path.write_text(
        json.dumps(
            {
                "attractor": "collapse",
                "success_trend": -0.1,
                "rule_update_intensity": 0.1,
                "explore_stabilize_ratio": {"explore": 0.4, "stabilize": 0.6},
                "recent_drift_avg_5": 0.4,
                "kernel_effect": {},
                "feedback_action": "boost_drift_correction_law",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    out_html = tmp_path / "attractor_dashboard.html"
    out_data = tmp_path / "attractor_dashboard_data.json"
    build_attractor_dashboard(state_path=state_path, output_html=out_html, output_data=out_data)
    html = out_html.read_text(encoding="utf-8")
    assert 'class="state collapse"' in html


def test_c7_attractor_dashboard_data_fields_complete(tmp_path: Path) -> None:
    state_path = tmp_path / "attractor_state.json"
    state_path.write_text(
        json.dumps(
            {
                "attractor": "stability",
                "success_trend": 0.0,
                "rule_update_intensity": 0.0,
                "explore_stabilize_ratio": {"explore": 0.5, "stabilize": 0.5},
                "recent_drift_avg_5": 0.2,
                "recent_success_5": [1, 1, 1, 1, 1],
                "kernel_effect": {
                    "drift_correction_law": 1.0,
                    "consistency_law": 1.0,
                    "law_update_interval": 12,
                },
                "feedback_action": "increase_law_update_interval",
                "recent_history": [],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    out_html = tmp_path / "attractor_dashboard.html"
    out_data = tmp_path / "attractor_dashboard_data.json"
    build_attractor_dashboard(state_path=state_path, output_html=out_html, output_data=out_data)

    payload = json.loads(out_data.read_text(encoding="utf-8"))
    expected = {
        "timestamp",
        "attractor",
        "success_trend",
        "rule_update_intensity",
        "explore_stabilize_ratio",
        "recent_drift_avg_5",
        "recent_success_5",
        "kernel_effect",
        "feedback_action",
        "recent_history",
        "recommendation",
    }
    assert expected.issubset(set(payload.keys()))

