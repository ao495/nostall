"""Build insight dashboard HTML from synthesized insight files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def render_html(summary_text: str, insight_json: Dict[str, Any], src_json: str, src_summary: str) -> str:
    payload = json.dumps(insight_json, ensure_ascii=False, indent=2)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Insight Dashboard</title>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#20262d; }}
    .wrap {{ max-width:1100px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:12px; margin-bottom:12px; }}
    pre {{ white-space:pre-wrap; word-break:break-word; background:#f3f6fb; border-radius:8px; padding:10px; }}
    code {{ white-space:pre-wrap; word-break:break-word; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h2>NoStall Insight Dashboard</h2>
      <div>json source: {src_json}</div>
      <div>summary source: {src_summary}</div>
    </div>
    <div class="card">
      <h3>Summary</h3>
      <pre>{summary_text}</pre>
    </div>
    <div class="card">
      <h3>Insights (JSON)</h3>
      <pre><code>{payload}</code></pre>
    </div>
  </div>
</body>
</html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build insight dashboard.")
    parser.add_argument("--insight-json", default="no_stall/research/insights.json")
    parser.add_argument("--insight-summary", default="no_stall/research/insight_summary.txt")
    parser.add_argument("--output-html", default="no_stall/research/insight_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/insight_dashboard_data.json")
    args = parser.parse_args()

    insight_json = _read_json(Path(args.insight_json))
    summary_text = _read_text(Path(args.insight_summary))
    html = render_html(summary_text, insight_json, args.insight_json, args.insight_summary)

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)

    out_html.write_text(html, encoding="utf-8")
    out_json.write_text(json.dumps(insight_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"insight_dashboard_html={out_html}")
    print(f"insight_dashboard_json={out_json}")


if __name__ == "__main__":
    main()
