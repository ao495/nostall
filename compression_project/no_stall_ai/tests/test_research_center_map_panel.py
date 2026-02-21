from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_map_panel(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    map_html = tmp_path / "map_viewer.html"
    map_html.write_text("<html></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--map-viewer-dashboard",
            str(map_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Map" in html
    assert 'id="map_viewer_panel"' in html
    assert 'iframe src="../../nostall_os/map_layer/map_viewer.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "map_viewer_dashboard" in meta
    assert meta["map_viewer_dashboard"]["path"] == str(map_html)

