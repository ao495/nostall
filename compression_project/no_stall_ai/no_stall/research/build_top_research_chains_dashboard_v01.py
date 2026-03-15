from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any, Dict, List

from no_stall.research.ui_action_payload_v01 import (
    build_deepen_action_payload,
    build_rerun_action_payload,
    build_validate_action_payload,
)


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return obj if isinstance(obj, dict) else {}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    inter = len(a.intersection(b))
    union = len(a.union(b))
    return inter / union if union > 0 else 0.0


def _safe_chain_key(chain: Dict[str, Any]) -> str:
    return f"{str(chain.get('root_task_id',''))}::{str(chain.get('law_id',''))}"


def _load_memory_rows_from_duckdb(duckdb_path: str) -> List[Dict[str, Any]]:
    p = Path(duckdb_path)
    if not p.exists():
        return []
    try:
        import duckdb  # type: ignore
    except Exception:
        return []
    conn = duckdb.connect(str(p))
    try:
        rows = conn.execute(
            """
            select
              coalesce(root_task_id, '') as root_task_id,
              coalesce(final_law_id, law_id, '') as law_id,
              coalesce(kinds_text, '') as kinds_text,
              coalesce(phases_text, phase, '') as phases_text,
              coalesce(improvement, 0.0) as improvement,
              coalesce(confidence, 0.0) as confidence,
              coalesce(chain_score, 0.0) as chain_score
            from memory_items_v01
            where memory_type = 'top_chain'
            """
        ).fetchall()
    except Exception:
        return []
    finally:
        conn.close()
    out: List[Dict[str, Any]] = []
    for row in rows:
        out.append(
            {
                "root_task_id": row[0],
                "law_id": row[1],
                "task_kinds": [x for x in str(row[2]).split("|") if x],
                "research_phases": [x for x in str(row[3]).split("|") if x],
                "total_metric_improvement": _safe_float(row[4], 0.0),
                "final_confidence": _safe_float(row[5], 0.0),
                "chain_score": _safe_float(row[6], 0.0),
            }
        )
    return out


def _similarity_score(base: Dict[str, Any], cand: Dict[str, Any]) -> tuple[float, str]:
    base_kinds = {str(x) for x in base.get("task_kinds", []) if str(x).strip()}
    cand_kinds = {str(x) for x in cand.get("task_kinds", []) if str(x).strip()}
    base_phases = {str(x) for x in base.get("research_phases", []) if str(x).strip()}
    cand_phases = {str(x) for x in cand.get("research_phases", []) if str(x).strip()}
    kind_sim = _jaccard(base_kinds, cand_kinds)
    phase_sim = _jaccard(base_phases, cand_phases)
    imp_delta = abs(
        _safe_float(base.get("total_metric_improvement", 0.0), 0.0)
        - _safe_float(cand.get("total_metric_improvement", 0.0), 0.0)
    )
    conf_delta = abs(
        _safe_float(base.get("final_confidence", 0.0), 0.0)
        - _safe_float(cand.get("final_confidence", 0.0), 0.0)
    )
    imp_sim = max(0.0, 1.0 - min(1.0, imp_delta / 0.30))
    conf_sim = max(0.0, 1.0 - min(1.0, conf_delta / 0.50))
    score = (kind_sim * 0.45) + (phase_sim * 0.25) + (imp_sim * 0.20) + (conf_sim * 0.10)
    reasons: List[str] = []
    if kind_sim >= 0.5:
        reasons.append("same kinds")
    if phase_sim >= 0.5:
        reasons.append("same phase pattern")
    if imp_sim >= 0.7:
        reasons.append("close improvement")
    if conf_sim >= 0.7:
        reasons.append("close confidence")
    return score, (" / ".join(reasons) if reasons else "structural similarity")


def _attach_similar_candidates(
    chains: List[Dict[str, Any]],
    memory_rows: List[Dict[str, Any]],
    *,
    similar_limit: int,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for chain in chains:
        base_key = _safe_chain_key(chain)
        scored: List[tuple[float, Dict[str, Any], str]] = []
        for cand in memory_rows:
            cand_key = _safe_chain_key(cand)
            if cand_key == base_key:
                continue
            score, reason = _similarity_score(chain, cand)
            scored.append((score, cand, reason))
        scored.sort(key=lambda x: x[0], reverse=True)
        similar = []
        for score, cand, reason in scored[: max(0, int(similar_limit))]:
            similar.append(
                {
                    "root_task_id": str(cand.get("root_task_id", "")),
                    "law_id": str(cand.get("law_id", "")),
                    "task_kinds": list(cand.get("task_kinds", [])),
                    "research_phases": list(cand.get("research_phases", [])),
                    "similarity": round(score, 4),
                    "reason": reason,
                }
            )
        row = dict(chain)
        row["similar_candidates"] = similar
        out.append(row)
    return out


def _phase_badge(phase: str) -> str:
    p = str(phase).strip().lower()
    color = {
        "exploration": "#2563eb",
        "exploitation": "#15803d",
        "validation": "#7c3aed",
    }.get(p, "#475569")
    return f'<span class="badge" style="border-color:{color};color:{color};">{html.escape(p)}</span>'


def build_top_research_chains_dashboard_v01(
    *,
    chains_json: str = "no_stall/research/top_research_chains_v01.json",
    output_html: str = "no_stall/research/top_research_chains_v01.html",
    memory_duckdb_path: str = "no_stall/research/no_stall_memory_v01.duckdb",
    similar_limit: int = 2,
) -> Dict[str, Any]:
    payload = _read_json(Path(chains_json))
    chains = payload.get("chains", []) if isinstance(payload.get("chains"), list) else []
    memory_rows = _load_memory_rows_from_duckdb(memory_duckdb_path)
    chains = _attach_similar_candidates(chains, memory_rows, similar_limit=max(0, int(similar_limit)))
    chains = [
        {
            **row,
            "validate_action": build_validate_action_payload(row),
            "deepen_action": build_deepen_action_payload(row),
            "rerun_action": build_rerun_action_payload(row),
        }
        for row in chains
    ]
    chains_json_inline = json.dumps(chains, ensure_ascii=False)

    html_doc = f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Top Research Chains v01</title>
  <style>
    :root {{
      --bg:#f4f6fb;
      --panel:#ffffff;
      --text:#1f2937;
      --muted:#64748b;
      --line:#dbe3ef;
      --accent:#0f766e;
    }}
    * {{ box-sizing:border-box; }}
    body {{
      margin:0;
      font-family:"Segoe UI","Yu Gothic UI",sans-serif;
      color:var(--text);
      background:
        radial-gradient(1200px 300px at 20% -10%, #dbeafe 0%, transparent 60%),
        radial-gradient(900px 240px at 90% -20%, #ecfccb 0%, transparent 60%),
        var(--bg);
    }}
    .wrap {{ max-width:1080px; margin:0 auto; padding:20px 14px 28px; }}
    .hero {{
      background:var(--panel);
      border:1px solid var(--line);
      border-radius:14px;
      padding:14px 16px;
      margin-bottom:12px;
    }}
    h1 {{ margin:0 0 6px; font-size:22px; }}
    .sub {{ color:var(--muted); font-size:13px; }}
    .cards {{ display:grid; grid-template-columns:1fr; gap:10px; }}
    .controls {{
      background:var(--panel);
      border:1px solid var(--line);
      border-radius:12px;
      padding:10px 12px;
      margin-bottom:10px;
      display:flex;
      flex-wrap:wrap;
      gap:10px 14px;
      align-items:center;
    }}
    .controls label {{ font-size:12px; color:#334155; font-weight:600; }}
    .controls select, .controls input[type="checkbox"] {{
      margin-left:6px;
    }}
    .controls .count {{ margin-left:auto; font-size:12px; color:#475569; }}
    .card {{
      background:var(--panel);
      border:1px solid var(--line);
      border-radius:12px;
      padding:12px;
    }}
    .head {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }}
    .rank {{ font-weight:700; color:var(--accent); }}
    .score {{ font-weight:700; }}
    .chain {{ font-family:Consolas,monospace; font-size:13px; margin-bottom:8px; word-break:break-all; }}
    .meta {{ font-size:13px; margin-bottom:6px; color:#334155; }}
    .grid {{ display:grid; grid-template-columns:repeat(4,minmax(80px,1fr)); gap:8px; font-size:12px; }}
    .grid > div {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:8px; }}
    .badge {{
      display:inline-block;
      border:1px solid #94a3b8;
      border-radius:999px;
      padding:2px 8px;
      margin-right:6px;
      font-size:11px;
      font-weight:600;
      background:#fff;
    }}
    .reason-badge {{
      display:inline-block;
      border:1px solid #cbd5e1;
      border-radius:999px;
      padding:1px 6px;
      margin-right:4px;
      margin-top:2px;
      font-size:11px;
      color:#334155;
      background:#f8fafc;
    }}
    .actions {{
      margin-top:10px;
      display:flex;
      gap:8px;
      flex-wrap:wrap;
    }}
    .action-btn {{
      display:inline-block;
      border:1px solid #0f766e;
      border-radius:8px;
      padding:6px 10px;
      font-size:12px;
      font-weight:600;
      color:#0f766e;
      background:#ecfeff;
      text-decoration:none;
    }}
    .action-btn:hover {{
      background:#ccfbf1;
    }}
  </style>
</head>
<body>
  <main class="wrap">
    <section class="hero">
      <h1>Top Research Chains</h1>
      <div class="sub">source: {html.escape(str(payload.get("source_map_jsonl", "")))}</div>
      <div class="sub">chain_count={int(payload.get("chain_count", 0))} / top_n={int(payload.get("top_n", 0))}</div>
    </section>
    <section class="controls">
      <label>Top N
        <select id="topNFilter">
          <option value="10">10</option>
          <option value="20">20</option>
          <option value="50">50</option>
          <option value="all">All</option>
        </select>
      </label>
      <label>Phase
        <select id="phaseFilter">
          <option value="all">all</option>
          <option value="exploration">exploration</option>
          <option value="exploitation">exploitation</option>
          <option value="validation">validation</option>
        </select>
      </label>
      <label>
        <input id="lawOnlyFilter" type="checkbox" />
        lawありのみ
      </label>
      <div id="resultCount" class="count"></div>
    </section>
    <section class="cards">
      <div id="cardsRoot" class="cards"></div>
    </section>
  </main>
  <script>
    const CHAINS = {chains_json_inline};
    const root = document.getElementById("cardsRoot");
    const countEl = document.getElementById("resultCount");
    const topNEl = document.getElementById("topNFilter");
    const phaseEl = document.getElementById("phaseFilter");
    const lawOnlyEl = document.getElementById("lawOnlyFilter");
    const escapeHtml = (s) => String(s ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
    const phaseBadge = (p) => {{
      const phase = String(p || "unknown").toLowerCase();
      const color = {{
        exploration: "#2563eb",
        exploitation: "#15803d",
        validation: "#7c3aed",
      }}[phase] || "#475569";
      return `<span class="badge" style="border-color:${{color}};color:${{color}};">${{escapeHtml(phase)}}</span>`;
    }};
    const reasonBadges = (reasonText) => {{
      const parts = String(reasonText || "")
        .split("/")
        .map((x) => x.trim())
        .filter(Boolean);
      if (!parts.length) {{
        return `<span class="reason-badge">structural similarity</span>`;
      }}
      return parts.map((p) => `<span class="reason-badge">${{escapeHtml(p)}}</span>`).join("");
    }};
    const actionButton = (row, idx, field, label, prefix) => {{
      if (!row || typeof row !== "object" || !row[field]) {{
        return `<span class="action-btn" style="opacity:.5;border-color:#94a3b8;color:#64748b;background:#f8fafc;">${{escapeHtml(label)}} unavailable</span>`;
      }}
      const filename = `${{prefix}}_${{String(row.root_task_id || ("chain_" + (idx + 1)))}}_${{String(row.law_id || "no_law")}}.json`;
      const payload = encodeURIComponent(JSON.stringify(row[field], null, 2));
      return `<a class="action-btn" download="${{escapeHtml(filename)}}" href="data:application/json;charset=utf-8,${{payload}}">${{escapeHtml(label)}} JSON</a>`;
    }};
    const render = () => {{
      const topN = topNEl.value;
      const phase = phaseEl.value;
      const lawOnly = !!lawOnlyEl.checked;
      let rows = CHAINS.filter((row) => {{
        const phases = Array.isArray(row.research_phases) ? row.research_phases.map((x) => String(x).toLowerCase()) : [];
        if (phase !== "all" && !phases.includes(phase)) {{
          return false;
        }}
        if (lawOnly && !row.law_id) {{
          return false;
        }}
        return true;
      }});
      if (topN !== "all") {{
        rows = rows.slice(0, Number(topN));
      }}
      countEl.textContent = `showing ${{rows.length}} / total ${{CHAINS.length}}`;
      if (!rows.length) {{
        root.innerHTML = `<div class="card"><b>No research chains found.</b><div class="meta">Research map has no linked task→law chain yet. Run queue worker / evaluator to generate chain data.</div></div>`;
        return;
      }}
      root.innerHTML = rows.map((row, idx) => {{
        const taskIds = Array.isArray(row.chain_task_ids) ? row.chain_task_ids.map((x) => String(x)) : [];
        const chainText = [...taskIds, row.law_id || ""].filter(Boolean).join(" → ");
        const kinds = (Array.isArray(row.task_kinds) ? row.task_kinds : []).join(" → ");
        const phases = (Array.isArray(row.research_phases) ? row.research_phases : []);
        const phaseBadges = phases.length ? phases.map(phaseBadge).join("") : `<span class="badge">unknown</span>`;
        const gain = Number(row.total_metric_improvement || 0);
        const conf = Number(row.final_confidence || 0);
        const score = Number(row.chain_score || 0);
        const length = Number(row.chain_length || 0);
        return `
          <article class="card">
            <div class="head">
              <div class="rank">#${{idx + 1}}</div>
              <div class="score">score: ${{score.toFixed(4)}}</div>
            </div>
            <div class="chain">${{escapeHtml(chainText)}}</div>
            <div class="meta"><b>kinds:</b> ${{escapeHtml(kinds)}}</div>
            <div class="meta"><b>phases:</b> ${{phaseBadges}}</div>
            <div class="grid">
              <div><b>root</b><div>${{escapeHtml(row.root_task_id || "")}}</div></div>
              <div><b>length</b><div>${{length}}</div></div>
              <div><b>improvement</b><div>+${{gain.toFixed(4)}}</div></div>
              <div><b>confidence</b><div>${{conf.toFixed(4)}}</div></div>
            </div>
            <div class="meta"><b>Similar chain candidates</b></div>
            ${{(Array.isArray(row.similar_candidates) && row.similar_candidates.length)
                ? `<ul class="meta">${{row.similar_candidates.map((s) => `<li>${{escapeHtml(String(s.root_task_id || ""))}} → ${{escapeHtml(String(s.law_id || ""))}} (similarity: ${{Number(s.similarity || 0).toFixed(2)}})<div>${{reasonBadges(s.reason)}}</div></li>`).join("")}}</ul>`
                : `<div class="meta">No similar candidates.</div>`}}
            <div class="actions">
              ${{actionButton(row, idx, "validate_action", "Validate", "validate")}}
              ${{actionButton(row, idx, "deepen_action", "Deepen", "deepen")}}
              ${{actionButton(row, idx, "rerun_action", "Rerun", "rerun")}}
            </div>
          </article>
        `;
      }}).join("");
    }};
    topNEl.addEventListener("change", render);
    phaseEl.addEventListener("change", render);
    lawOnlyEl.addEventListener("change", render);
    render();
  </script>
</body>
</html>
"""
    out = Path(output_html)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_doc, encoding="utf-8")
    return {
        "ok": True,
        "output_html": str(out),
        "chain_count": len(chains),
        "memory_row_count": len(memory_rows),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Build Top Research Chains dashboard v01.")
    p.add_argument("--chains-json", default="no_stall/research/top_research_chains_v01.json")
    p.add_argument("--output-html", default="no_stall/research/top_research_chains_v01.html")
    p.add_argument("--memory-duckdb-path", default="no_stall/research/no_stall_memory_v01.duckdb")
    p.add_argument("--similar-limit", type=int, default=2)
    args = p.parse_args()
    result = build_top_research_chains_dashboard_v01(
        chains_json=args.chains_json,
        output_html=args.output_html,
        memory_duckdb_path=args.memory_duckdb_path,
        similar_limit=max(0, int(args.similar_limit)),
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
