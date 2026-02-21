from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_zero_api_tab(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    zero_html = tmp_path / "zero_api_dashboard.html"
    zero_html.write_text("<html><body>zero-api</body></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--zero-api-dashboard",
            str(zero_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Zero-API" in html
    assert 'id="zero_api_dashboard_panel"' in html
    assert 'iframe src="../map_kernel/zero_api_dashboard.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "zero_api_dashboard" in meta
    assert meta["zero_api_dashboard"]["path"] == str(zero_html)

