"""
bottleneck_analyzer_mini.py
ボトルネック解析Mini

システム全体のボトルネックを検出・分析するMiniサービス
- CPU/メモリ/I/Oボトルネック検出
- Mini間通信のボトルネック検出
- パフォーマンス分析
- Commanderへの改善提案生成
"""

import time
import psutil
import requests
import json
import statistics
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from collections import defaultdict, deque
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import logging

from ..mini_base import MiniBase

logger = logging.getLogger("bottleneck_analyzer.mini")

app = FastAPI(title="Bottleneck Analyzer Mini")


class BottleneckAnalysisRequest(BaseModel):
    """ボトルネック解析リクエスト"""
    include_mini_metrics: bool = True
    include_system_metrics: bool = True
    include_io_metrics: bool = True
    time_window_minutes: int = 5


class BottleneckResult(BaseModel):
    """ボトルネック解析結果"""
    bottlenecks: List[Dict[str, Any]]
    severity: str  # critical, warning, normal
    recommendations: List[str]
    metrics: Dict[str, Any]


class BottleneckAnalyzerMini(MiniBase):
    """
    ボトルネック解析Mini
    
    システム全体のボトルネックを検出・分析
    """
    
    def __init__(
        self,
        mini_id: str = "bottleneck_analyzer_001",
        hub_api_url: str = "http://127.0.0.1:8100",
        heartbeat_interval: int = 10,
    ):
        super().__init__(
            mini_id=mini_id,
            capabilities=["heartbeat", "monitor", "analyze"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="analysis",
        )
        
        # メトリクス履歴
        self.metrics_history = deque(maxlen=100)
        self.mini_metrics_history = defaultdict(lambda: deque(maxlen=50))
        
        # ボトルネック検出設定
        self.thresholds = {
            "cpu_critical": 85.0,
            "cpu_warning": 70.0,
            "memory_critical": 90.0,
            "memory_warning": 80.0,
            "io_wait_critical": 20.0,
            "io_wait_warning": 10.0,
            "latency_critical_ms": 1000.0,
            "latency_warning_ms": 500.0,
        }
        
        logger.info("BottleneckAnalyzerMini initialized")
    
    def analyze_bottlenecks(
        self,
        include_mini_metrics: bool = True,
        include_system_metrics: bool = True,
        include_io_metrics: bool = True,
    ) -> Dict[str, Any]:
        """
        ボトルネックを解析
        
        Parameters
        ----------
        include_mini_metrics : bool
            Miniメトリクスを含めるか
        include_system_metrics : bool
            システムメトリクスを含めるか
        include_io_metrics : bool
            I/Oメトリクスを含めるか
        
        Returns
        -------
        Dict[str, Any]
            ボトルネック解析結果
        """
        bottlenecks = []
        recommendations = []
        
        # システムメトリクスを取得
        if include_system_metrics:
            system_bottlenecks = self._analyze_system_bottlenecks()
            bottlenecks.extend(system_bottlenecks)
        
        # I/Oメトリクスを取得
        if include_io_metrics:
            io_bottlenecks = self._analyze_io_bottlenecks()
            bottlenecks.extend(io_bottlenecks)
        
        # Miniメトリクスを取得
        if include_mini_metrics:
            mini_bottlenecks = self._analyze_mini_bottlenecks()
            bottlenecks.extend(mini_bottlenecks)
        
        # 深刻度を判定
        severity = self._determine_severity(bottlenecks)
        
        # 改善提案を生成
        recommendations = self._generate_recommendations(bottlenecks)
        
        # メトリクスを収集
        metrics = self._collect_metrics()
        
        return {
            "bottlenecks": bottlenecks,
            "severity": severity,
            "recommendations": recommendations,
            "metrics": metrics,
            "timestamp": datetime.now().isoformat(),
        }
    
    def _analyze_system_bottlenecks(self) -> List[Dict[str, Any]]:
        """システムレベルのボトルネックを解析"""
        bottlenecks = []
        
        # CPU使用率
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_per_core = psutil.cpu_percent(interval=1, percpu=True)
        
        if cpu_percent >= self.thresholds["cpu_critical"]:
            bottlenecks.append({
                "type": "cpu",
                "severity": "critical",
                "metric": "cpu_usage",
                "value": cpu_percent,
                "threshold": self.thresholds["cpu_critical"],
                "message": f"CPU使用率が{cpu_percent:.1f}%と非常に高いです",
                "impact": "システム全体のパフォーマンスが低下しています",
            })
        elif cpu_percent >= self.thresholds["cpu_warning"]:
            bottlenecks.append({
                "type": "cpu",
                "severity": "warning",
                "metric": "cpu_usage",
                "value": cpu_percent,
                "threshold": self.thresholds["cpu_warning"],
                "message": f"CPU使用率が{cpu_percent:.1f}%と高いです",
                "impact": "パフォーマンス低下の可能性があります",
            })
        
        # CPUコア間の負荷分散
        if cpu_per_core:
            cpu_std = statistics.stdev(cpu_per_core) if len(cpu_per_core) > 1 else 0
            if cpu_std > 30:  # 標準偏差が30%以上
                bottlenecks.append({
                    "type": "cpu",
                    "severity": "warning",
                    "metric": "cpu_load_balance",
                    "value": cpu_std,
                    "message": "CPUコア間の負荷分散が不均等です",
                    "impact": "一部のコアが過負荷になっています",
                })
        
        # メモリ使用率
        memory = psutil.virtual_memory()
        if memory.percent >= self.thresholds["memory_critical"]:
            bottlenecks.append({
                "type": "memory",
                "severity": "critical",
                "metric": "memory_usage",
                "value": memory.percent,
                "threshold": self.thresholds["memory_critical"],
                "message": f"メモリ使用率が{memory.percent:.1f}%と非常に高いです",
                "impact": "メモリ不足によりスワップが発生する可能性があります",
            })
        elif memory.percent >= self.thresholds["memory_warning"]:
            bottlenecks.append({
                "type": "memory",
                "severity": "warning",
                "metric": "memory_usage",
                "value": memory.percent,
                "threshold": self.thresholds["memory_warning"],
                "message": f"メモリ使用率が{memory.percent:.1f}%と高いです",
                "impact": "メモリ不足の可能性があります",
            })
        
        return bottlenecks
    
    def _analyze_io_bottlenecks(self) -> List[Dict[str, Any]]:
        """I/Oレベルのボトルネックを解析"""
        bottlenecks = []
        
        try:
            # I/O統計を取得
            io_stats = psutil.disk_io_counters()
            if io_stats:
                # I/O待機時間（簡易計算）
                # 実際のI/O待機時間は取得が難しいため、ディスク使用率で代用
                disk_usage = psutil.disk_usage('/')
                
                if disk_usage.percent >= 90:
                    bottlenecks.append({
                        "type": "io",
                        "severity": "critical",
                        "metric": "disk_usage",
                        "value": disk_usage.percent,
                        "message": f"ディスク使用率が{disk_usage.percent:.1f}%と非常に高いです",
                        "impact": "ディスクI/Oがボトルネックになる可能性があります",
                    })
                elif disk_usage.percent >= 80:
                    bottlenecks.append({
                        "type": "io",
                        "severity": "warning",
                        "metric": "disk_usage",
                        "value": disk_usage.percent,
                        "message": f"ディスク使用率が{disk_usage.percent:.1f}%と高いです",
                        "impact": "ディスク容量不足の可能性があります",
                    })
        except Exception as e:
            logger.warning(f"Failed to analyze I/O bottlenecks: {e}")
        
        return bottlenecks
    
    def _analyze_mini_bottlenecks(self) -> List[Dict[str, Any]]:
        """Mini間通信のボトルネックを解析"""
        bottlenecks = []
        
        try:
            # Hub APIからMiniステータスを取得
            hub_url = self.hub_api_url or "http://127.0.0.1:8100"
            response = requests.get(f"{hub_url}/api/minis/status", timeout=2)
            
            if response.status_code == 200:
                data = response.json()
                minis = data.get("minis", {})
                
                if not minis:
                    return bottlenecks
                
                # レイテンシ分析
                latencies = []
                stale_count = 0
                idle_count = 0
                
                for mini_id, mini_info in minis.items():
                    status = mini_info.get("status", "unknown")
                    delay_sec = mini_info.get("delay_sec", 0)
                    
                    if status == "stale":
                        stale_count += 1
                    elif status == "idle":
                        idle_count += 1
                    
                    if delay_sec:
                        latencies.append(delay_sec * 1000)  # ミリ秒に変換
                
                # レイテンシボトルネック
                if latencies:
                    avg_latency = statistics.mean(latencies)
                    max_latency = max(latencies)
                    
                    if max_latency >= self.thresholds["latency_critical_ms"]:
                        bottlenecks.append({
                            "type": "mini_communication",
                            "severity": "critical",
                            "metric": "latency",
                            "value": max_latency,
                            "threshold": self.thresholds["latency_critical_ms"],
                            "message": f"Mini間通信のレイテンシが{max_latency:.1f}msと非常に高いです",
                            "impact": "Mini間の通信が遅延しています",
                        })
                    elif avg_latency >= self.thresholds["latency_warning_ms"]:
                        bottlenecks.append({
                            "type": "mini_communication",
                            "severity": "warning",
                            "metric": "latency",
                            "value": avg_latency,
                            "threshold": self.thresholds["latency_warning_ms"],
                            "message": f"Mini間通信の平均レイテンシが{avg_latency:.1f}msと高いです",
                            "impact": "Mini間の通信がやや遅延しています",
                        })
                
                # 異常Mini検出
                total_minis = len(minis)
                stale_ratio = stale_count / total_minis if total_minis > 0 else 0
                
                if stale_ratio >= 0.2:  # 20%以上がstale
                    bottlenecks.append({
                        "type": "mini_health",
                        "severity": "critical",
                        "metric": "stale_ratio",
                        "value": stale_ratio * 100,
                        "message": f"{stale_count}/{total_minis}個のMiniが異常状態です",
                        "impact": "多数のMiniが応答していません",
                    })
                elif stale_ratio >= 0.1:  # 10%以上がstale
                    bottlenecks.append({
                        "type": "mini_health",
                        "severity": "warning",
                        "metric": "stale_ratio",
                        "value": stale_ratio * 100,
                        "message": f"{stale_count}/{total_minis}個のMiniが異常状態です",
                        "impact": "一部のMiniが応答していません",
                    })
                
                # アイドル率が高すぎる場合
                idle_ratio = idle_count / total_minis if total_minis > 0 else 0
                if idle_ratio >= 0.8:  # 80%以上がidle
                    bottlenecks.append({
                        "type": "mini_utilization",
                        "severity": "warning",
                        "metric": "idle_ratio",
                        "value": idle_ratio * 100,
                        "message": f"{idle_count}/{total_minis}個のMiniがアイドル状態です",
                        "impact": "Miniリソースが十分に活用されていません",
                    })
        
        except Exception as e:
            logger.warning(f"Failed to analyze mini bottlenecks: {e}")
        
        return bottlenecks
    
    def _determine_severity(self, bottlenecks: List[Dict[str, Any]]) -> str:
        """深刻度を判定"""
        if any(b.get("severity") == "critical" for b in bottlenecks):
            return "critical"
        elif any(b.get("severity") == "warning" for b in bottlenecks):
            return "warning"
        else:
            return "normal"
    
    def _generate_recommendations(self, bottlenecks: List[Dict[str, Any]]) -> List[str]:
        """改善提案を生成"""
        recommendations = []
        
        for bottleneck in bottlenecks:
            btype = bottleneck.get("type")
            severity = bottleneck.get("severity")
            
            if btype == "cpu" and severity == "critical":
                recommendations.append("CPU使用率が高いです。Mini数を減らすか、CPU集約的な処理を最適化してください。")
                recommendations.append("CPUコア間の負荷分散を改善するため、タスクの分散方法を見直してください。")
            elif btype == "cpu" and severity == "warning":
                recommendations.append("CPU使用率がやや高いです。負荷を監視し、必要に応じてMini数を調整してください。")
            
            elif btype == "memory" and severity == "critical":
                recommendations.append("メモリ使用率が非常に高いです。不要なMiniを停止するか、メモリ使用量を削減してください。")
                recommendations.append("メモリリークの可能性があります。Miniのメモリ使用量を監視してください。")
            elif btype == "memory" and severity == "warning":
                recommendations.append("メモリ使用率が高いです。メモリ使用量を監視し、必要に応じてMini数を調整してください。")
            
            elif btype == "io" and severity == "critical":
                recommendations.append("ディスクI/Oがボトルネックになっています。ディスク容量を確保するか、I/O集約的な処理を最適化してください。")
            elif btype == "io" and severity == "warning":
                recommendations.append("ディスク使用率が高いです。不要なファイルを削除するか、ストレージを拡張してください。")
            
            elif btype == "mini_communication" and severity == "critical":
                recommendations.append("Mini間通信のレイテンシが高いです。ネットワーク設定やHub APIの負荷を確認してください。")
                recommendations.append("Miniの配置を見直し、通信距離を短縮してください。")
            elif btype == "mini_communication" and severity == "warning":
                recommendations.append("Mini間通信がやや遅延しています。ネットワーク負荷を監視してください。")
            
            elif btype == "mini_health" and severity == "critical":
                recommendations.append("多数のMiniが異常状態です。Miniの再起動を検討してください。")
                recommendations.append("異常なMiniのログを確認し、原因を特定してください。")
            elif btype == "mini_health" and severity == "warning":
                recommendations.append("一部のMiniが異常状態です。該当Miniの状態を確認してください。")
            
            elif btype == "mini_utilization" and severity == "warning":
                recommendations.append("Miniリソースが十分に活用されていません。タスクの割り当て方法を見直してください。")
                recommendations.append("アイドル状態のMiniが多い場合、Mini数を減らすことを検討してください。")
        
        # 重複を削除
        return list(dict.fromkeys(recommendations))
    
    def _collect_metrics(self) -> Dict[str, Any]:
        """メトリクスを収集"""
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        
        return {
            "cpu_usage": cpu_percent,
            "memory_usage": memory.percent,
            "memory_available_gb": memory.available / (1024**3),
            "timestamp": datetime.now().isoformat(),
        }
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """タスクを実行"""
        if task == "analyze":
            result = self.analyze_bottlenecks(
                include_mini_metrics=params.get("include_mini_metrics", True),
                include_system_metrics=params.get("include_system_metrics", True),
                include_io_metrics=params.get("include_io_metrics", True),
            )
            return {
                "status": "ok",
                "result": result,
            }
        else:
            return super().execute_task(task, params)


# FastAPIエンドポイント

@app.post("/api/analyze", response_model=BottleneckResult)
async def analyze_bottlenecks(request: BottleneckAnalysisRequest):
    """ボトルネックを解析"""
    analyzer = BottleneckAnalyzerMini()
    result = analyzer.analyze_bottlenecks(
        include_mini_metrics=request.include_mini_metrics,
        include_system_metrics=request.include_system_metrics,
        include_io_metrics=request.include_io_metrics,
    )
    return result


@app.get("/api/status")
async def get_status():
    """ステータスを取得"""
    return {
        "status": "ok",
        "mini_id": "bottleneck_analyzer_001",
        "capabilities": ["analyze", "monitor"],
    }












