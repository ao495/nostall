from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_includes_rule_evolution_panel(tmp_path: Path, monkeypatch) -> None:
    out_html = tmp_path / "research_center.html"
    out_meta = tmp_path / "research_center_meta.json"
    evo_html = tmp_path / "rule_evolution_monitor.html"
    evo_html.write_text("<html></html>", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_research_center.py",
            "--output-html",
            str(out_html),
            "--output-meta",
            str(out_meta),
            "--rule-evolution-dashboard",
            str(evo_html),
        ],
    )
    build_research_center.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Rule Evolution" in html
    assert 'id="rule_evolution_panel"' in html
    assert 'iframe src="../research/rule_evolution_monitor.html"' in html

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "rule_evolution_dashboard" in meta
    assert meta["rule_evolution_dashboard"]["path"] == str(evo_html)

