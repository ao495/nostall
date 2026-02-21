from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_structure_strategy_tab_and_panel(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    structure_html = tmp_path / "structure_strategy_dashboard.html"
    structure_html.write_text("<html></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--structure-strategy-dashboard",
            str(structure_html),
        ],
    )

    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Structure Strategy" in html
    assert 'id="structure_strategy_panel"' in html
    assert 'iframe src="structure_strategy_dashboard.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "structure_strategy_dashboard" in meta
    entry = meta["structure_strategy_dashboard"]
    assert isinstance(entry.get("files"), list)
    assert "no_stall/dashboard/structure_strategy_dashboard.html" in entry["files"]
