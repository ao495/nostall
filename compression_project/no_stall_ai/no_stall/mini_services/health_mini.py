# no_stall_ai/no_stall/mini_services/health_mini.py
"""
Health Mini
クラスタ全体の健康状態を監視・集計する「主治医」Miniサービス
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from fastapi import FastAPI, Query

BASE_DIR = Path(__file__).resolve().parents[3]  # compression_project ルート想定
NOSTALL_DIR = BASE_DIR / ".nostall"
MEMORY_DIR = NOSTALL_DIR / "memory"
HEALTH_DIR = NOSTALL_DIR / "health"

NOSTALL_DIR.mkdir(parents=True, exist_ok=True)
MEMORY_DIR.mkdir(parents=True, exist_ok=True)
HEALTH_DIR.mkdir(parents=True, exist_ok=True)

CLUSTER_MINIS_FILE = NOSTALL_DIR / "cluster_minis.json"
MINI_STATS_FILE = MEMORY_DIR / "mini_stats.json"

SUMMARY_JSON = HEALTH_DIR / "cluster_health_latest.json"
SUMMARY_MD = HEALTH_DIR / "cluster_health_latest.md"

DEFAULT_HOST = "127.0.0.1"

# 既知の重要コンポーネント（cluster_minis.json に無くてもチェックする）
CRITICAL_SERVICES = [
    {"id": "hub", "role": "hub", "port": 8100},
    {"id": "commander", "role": "commander", "port": 8200},
]


@dataclass
class ProbeResult:
    mini_id: str
    role: str
    host: str
    port: int
    status: str  # "up" / "down"
    latency_ms: Optional[float]
    detail: Optional[str] = None
    errors: int = 0  # mini_stats と連携
    last_seen: Optional[str] = None


app = FastAPI(title="NoStall Health Mini", version="0.1.0")


# ─────────────────────────────
# ユーティリティ
# ─────────────────────────────

def _load_json(path: Path, default):
    """JSONファイルを読み込む"""
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def load_cluster_minis() -> List[Dict[str, Any]]:
    """
    .nostall/cluster_minis.json から Mini 構成を読み込む。
    想定フォーマット:
      - list[ { "id": str, "role": str, "port": int, ... }, ... ]
      - or { "minis": [ ... ] }
    """
    data = _load_json(CLUSTER_MINIS_FILE, default=[])
    minis: List[Dict[str, Any]] = []

    if isinstance(data, dict) and "minis" in data:
        raw = data.get("minis") or []
    else:
        raw = data

    if isinstance(raw, dict):
        # {"id": {...}} 形式の場合も一応吸収
        for mid, meta in raw.items():
            meta = dict(meta or {})
            meta.setdefault("id", mid)
            minis.append(meta)
    elif isinstance(raw, list):
        for meta in raw:
            if not isinstance(meta, dict):
                continue
            minis.append(meta)

    # 重要サービス（hub, commander）が ClusterMinis に居なければ追加
    known_ids = {m.get("id") for m in minis}
    for s in CRITICAL_SERVICES:
        if s["id"] not in known_ids:
            minis.append({"id": s["id"], "role": s["role"], "port": s["port"]})

    return minis


def load_mini_stats() -> Dict[str, Any]:
    """
    .nostall/memory/mini_stats.json から Mini 統計情報を取得
    想定フォーマット:
      { "<mini_id>": { "role": ..., "errors": ..., "latency_avg": ..., "last_seen": ... }, ... }
    """
    data = _load_json(MINI_STATS_FILE, default={})
    if isinstance(data, dict):
        return data
    return {}


def probe_health_endpoint(mini_id: str, role: str, host: str, port: int, timeout: float = 2.0) -> ProbeResult:
    """各 Mini / サービスの /health を叩いて状態を確認"""
    url = f"http://{host}:{port}/health"
    start = time.perf_counter()
    try:
        resp = requests.get(url, timeout=timeout)
        latency_ms = (time.perf_counter() - start) * 1000.0
    except Exception as e:
        return ProbeResult(
            mini_id=mini_id,
            role=role,
            host=host,
            port=port,
            status="down",
            latency_ms=None,
            detail=str(e),
        )

    if not resp.ok:
        return ProbeResult(
            mini_id=mini_id,
            role=role,
            host=host,
            port=port,
            status="down",
            latency_ms=latency_ms,
            detail=f"HTTP {resp.status_code}",
        )

    detail = None
    try:
        data = resp.json()
        if isinstance(data, dict):
            # status フィールドがあれば利用
            if data.get("status") not in (None, "ok", "healthy"):
                detail = f"health_status={data.get('status')}"
    except Exception:
        data = None

    return ProbeResult(
        mini_id=mini_id,
        role=role,
        host=host,
        port=port,
        status="up",
        latency_ms=latency_ms,
        detail=detail,
    )


def detect_trends(stats: Dict[str, Any], results: List[ProbeResult]) -> Dict[str, str]:
    """遅延上昇・エラー急増などの兆候を検出"""
    warnings: Dict[str, str] = {}
    
    # 結果から遅延が大きいMiniを検出
    for r in results:
        if r.latency_ms and r.latency_ms > 1000.0:  # 1秒以上の遅延
            warnings[r.mini_id] = "latency rising"
    
    # 統計からエラー急増を検出
    for mini_id, s in stats.items():
        errors = s.get("errors", 0)
        if errors >= 3:
            warnings[mini_id] = "error spike"
    
    return warnings


def compute_cluster_health() -> Dict[str, Any]:
    """
    クラスタ全体の状態を集計し、スコアと内訳を返す。
    - up / down / slow のカウント
    - Miniごとの統計
    - 総合スコア (0-100)
    """
    minis_cfg = load_cluster_minis()
    mini_stats = load_mini_stats()

    results: List[ProbeResult] = []
    for meta in minis_cfg:
        mini_id = str(meta.get("id") or meta.get("name") or "unknown")
        role = str(meta.get("role") or "unknown")
        port = int(meta.get("port") or 0)
        host = str(meta.get("host") or DEFAULT_HOST)

        if port <= 0:
            continue

        r = probe_health_endpoint(mini_id=mini_id, role=role, host=host, port=port)
        # mini_stats 情報をマージ
        stats = mini_stats.get(mini_id) or {}
        r.errors = int(stats.get("errors", 0) or 0)
        last_seen = stats.get("last_seen")
        if isinstance(last_seen, (int, float)):
            # epoch 秒の可能性
            try:
                dt = datetime.fromtimestamp(last_seen)
                r.last_seen = dt.isoformat()
            except Exception:
                r.last_seen = str(last_seen)
        elif isinstance(last_seen, str):
            r.last_seen = last_seen

        results.append(r)

    # 集計
    total = len(results)
    up_count = sum(1 for r in results if r.status == "up")
    down_count = total - up_count
    slow_count = sum(1 for r in results if (r.latency_ms is not None and r.latency_ms > 1000.0))
    error_minis = sum(1 for r in results if r.errors > 0)

    # スコア計算（適当だが直感的な重み付け）
    score = 100
    score -= down_count * 20
    score -= slow_count * 5
    score -= error_minis * 8
    if score < 0:
        score = 0
    
    # 兆候検出（早期警告）
    warnings = detect_trends(mini_stats, results)

    summary = {
        "generated_at": datetime.utcnow().isoformat(),
        "total_minis": total,
        "up": up_count,
        "down": down_count,
        "slow_over_1s": slow_count,
        "error_minis": error_minis,
        "score": score,
        "warnings": warnings,
        "details": [asdict(r) for r in results],
    }

    SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    SUMMARY_MD.write_text(render_health_markdown(summary), encoding="utf-8")

    return summary


def render_health_markdown(summary: Dict[str, Any]) -> str:
    """クラスタ健康レポートを Markdown で整形"""
    lines: List[str] = []
    lines.append("# NoStall Cluster Health Report")
    lines.append("")
    lines.append(f"- Generated at: {summary.get('generated_at')}")
    lines.append(f"- Total minis: {summary.get('total_minis')}")
    lines.append(f"- Up: {summary.get('up')}")
    lines.append(f"- Down: {summary.get('down')}")
    lines.append(f"- Slow (>1s): {summary.get('slow_over_1s')}")
    lines.append(f"- Minis with errors: {summary.get('error_minis')}")
    lines.append(f"- Health score: {summary.get('score')}/100")
    lines.append("")

    lines.append("## Minis")
    details: List[Dict[str, Any]] = summary.get("details") or []
    for r in details:
        lines.append(f"- **{r.get('mini_id')}** ({r.get('role')})")
        lines.append(f"  - status: {r.get('status')}")
        lines.append(f"  - addr: {r.get('host')}:{r.get('port')}")
        lat = r.get("latency_ms")
        lines.append(f"  - latency: {lat:.1f} ms" if isinstance(lat, (int, float)) else "  - latency: -")
        lines.append(f"  - errors: {r.get('errors')}")
        if r.get("last_seen"):
            lines.append(f"  - last_seen: {r.get('last_seen')}")
        if r.get("detail"):
            lines.append(f"  - note: {r.get('detail')}")
        lines.append("")

    return "\n".join(lines)


# ─────────────────────────────
# FastAPI エンドポイント
# ─────────────────────────────

@app.get("/health")
def health():
    """Health Mini 自身のヘルスチェック"""
    return {
        "status": "ok",
        "cluster_minis_file_exists": CLUSTER_MINIS_FILE.exists(),
        "mini_stats_exists": MINI_STATS_FILE.exists(),
    }


@app.get("/cluster/health")
def cluster_health():
    """クラスタ全体の健康状態を集計して返す"""
    summary = compute_cluster_health()
    return {"status": "ok", "summary": summary}


@app.get("/cluster/score")
def cluster_score():
    """スコアだけ欲しいとき用の軽量API"""
    summary = compute_cluster_health()
    return {"status": "ok", "score": summary.get("score")}


@app.get("/cluster/report")
def cluster_report():
    """
    Markdown レポートを再生成して、パスを返す。
    （ファイル自体は .nostall/health 配下に保存）
    """
    summary = compute_cluster_health()
    return {
        "status": "ok",
        "summary_file_json": str(SUMMARY_JSON),
        "summary_file_md": str(SUMMARY_MD),
        "score": summary.get("score"),
    }

