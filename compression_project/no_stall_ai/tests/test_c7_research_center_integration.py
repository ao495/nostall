from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_attractor_panel(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    attractor_html = tmp_path / "attractor_dashboard.html"
    attractor_html.write_text("<html><body>attractor</body></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--attractor-dashboard",
            str(attractor_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Kernel Attractor" in html
    assert 'id="attractor_dashboard_panel"' in html
    assert 'iframe src="../map_kernel/attractor_dashboard.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "attractor_dashboard" in meta
    assert meta["attractor_dashboard"]["path"] == str(attractor_html)

