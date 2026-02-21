from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_step_learning_panel(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    structure_html = tmp_path / "structure_strategy_dashboard.html"
    step_html = tmp_path / "step_learning_dashboard.html"
    structure_html.write_text("<html></html>", encoding="utf-8")
    step_html.write_text("<html></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--structure-strategy-dashboard",
            str(structure_html),
            "--step-learning-dashboard",
            str(step_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Step Learning" in html
    assert 'id="step_learning_panel"' in html
    assert 'iframe src="step_learning_dashboard.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "step_learning_dashboard" in meta
    entry = meta["step_learning_dashboard"]
    assert "no_stall/dashboard/step_learning_dashboard.html" in entry.get("files", [])
    assert "step_structure_correlation" in meta
    corr = meta["step_structure_correlation"]
    assert "no_stall/dashboard/step_learning_dashboard.json" in corr.get("files", [])
