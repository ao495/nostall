from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_civilization_meta_policy_panel(
    tmp_path: Path, monkeypatch
) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    meta_html = tmp_path / "civilization_meta_policy_dashboard_v01.html"
    meta_html.write_text("<html></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--civilization-meta-policy-dashboard",
            str(meta_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Civilization Meta-Policy" in html
    assert 'id="civilization_meta_policy_panel"' in html
    assert 'iframe src="civilization_meta_policy_dashboard_v01.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "civilization_meta_policy_dashboard" in meta
    assert meta["civilization_meta_policy_dashboard"]["path"] == str(meta_html)
