from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.strategy.structure_weight_autotune import auto_update_structure_modes


def _write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def test_autotune_applies_when_all_guards_pass(tmp_path: Path) -> None:
    analysis_path = tmp_path / "structure_weight_correlation.json"
    modes_path = tmp_path / "structure_modes.json"
    log_path = tmp_path / "updates.jsonl"

    _write_json(
        modes_path,
        {
            "default_mode": "research_opt",
            "modes": {
                "research_opt": {"cost": 0.2, "sigma": 0.4, "law": 0.4},
            },
        },
    )

    # 直近3連続で success/sigma 改善済み
    history_rows = [
        {
            "mode": "research_opt",
            "summary_snapshot": {"success_rate": 0.60, "avg_sigma": 0.60},
        },
        {
            "mode": "research_opt",
            "summary_snapshot": {"success_rate": 0.65, "avg_sigma": 0.64},
        },
        {
            "mode": "research_opt",
            "summary_snapshot": {"success_rate": 0.70, "avg_sigma": 0.68},
        },
    ]
    log_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in history_rows) + "\n", encoding="utf-8")

    _write_json(
        analysis_path,
        {
            "recommended_weights": {
                "research_opt": {"cost": 0.25, "sigma": 0.45, "law": 0.30}
            },
            "summary_by_mode": {
                "research_opt": {
                    "success_rate": 0.75,
                    "avg_sigma": 0.72,
                    "avg_law_score": 0.60,
                    "avg_drift_after": 0.03,
                }
            },
        },
    )

    result = auto_update_structure_modes(
        analysis_json_path=str(analysis_path),
        modes_path=str(modes_path),
        update_log_path=str(log_path),
    )

    assert result["applied_modes"] == ["research_opt"]
    assert result["backup_path"] is not None

    updated = json.loads(modes_path.read_text(encoding="utf-8"))
    assert updated["modes"]["research_opt"]["sigma"] == 0.45


def test_autotune_holds_when_delta_too_large(tmp_path: Path) -> None:
    analysis_path = tmp_path / "structure_weight_correlation.json"
    modes_path = tmp_path / "structure_modes.json"
    log_path = tmp_path / "updates.jsonl"

    _write_json(
        modes_path,
        {
            "default_mode": "robust_opt",
            "modes": {
                "robust_opt": {"cost": 0.4, "sigma": 0.5, "law": 0.1},
            },
        },
    )

    _write_json(
        analysis_path,
        {
            "recommended_weights": {
                "robust_opt": {"cost": 0.8, "sigma": 0.1, "law": 0.1}
            },
            "summary_by_mode": {
                "robust_opt": {
                    "success_rate": 0.90,
                    "avg_sigma": 0.90,
                    "avg_law_score": 0.70,
                    "avg_drift_after": 0.01,
                }
            },
        },
    )

    result = auto_update_structure_modes(
        analysis_json_path=str(analysis_path),
        modes_path=str(modes_path),
        update_log_path=str(log_path),
    )

    assert result["applied_modes"] == []
    assert result["backup_path"] is None

    updated = json.loads(modes_path.read_text(encoding="utf-8"))
    assert updated["modes"]["robust_opt"] == {"cost": 0.4, "sigma": 0.5, "law": 0.1}

    lines = [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert lines
    last = json.loads(lines[-1])
    assert last["guard"]["delta_ok"] is False


def test_autotune_dry_run_does_not_modify_modes(tmp_path: Path) -> None:
    analysis_path = tmp_path / "structure_weight_correlation.json"
    modes_path = tmp_path / "structure_modes.json"
    log_path = tmp_path / "updates.jsonl"

    _write_json(
        modes_path,
        {
            "default_mode": "research_opt",
            "modes": {
                "research_opt": {"cost": 0.2, "sigma": 0.4, "law": 0.4},
            },
        },
    )

    history_rows = [
        {"mode": "research_opt", "summary_snapshot": {"success_rate": 0.50, "avg_sigma": 0.50}},
        {"mode": "research_opt", "summary_snapshot": {"success_rate": 0.60, "avg_sigma": 0.60}},
        {"mode": "research_opt", "summary_snapshot": {"success_rate": 0.70, "avg_sigma": 0.70}},
    ]
    log_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in history_rows) + "\n", encoding="utf-8")

    _write_json(
        analysis_path,
        {
            "recommended_weights": {
                "research_opt": {"cost": 0.25, "sigma": 0.45, "law": 0.30}
            },
            "summary_by_mode": {
                "research_opt": {
                    "success_rate": 0.75,
                    "avg_sigma": 0.74,
                    "avg_law_score": 0.60,
                    "avg_drift_after": 0.03,
                }
            },
        },
    )

    result = auto_update_structure_modes(
        analysis_json_path=str(analysis_path),
        modes_path=str(modes_path),
        update_log_path=str(log_path),
        apply_changes=False,
    )

    assert result["candidate_modes"] == ["research_opt"]
    assert result["applied_modes"] == []
    assert result["backup_path"] is None

    current = json.loads(modes_path.read_text(encoding="utf-8"))
    assert current["modes"]["research_opt"] == {"cost": 0.2, "sigma": 0.4, "law": 0.4}
