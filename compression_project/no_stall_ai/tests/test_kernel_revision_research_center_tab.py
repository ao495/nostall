from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_kernel_revision_tab(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    revision_html = tmp_path / "kernel_revision_dashboard.html"
    revision_html.write_text("<html><body>kernel-revision</body></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--kernel-revision-dashboard",
            str(revision_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Kernel Revision" in html
    assert 'id="kernel_revision_dashboard_panel"' in html
    assert 'iframe src="../map_kernel/kernel_revision_dashboard.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "kernel_revision_dashboard" in meta
    assert meta["kernel_revision_dashboard"]["path"] == str(revision_html)

