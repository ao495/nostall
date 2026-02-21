# no_stall_ai/no_stall/dashboard/data_loader.py
"""
共通データモデル - pipeline_metrics.jsonl と selftest_daemon.log から統計を集約
"""
from __future__ import annotations

import json
import pathlib
import statistics
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any

BASE_DIR = pathlib.Path(__file__).resolve().parents[3]  # compression_project
PIPELINE_METRICS_PATH = BASE_DIR / "no_stall_ai" / "no_stall" / "logs" / "pipeline_metrics.jsonl"
SELFTEST_LOG_PATH = BASE_DIR / "logs" / "selftest_daemon.log"


@dataclass
class MiniStats:
    calls: int = 0
    errors: int = 0
    avg_latency_ms: float = 0.0
    last_used: Optional[datetime] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "calls": self.calls,
            "errors": self.errors,
            "avg_latency_ms": round(self.avg_latency_ms, 2),
            "last_used": self.last_used.isoformat() if self.last_used else None,
        }


@dataclass
class RoleDepthStats:
    calls: int = 0
    avg_latency_ms: float = 0.0
    drift_scores: List[float] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "calls": self.calls,
            "avg_latency_ms": round(self.avg_latency_ms, 2),
            "avg_drift": round(statistics.mean(self.drift_scores), 3) if self.drift_scores else None,
        }


@dataclass
class ClusterHealth:
    status: str
    last_selftest: Optional[datetime]
    last_errors: List[str] = field(default_factory=list)
    last_warnings: List[str] = field(default_factory=list)


@dataclass
class DashboardMetrics:
    generated_at: datetime
    total_requests: int
    success_rate: float
    avg_latency_ms: float
    avg_drift_score: Optional[float]
    roles: Dict[str, int]
    clarify_by_depth: Dict[str, RoleDepthStats]
    mini_stats: Dict[str, MiniStats]
    cluster_health: ClusterHealth

    def as_dict(self) -> Dict[str, Any]:
        return {
            "generated_at": self.generated_at.isoformat(),
            "total_requests": self.total_requests,
            "success_rate": round(self.success_rate, 3),
            "avg_latency_ms": round(self.avg_latency_ms, 2),
            "avg_drift_score": (
                round(self.avg_drift_score, 3) if self.avg_drift_score is not None else None
            ),
            "roles": self.roles,
            "clarify_by_depth": {
                depth: s.as_dict() for depth, s in self.clarify_by_depth.items()
            },
            "mini_stats": {mid: s.as_dict() for mid, s in self.mini_stats.items()},
            "cluster_health": {
                "status": self.cluster_health.status,
                "last_selftest": (
                    self.cluster_health.last_selftest.isoformat()
                    if self.cluster_health.last_selftest
                    else None
                ),
                "last_errors": self.cluster_health.last_errors,
                "last_warnings": self.cluster_health.last_warnings,
            },
        }


def _parse_iso(ts: str) -> Optional[datetime]:
    """ISO形式のタイムスタンプをパース"""
    try:
        # Z付きの場合は+00:00に変換
        ts_clean = ts.replace("Z", "+00:00")
        return datetime.fromisoformat(ts_clean)
    except Exception:
        return None


def load_pipeline_metrics(limit: int = 500) -> List[Dict[str, Any]]:
    """pipeline_metrics.jsonlからメトリクスを読み込む"""
    if not PIPELINE_METRICS_PATH.exists():
        return []

    try:
        lines: List[str] = PIPELINE_METRICS_PATH.read_text(encoding="utf-8").splitlines()
        # 後ろから limit 件だけ
        lines = lines[-limit:]
        events: List[Dict[str, Any]] = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return events
    except Exception as e:
        print(f"[Dashboard] Failed to load pipeline metrics: {e}")
        return []


def load_selftest_snapshot() -> ClusterHealth:
    """selftest_daemon.logから最新の状態を取得"""
    if not SELFTEST_LOG_PATH.exists():
        return ClusterHealth(status="unknown", last_selftest=None)

    last_line = ""
    try:
        with SELFTEST_LOG_PATH.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if line.strip():
                    last_line = line
    except Exception:
        return ClusterHealth(status="unknown", last_selftest=None)

    # ログ形式に応じてパターンを軽く吸収
    last_errors: List[str] = []
    last_warnings: List[str] = []
    status = "unknown"
    last_ts: Optional[datetime] = None

    if last_line:
        if "Status: ok" in last_line or "✅" in last_line:
            status = "ok"
        elif "Status: warning" in last_line or "⚠️" in last_line:
            status = "warning"
        elif "Status: error" in last_line or "❌" in last_line:
            status = "error"

        # 先頭にタイムスタンプっぽいものがあればそこから取る
        try:
            parts = last_line.split("]", 1)
            if parts and parts[0].startswith("["):
                ts_str = parts[0].strip("[]")
                last_ts = _parse_iso(ts_str) or datetime.now()
        except Exception:
            last_ts = datetime.now()

        if "Warning:" in last_line or "WARNING" in last_line:
            last_warnings.append(last_line.strip())
        if "Error:" in last_line or "ERROR" in last_line:
            last_errors.append(last_line.strip())

    return ClusterHealth(status=status, last_selftest=last_ts, last_errors=last_errors, last_warnings=last_warnings)


def build_dashboard_metrics() -> DashboardMetrics:
    """ダッシュボード用メトリクスを構築"""
    events = load_pipeline_metrics()
    total = len(events)
    if total == 0:
        return DashboardMetrics(
            generated_at=datetime.now(),
            total_requests=0,
            success_rate=0.0,
            avg_latency_ms=0.0,
            avg_drift_score=None,
            roles={},
            clarify_by_depth={},
            mini_stats={},
            cluster_health=load_selftest_snapshot(),
        )

    latencies: List[float] = []
    drifts: List[float] = []

    roles_counter: Dict[str, int] = {}
    clarify_by_depth: Dict[str, RoleDepthStats] = {}
    mini_stats: Dict[str, MiniStats] = {}

    success_count = 0

    for ev in events:
        if ev.get("success") is True or ev.get("status") == "ok":
            success_count += 1

        latency = ev.get("pipeline_latency_ms") or ev.get("latency_ms") or 0.0
        latencies.append(float(latency))

        drift = ev.get("context_drift_score") or ev.get("drift_score")
        if isinstance(drift, (int, float)):
            drifts.append(float(drift))

        # role カウント（clarify/commit/optimizer/reviewerなど）
        for key in ("clarify_role", "commit_role", "role_role"):
            r = ev.get(key)
            if r:
                roles_counter[r] = roles_counter.get(r, 0) + 1

        # depth別 clarify
        c_depth = ev.get("clarify_depth")
        if c_depth is not None:
            dkey = str(c_depth)
            rs = clarify_by_depth.setdefault(dkey, RoleDepthStats())
            rs.calls += 1
            # latency は仮に同じ pipeline_latency を入れる（必要なら別フィールドに）
            if rs.avg_latency_ms == 0.0:
                rs.avg_latency_ms = float(latency)
            else:
                # 簡易移動平均
                rs.avg_latency_ms = (rs.avg_latency_ms * (rs.calls - 1) + float(latency)) / rs.calls
            if isinstance(drift, (int, float)):
                rs.drift_scores.append(float(drift))

        # mini 別 stats（clarify と commit）
        for mini_key, latency_key in (
            ("clarify_mini_id", "latency_ms"),
            ("commit_mini_id", "latency_ms"),
        ):
            mid = ev.get(mini_key)
            if not mid:
                continue
            ms = mini_stats.setdefault(mid, MiniStats())
            ms.calls += 1
            mlat = float(ev.get(latency_key) or latency)
            if ms.avg_latency_ms == 0.0:
                ms.avg_latency_ms = mlat
            else:
                ms.avg_latency_ms = (ms.avg_latency_ms * (ms.calls - 1) + mlat) / ms.calls
            ts = ev.get("timestamp") or ev.get("created_at")
            if ts:
                d = _parse_iso(ts)
                if d and (not ms.last_used or d > ms.last_used):
                    ms.last_used = d

        # エラーカウント（あれば）
        error_mini = ev.get("error_mini_id")
        if error_mini:
            ms = mini_stats.setdefault(error_mini, MiniStats())
            ms.errors += 1

    success_rate = success_count / total if total else 0.0
    avg_latency_ms = statistics.mean(latencies) if latencies else 0.0
    avg_drift_score = statistics.mean(drifts) if drifts else None

    return DashboardMetrics(
        generated_at=datetime.now(),
        total_requests=total,
        success_rate=success_rate,
        avg_latency_ms=avg_latency_ms,
        avg_drift_score=avg_drift_score,
        roles=roles_counter,
        clarify_by_depth=clarify_by_depth,
        mini_stats=mini_stats,
        cluster_health=load_selftest_snapshot(),
    )














