"""adaptive.py - 動的しきい値レイヤー"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Any, List
import statistics
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
LOG_DIR = BASE_DIR.parent.parent.parent.parent / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

HEALTH_LOG_PATH = LOG_DIR / "nano_health.jsonl"
ADAPTIVE_CONFIG_PATH = BASE_DIR / "adaptive_config.json"


@dataclass
class Thresholds:
    latency_ms: float
    cpu_percent: float
    memory_percent: float
    samples: int
    updated_at: str


def _clamp(v: float, lo: float, hi: float) -> float:
    """値を範囲内にクランプ"""
    return max(lo, min(hi, v))


def load_adaptive_thresholds() -> Dict[str, Thresholds]:
    """保存済みの動的しきい値を読み込む"""
    if not ADAPTIVE_CONFIG_PATH.exists():
        return {}
    
    try:
        data = json.loads(ADAPTIVE_CONFIG_PATH.read_text(encoding="utf-8"))
        result: Dict[str, Thresholds] = {}
        
        for mini, cfg in data.items():
            result[mini] = Thresholds(
                latency_ms=cfg.get("latency_ms", 500.0),
                cpu_percent=cfg.get("cpu_percent", 90.0),
                memory_percent=cfg.get("memory_percent", 95.0),
                samples=cfg.get("samples", 0),
                updated_at=cfg.get("updated_at", ""),
            )
        return result
    except Exception:
        return {}


def save_adaptive_thresholds(thresholds: Dict[str, Thresholds]) -> None:
    """動的しきい値を保存"""
    payload = {mini: asdict(th) for mini, th in thresholds.items()}
    ADAPTIVE_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ADAPTIVE_CONFIG_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def _load_recent_health(window: int = 500) -> List[Dict[str, Any]]:
    """最近のヘルスログを読み込む"""
    if not HEALTH_LOG_PATH.exists():
        return []
    
    try:
        lines = HEALTH_LOG_PATH.read_text(encoding="utf-8").splitlines()
        recent = lines[-window:]
        records: List[Dict[str, Any]] = []
        
        for line in recent:
            if line.strip():
                try:
                    records.append(json.loads(line))
                except Exception:
                    continue
        
        return records
    except Exception:
        return []


def recompute_from_log(window: int = 500) -> Dict[str, Thresholds]:
    """nano_health.jsonl から mini ごとの動的しきい値を再計算"""
    records = _load_recent_health(window)
    if not records:
        return {}
    
    # Miniごとにグループ化
    by_mini: Dict[str, List[Dict[str, Any]]] = {}
    for rec in records:
        mini = rec.get("mini") or rec.get("mini_name") or "unknown"
        by_mini.setdefault(mini, []).append(rec)
    
    now = datetime.now().isoformat()
    result: Dict[str, Thresholds] = {}
    
    for mini, recs in by_mini.items():
        # 各指標を抽出
        latencies = [r.get("latency_ms", -1) for r in recs if r.get("latency_ms", -1) >= 0]
        cpus = [r.get("cpu", 0.0) for r in recs if r.get("cpu") is not None]
        mems = [r.get("mem", 0.0) for r in recs if r.get("mem") is not None]
        
        if not latencies:
            continue
        
        def _safe_stats(values: List[float]):
            """安全な統計計算"""
            if not values:
                return 0.0, 0.0
            if len(values) == 1:
                return values[0], 0.0
            try:
                return statistics.mean(values), statistics.pstdev(values)
            except Exception:
                return statistics.mean(values), 0.0
        
        avg_lat, std_lat = _safe_stats(latencies)
        avg_cpu, std_cpu = _safe_stats(cpus)
        avg_mem, std_mem = _safe_stats(mems)
        
        # 平均＋ασベースで計算
        latency_thr = _clamp(avg_lat + 3 * std_lat, 200.0, 2000.0)
        cpu_thr = _clamp(avg_cpu + 2 * std_cpu, 70.0, 99.0)
        mem_thr = _clamp(avg_mem + 2 * std_mem, 80.0, 99.0)
        
        result[mini] = Thresholds(
            latency_ms=latency_thr,
            cpu_percent=cpu_thr,
            memory_percent=mem_thr,
            samples=len(recs),
            updated_at=now,
        )
    
    save_adaptive_thresholds(result)
    return result


def get_effective_thresholds(mini_name: str) -> Thresholds:
    """miniごとの有効しきい値を返す（なければデフォルト）"""
    current = load_adaptive_thresholds()
    if mini_name in current:
        return current[mini_name]
    
    # デフォルト（従来固定値）
    return Thresholds(
        latency_ms=500.0,
        cpu_percent=90.0,
        memory_percent=95.0,
        samples=0,
        updated_at="",
    )

