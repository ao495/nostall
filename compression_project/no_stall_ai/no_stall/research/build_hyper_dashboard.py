"""Build Hyper Concept dashboard HTML from hyper/mix/concept artifacts."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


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


def _label_map(units: List[Dict[str, Any]]) -> Dict[str, str]:
    m: Dict[str, str] = {}
    for u in units:
        uid = str(u.get("id", "")).strip()
        if not uid:
            continue
        concept = u.get("concept", {}) if isinstance(u.get("concept"), dict) else {}
        name = str(concept.get("name", uid)).strip()
        m[uid] = name[:40]
    return m


def _edge_list(hyper_rows: List[Dict[str, Any]], min_edge: float) -> List[Tuple[str, str, float]]:
    edge_map: Dict[Tuple[str, str], float] = {}
    for row in hyper_rows:
        score = float(row.get("hyper_score", 0.0))
        if score < min_edge:
            continue
        triad = row.get("triad", [])
        if not isinstance(triad, list) or len(triad) != 3:
            continue
        a, b, c = [str(x) for x in triad]
        for x, y in [(a, b), (b, c), (a, c)]:
            key = tuple(sorted([x, y]))
            edge_map[key] = max(edge_map.get(key, 0.0), score)
    return [(a, b, w) for (a, b), w in edge_map.items()]


def _node_positions(nodes: List[str], edges: List[Tuple[str, str, float]]) -> Dict[str, Tuple[float, float]]:
    # Lightweight deterministic radial layout weighted by degree.
    deg = Counter()
    for a, b, _ in edges:
        deg[a] += 1
        deg[b] += 1
    ordered = sorted(nodes, key=lambda n: (-deg.get(n, 0), n))
    n = max(1, len(ordered))
    out: Dict[str, Tuple[float, float]] = {}
    for i, node in enumerate(ordered):
        t = (2.0 * 3.141592653589793 * i) / n
        r = 1.0 + (0.25 * (deg.get(node, 0) / max(1, max(deg.values()) if deg else 1)))
        out[node] = (r * float(__import__("math").cos(t)), r * float(__import__("math").sin(t)))
    return out


def _provenance_heatmap(hyper_rows: List[Dict[str, Any]], top_n: int = 16) -> Dict[str, Any]:
    src_pairs = Counter()
    src_count = Counter()
    for row in hyper_rows:
        srcs = row.get("common_constraint_sources", [])
        if not isinstance(srcs, list):
            continue
        uniq = sorted(set(str(x) for x in srcs if str(x).strip()))
        for s in uniq:
            src_count[s] += 1
        for i in range(len(uniq)):
            for j in range(i, len(uniq)):
                src_pairs[(uniq[i], uniq[j])] += 1
                if i != j:
                    src_pairs[(uniq[j], uniq[i])] += 1
    top_sources = [s for s, _ in src_count.most_common(top_n)]
    z = []
    for sy in top_sources:
        row = []
        for sx in top_sources:
            row.append(src_pairs.get((sy, sx), 0))
        z.append(row)
    return {"sources": top_sources, "z": z}


def _top_table_rows(hyper_rows: List[Dict[str, Any]], labels: Dict[str, str], k: int = 20) -> List[Dict[str, Any]]:
    out = []
    for row in hyper_rows[:k]:
        triad = row.get("triad", [])
        if not isinstance(triad, list) or len(triad) != 3:
            continue
        out.append(
            {
                "triad_ids": triad,
                "triad_labels": [labels.get(str(x), str(x)) for x in triad],
                "hyper_score": row.get("hyper_score", 0.0),
                "pair_scores": row.get("pair_scores", {}),
                "raw_provenance_boost": row.get("raw_provenance_boost"),
                "sigmoid_provenance": row.get("sigmoid_provenance"),
                "provenance_boost": row.get("provenance_boost"),
                "common_sources": row.get("common_constraint_sources", []),
            }
        )
    return out


def _build_payload(hyper_rows: List[Dict[str, Any]], summary: Dict[str, Any], units: List[Dict[str, Any]]) -> Dict[str, Any]:
    labels = _label_map(units)
    edge_threshold = 0.58
    edges = _edge_list(hyper_rows, min_edge=edge_threshold)
    nodes = sorted(set([x for e in edges for x in e[:2]]))
    pos = _node_positions(nodes, edges)

    node_x = []
    node_y = []
    node_text = []
    node_size = []
    deg = Counter()
    for a, b, _ in edges:
        deg[a] += 1
        deg[b] += 1
    for n in nodes:
        x, y = pos.get(n, (0.0, 0.0))
        node_x.append(x)
        node_y.append(y)
        node_text.append(f"{labels.get(n, n)} ({n})")
        node_size.append(10 + (deg.get(n, 0) * 2))

    edge_x = []
    edge_y = []
    for a, b, _w in edges:
        ax, ay = pos.get(a, (0.0, 0.0))
        bx, by = pos.get(b, (0.0, 0.0))
        edge_x.extend([ax, bx, None])
        edge_y.extend([ay, by, None])

    heat = _provenance_heatmap(hyper_rows)
    scores = [float(r.get("hyper_score", 0.0)) for r in hyper_rows]
    raws = [float(r.get("raw_provenance_boost", 0.0) or 0.0) for r in hyper_rows]
    sigs = [float(r.get("sigmoid_provenance", 0.0) or 0.0) for r in hyper_rows if r.get("sigmoid_provenance") is not None]

    return {
        "summary": summary,
        "scores": scores,
        "raw_prov": raws,
        "sigmoid_prov": sigs,
        "network": {
            "edge_x": edge_x,
            "edge_y": edge_y,
            "node_x": node_x,
            "node_y": node_y,
            "node_text": node_text,
            "node_size": node_size,
            "edge_count": len(edges),
            "node_count": len(nodes),
            "edge_threshold": edge_threshold,
        },
        "heatmap": heat,
        "top_rows": _top_table_rows(hyper_rows, labels, k=25),
    }


def _render_html(payload: Dict[str, Any], title: str = "NoStall Hyper Concept Dashboard") -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #f6f8fb;
      --ink: #1f2937;
      --card: #ffffff;
      --line: #d8dde6;
      --acc: #17608f;
    }}
    body {{ margin:0; background:var(--bg); color:var(--ink); font-family:"Segoe UI","Yu Gothic UI",sans-serif; }}
    .wrap {{ max-width:1400px; margin:16px auto; padding:0 14px 22px; }}
    .card {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width: 1100px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    table {{ width:100%; border-collapse:collapse; font-size:12px; }}
    th, td {{ border-bottom:1px solid #e5e7eb; padding:6px; text-align:left; vertical-align:top; }}
    th {{ background:#f3f7fb; position:sticky; top:0; }}
    .tbl-wrap {{ max-height:360px; overflow:auto; border:1px solid #e5e7eb; border-radius:8px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h2>{title}</h2>
      <div>Hyper candidates: <b id="hyper_count"></b> / units: <b id="unit_count"></b> / mix pairs: <b id="mix_count"></b></div>
      <div>Mode: <code id="prov_mode"></code> | history_alpha=<code id="history_alpha"></code> | link_beta=<code id="link_beta"></code></div>
    </div>

    <div class="grid">
      <div class="card"><div id="score_dist"></div></div>
      <div class="card"><div id="prov_dist"></div></div>
    </div>
    <div class="card"><div id="concept_graph"></div></div>
    <div class="card"><div id="prov_heatmap"></div></div>

    <div class="card">
      <h3>Top Hyper Concepts</h3>
      <div class="tbl-wrap">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>triad</th>
              <th>hyper</th>
              <th>pair</th>
              <th>raw->sigmoid</th>
              <th>common_sources</th>
            </tr>
          </thead>
          <tbody id="top_rows"></tbody>
        </table>
      </div>
    </div>
  </div>
<script>
const D = {data};
const S = D.summary || {{}};
document.getElementById("hyper_count").textContent = S.candidate_hyper_count ?? 0;
document.getElementById("unit_count").textContent = S.total_units ?? 0;
document.getElementById("mix_count").textContent = S.total_mix_pairs ?? 0;
document.getElementById("prov_mode").textContent = S.provenance_mode ?? "unknown";
document.getElementById("history_alpha").textContent = S.history_alpha ?? "";
document.getElementById("link_beta").textContent = S.link_beta ?? "";

const base = {{paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)", margin:{{l:50,r:20,t:42,b:40}}}};
Plotly.newPlot("score_dist", [{{x:D.scores, type:"histogram", marker:{{color:"#17608f"}}}}], {{...base, title:"Hyper Score Distribution", xaxis:{{title:"hyper_score"}}, yaxis:{{title:"count"}}}}, {{responsive:true}});
Plotly.newPlot("prov_dist", [
  {{x:D.raw_prov, type:"histogram", name:"raw_provenance", opacity:0.65, marker:{{color:"#8b5cf6"}}}},
  {{x:D.sigmoid_prov, type:"histogram", name:"sigmoid_provenance", opacity:0.65, marker:{{color:"#0f9d58"}}}}
], {{...base, title:"Provenance Distribution", barmode:"overlay"}}, {{responsive:true}});

Plotly.newPlot("concept_graph", [
  {{x:D.network.edge_x, y:D.network.edge_y, mode:"lines", line:{{color:"#9ca3af", width:1}}, hoverinfo:"none", type:"scatter"}},
  {{x:D.network.node_x, y:D.network.node_y, mode:"markers", type:"scatter",
    marker:{{size:D.network.node_size, color:"#17608f", line:{{width:1,color:"#fff"}}}},
    text:D.network.node_text, hovertemplate:"%{{text}}<extra></extra>" }}
], {{...base, title:`Concept Graph (nodes=${{D.network.node_count}}, edges=${{D.network.edge_count}}, thr=${{D.network.edge_threshold}})`, xaxis:{{visible:false}}, yaxis:{{visible:false}}}}, {{responsive:true}});

Plotly.newPlot("prov_heatmap", [
  {{z:D.heatmap.z, x:D.heatmap.sources, y:D.heatmap.sources, type:"heatmap", colorscale:"Blues"}}
], {{...base, title:"Common Constraint Sources Heatmap"}}, {{responsive:true}});

const body = document.getElementById("top_rows");
for (let i = 0; i < D.top_rows.length; i++) {{
  const r = D.top_rows[i];
  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td>${{i+1}}</td>
    <td>${{(r.triad_labels || []).join("<br/>")}}</td>
    <td>${{Number(r.hyper_score || 0).toFixed(4)}}</td>
    <td>ab=${{Number((r.pair_scores||{{}}).ab||0).toFixed(3)}}<br/>bc=${{Number((r.pair_scores||{{}}).bc||0).toFixed(3)}}<br/>ac=${{Number((r.pair_scores||{{}}).ac||0).toFixed(3)}}</td>
    <td>${{Number(r.raw_provenance_boost||0).toFixed(3)}} -> ${{r.sigmoid_provenance==null?'-':Number(r.sigmoid_provenance).toFixed(3)}}</td>
    <td>${{(r.common_sources || []).join("<br/>")}}</td>
  `;
  body.appendChild(tr);
}}
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Hyper Concept dashboard.")
    parser.add_argument("--hyper-jsonl", default="no_stall/research/hyper_concepts.jsonl")
    parser.add_argument("--hyper-summary", default="no_stall/research/hyper_summary.json")
    parser.add_argument("--concept-units", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/hyper_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/hyper_dashboard_data.json")
    args = parser.parse_args()

    hyper_rows = _read_jsonl(Path(args.hyper_jsonl))
    summary = _read_json(Path(args.hyper_summary))
    units = _read_jsonl(Path(args.concept_units))
    payload = _build_payload(hyper_rows, summary, units)
    html = _render_html(payload)

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"hyper_dashboard_html={out_html}")
    print(f"hyper_dashboard_json={out_json}")


if __name__ == "__main__":
    main()
