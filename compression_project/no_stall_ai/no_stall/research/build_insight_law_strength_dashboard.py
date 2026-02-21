"""Build simple dashboard for insight law strength results."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def render_html(summary: Dict[str, Any], rows: List[Dict[str, Any]], src_json: str, src_jsonl: str) -> str:
    top = sorted(rows, key=lambda x: float(x.get("strength", 0.0)), reverse=True)[:10]
    top_lines = []
    for r in top:
        top_lines.append(
            f"<tr><td>{r.get('law_id','')}</td><td>{r.get('label','')}</td>"
            f"<td>{float(r.get('strength',0.0)):.4f}</td><td>{float(r.get('expected_delta',0.0)):.4f}</td>"
            f"<td>{r.get('pattern','')}</td></tr>"
        )
    top_html = "\n".join(top_lines) if top_lines else "<tr><td colspan='5'>no rows</td></tr>"

    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Insight Law Strength</title>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1200px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:12px; margin-bottom:12px; }}
    table {{ border-collapse:collapse; width:100%; }}
    th, td {{ border:1px solid #e5e7eb; padding:6px 8px; font-size:13px; text-align:left; }}
    th {{ background:#f3f4f6; }}
    .mono {{ font-family:Consolas, monospace; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Insight Law Strength</h2>
      <div>summary source: <span class="mono">{src_json}</span></div>
      <div>rows source: <span class="mono">{src_jsonl}</span></div>
      <div>count: {summary.get("count", 0)}</div>
      <div>labels: {json.dumps(summary.get("label_counts", {}), ensure_ascii=False)}</div>
    </div>
    <div class="card">
      <h3>Top Laws</h3>
      <table>
        <thead><tr><th>law_id</th><th>label</th><th>strength</th><th>expected_delta</th><th>pattern</th></tr></thead>
        <tbody>
          {top_html}
        </tbody>
      </table>
    </div>
  </div>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build insight law strength dashboard.")
    parser.add_argument("--input-json", default="no_stall/research/insight_law_strength.json")
    parser.add_argument("--input-jsonl", default="no_stall/research/insight_law_strength.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/insight_law_strength_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/insight_law_strength_dashboard_data.json")
    args = parser.parse_args()

    summary = _read_json(Path(args.input_json))
    rows = _read_jsonl(Path(args.input_jsonl))

    html = render_html(summary, rows, args.input_json, args.input_jsonl)
    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")
    out_json.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")


if __name__ == "__main__":
    main()
