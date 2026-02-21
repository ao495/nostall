from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_mini_role_impact_tab(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    role_html = tmp_path / "mini_role_impact_dashboard.html"
    role_html.write_text("<html><body>mini-role-impact</body></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--mini-role-impact-dashboard",
            str(role_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Mini Role Impact" in html
    assert 'id="mini_role_impact_dashboard_panel"' in html
    assert 'iframe src="../map_kernel/mini_role_impact_dashboard.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "mini_role_impact_dashboard" in meta
    assert meta["mini_role_impact_dashboard"]["path"] == str(role_html)

