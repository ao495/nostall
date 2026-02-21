from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_research_center


def test_research_center_meta_includes_structure_router(tmp_path: Path, monkeypatch) -> None:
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

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert "structure_router" in meta
    entry = meta["structure_router"]
    assert entry.get("description")
    assert "no_stall/dashboard/structure_strategy_dashboard.json" in entry.get("files", [])

