from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_kernel_longitudinal_tab(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    evo_html = tmp_path / "kernel_longitudinal_dashboard.html"
    evo_html.write_text("<html><body>kernel-evolution</body></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--kernel-longitudinal-dashboard",
            str(evo_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Kernel Evolution" in html
    assert 'id="kernel_longitudinal_dashboard_panel"' in html
    assert 'iframe src="../map_kernel/kernel_longitudinal_dashboard.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "kernel_longitudinal_dashboard" in meta
    assert meta["kernel_longitudinal_dashboard"]["path"] == str(evo_html)

