from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_civilization_knowledge_evolution_panel(
    tmp_path: Path, monkeypatch
) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    knowledge_html = tmp_path / "civilization_knowledge_evolution_dashboard_v01.html"
    knowledge_html.write_text("<html></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--civilization-knowledge-evolution-dashboard",
            str(knowledge_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Civilization Knowledge-Evolution" in html
    assert 'id="civilization_knowledge_evolution_panel"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "civilization_knowledge_evolution_dashboard" in meta
    assert meta["civilization_knowledge_evolution_dashboard"]["path"] == str(knowledge_html)
