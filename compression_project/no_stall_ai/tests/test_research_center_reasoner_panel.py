from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_reasoner_panel(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    reasoner_html = tmp_path / "reasoner_daily_report.html"
    reasoner_html.write_text("<html></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--reasoner-dashboard",
            str(reasoner_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Reasoner Metrics" in html
    assert 'id="reasoner_panel"' in html
    assert 'iframe src="../research/reasoner_daily_report.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "reasoner_dashboard" in meta
    assert meta["reasoner_dashboard"]["path"] == str(reasoner_html)

