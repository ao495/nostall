from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_scheduler_os_tab(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    scheduler_html = tmp_path / "scheduler_dashboard.html"
    scheduler_html.write_text("<html><body>scheduler-os</body></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--scheduler-dashboard",
            str(scheduler_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Scheduler OS" in html
    assert 'id="scheduler_dashboard_panel"' in html
    assert 'iframe src="../scheduler/scheduler_dashboard.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "scheduler_dashboard" in meta
    assert meta["scheduler_dashboard"]["path"] == str(scheduler_html)
