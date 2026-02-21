from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def build_dashboard(
    *,
    candidates_json: Path,
    output_html: Path,
) -> Path:
    data = _read_json(candidates_json)
    rows: List[Dict[str, Any]] = list(data.get("candidates", []) or [])
    html_rows = []
    for r in rows:
        html_rows.append(
            "<tr>"
            f"<td>{r.get('id','')}</td>"
            f"<td>{(r.get('then') or {}).get('next_mode','')}</td>"
            f"<td>{r.get('confidence','')}</td>"
            f"<td>{(r.get('meta') or {}).get('support','')}</td>"
            f"<td>{(r.get('meta') or {}).get('pattern_score','')}</td>"
            "</tr>"
        )
    body = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Kernel Law Discovery</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:16px}}
table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ddd;padding:6px 8px;font-size:12px}}
th{{background:#f3f3f3;text-align:left}}
.meta{{font-size:12px;color:#555;margin-bottom:10px}}
</style></head><body>
<h2>Kernel Law Discovery</h2>
<div class="meta">generated_at={data.get('generated_at','')} rows={data.get('rows',0)}</div>
<table>
<thead><tr><th>rule_id</th><th>next_mode</th><th>confidence</th><th>support</th><th>pattern_score</th></tr></thead>
<tbody>{''.join(html_rows)}</tbody>
</table>
</body></html>"""
    output_html.parent.mkdir(parents=True, exist_ok=True)
    output_html.write_text(body, encoding="utf-8")
    return output_html


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates-json", default="no_stall/map_kernel/law_candidates_latest.json")
    parser.add_argument("--output-html", default="no_stall/research/kernel_law_discovery_dashboard.html")
    args = parser.parse_args()
    out = build_dashboard(
        candidates_json=Path(args.candidates_json),
        output_html=Path(args.output_html),
    )
    print(f"kernel_law_discovery_dashboard={out}")


if __name__ == "__main__":
    main()

