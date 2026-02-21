from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_civilization_correction_panel(
    tmp_path: Path, monkeypatch
) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    correction_html = tmp_path / "civilization_correction_dashboard_v01.html"
    correction_html.write_text("<html></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--civilization-correction-dashboard",
            str(correction_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Civilization Correction" in html
    assert 'id="civilization_correction_panel"' in html
    assert 'iframe src="civilization_correction_dashboard_v01.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "civilization_correction_dashboard" in meta
    assert meta["civilization_correction_dashboard"]["path"] == str(correction_html)
