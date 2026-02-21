from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.research import build_reasoner_daily_report


def test_reasoner_daily_report_contains_chart_sections(tmp_path: Path, monkeypatch) -> None:
    out_json = tmp_path / "reasoner_daily_report.json"
    out_html = tmp_path / "reasoner_daily_report.html"
    out_data = tmp_path / "reasoner_daily_report_data.json"

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_reasoner_daily_report.py",
            "--days",
            "1",
            "--output-json",
            str(out_json),
            "--output-html",
            str(out_html),
            "--output-data-json",
            str(out_data),
        ],
    )

    build_reasoner_daily_report.main()

    html = out_html.read_text(encoding="utf-8")
    assert "Core Score Before / After" in html
    assert 'id="core_score_chart"' in html
    assert 'id="policy_success_chart"' in html
    assert 'id="policy_source_chart"' in html
    assert 'id="drift_chart"' in html
    assert 'id="rule_hits_chart"' in html
    assert "const D =" in html

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert "report" in payload
