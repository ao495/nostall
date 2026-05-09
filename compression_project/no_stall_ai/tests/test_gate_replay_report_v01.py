from __future__ import annotations

import json
from pathlib import Path

from no_stall.gate_replay_report_v01 import (
    build_decision_delta_v01,
    build_gate_replay_report_from_log_v01,
    build_gate_replay_report_v01,
    compute_decision_drift_rate_v01,
    render_gate_replay_report_markdown_v01,
    write_gate_replay_report_outputs_v01,
)


def _replayed(
    *,
    previous: str = "allow",
    current: str = "hold",
    changed: bool = True,
) -> dict:
    return {
        "timestamp": "2026-05-09T00:00:00+00:00",
        "previous_decision": previous,
        "current_decision": current,
        "decision_changed": changed,
        "signals": {"confidence": "low"},
    }


def test_build_gate_replay_report_v01_summarizes_drift() -> None:
    report = build_gate_replay_report_v01(
        {
            "source": "logs/decision_audit_log_v01.jsonl",
            "rows_used": 4,
            "changed_count": 2,
            "replayed": [
                _replayed(previous="allow", current="hold"),
                _replayed(previous="escalate", current="hold"),
                _replayed(previous="hold", current="hold", changed=False),
            ],
        }
    )
    assert report["version"] == "gate_replay_report_v01"
    assert report["decision_drift_rate"] == 0.5
    assert report["decision_delta"] == {"allow->hold": 1, "escalate->hold": 1}
    assert len(report["changed_rows"]) == 2


def test_compute_decision_drift_rate_v01_handles_zero_rows() -> None:
    assert compute_decision_drift_rate_v01(rows_used=0, changed_count=2) == 0.0


def test_build_decision_delta_v01_ignores_unchanged_rows() -> None:
    assert build_decision_delta_v01(
        [
            _replayed(previous="allow", current="hold"),
            _replayed(previous="allow", current="hold"),
            _replayed(previous="hold", current="hold", changed=False),
        ]
    ) == {"allow->hold": 2}


def test_render_gate_replay_report_markdown_v01_includes_summary() -> None:
    markdown = render_gate_replay_report_markdown_v01(
        {
            "source": "logs/audit.jsonl",
            "rows_used": 2,
            "changed_count": 1,
            "decision_drift_rate": 0.5,
            "decision_delta": {"allow->hold": 1},
        }
    )
    assert markdown.startswith("# gate_replay_report_v01")
    assert "decision_drift_rate: 0.5" in markdown
    assert "allow->hold: 1" in markdown


def test_write_gate_replay_report_outputs_v01_only_when_paths_given(tmp_path: Path) -> None:
    report = {
        "source": "logs/audit.jsonl",
        "rows_used": 1,
        "changed_count": 0,
        "decision_drift_rate": 0.0,
        "decision_delta": {},
    }
    write_gate_replay_report_outputs_v01(report)
    assert list(tmp_path.iterdir()) == []

    out_json = tmp_path / "report.json"
    out_md = tmp_path / "report.md"
    write_gate_replay_report_outputs_v01(report, out_json=out_json, out_md=out_md)
    assert json.loads(out_json.read_text(encoding="utf-8"))["rows_used"] == 1
    assert "gate_replay_report_v01" in out_md.read_text(encoding="utf-8")


def test_build_gate_replay_report_from_log_v01_uses_replay(tmp_path: Path) -> None:
    log = tmp_path / "audit.jsonl"
    log.write_text(
        json.dumps(
            {
                "timestamp": "2026-05-09T00:00:00+00:00",
                "signals": {
                    "confidence": "low",
                    "stale_handoff": True,
                    "recovered_from_log": False,
                },
                "candidates": ["allow"],
                "single_decision": "allow",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    report = build_gate_replay_report_from_log_v01(log_path=log)
    assert report["rows_used"] == 1
    assert report["changed_count"] == 1
    assert report["decision_delta"] == {"allow->hold": 1}
