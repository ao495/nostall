"""
commander_enhanced.py
Commander強化版（負荷管理）

大量Mini運用に対応した負荷管理機能付きCommander
- CPU/メモリ監視
- 動的負荷分散
- 自動スケーリング
- ボトルネック検出
"""

import psutil
import time
import threading
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime
from collections import deque
import logging

logger = logging.getLogger("commander.enhanced")


class EnhancedCommander:
    """
    強化版Commander
    
    大量Mini運用に対応した負荷管理機能
    """
    
    def __init__(
        self,
        cpu_threshold: float = 80.0,
        memory_threshold: float = 85.0,
        check_interval: int = 5,
    ):
        """
        初期化
        
        Parameters
        ----------
        cpu_threshold : float
            CPU使用率の閾値（%）
        memory_threshold : float
            メモリ使用率の閾値（%）
        check_interval : int
            チェック間隔（秒）
        """
        self.cpu_threshold = cpu_threshold
        self.memory_threshold = memory_threshold
        self.check_interval = check_interval
        
        # メトリクス履歴
        self.cpu_history = deque(maxlen=60)  # 5分間の履歴
        self.memory_history = deque(maxlen=60)
        
        # 負荷状態
        self.load_state = {
            "cpu_usage": 0.0,
            "memory_usage": 0.0,
            "status": "normal",  # normal, warning, critical
            "last_check": None,
        }
        
        # 監視スレッド
        self.monitoring = False
        self.monitor_thread = None
        
        logger.info("EnhancedCommander initialized")
    
    def start_monitoring(self):
        """監視を開始"""
        if self.monitoring:
            return
        
        self.monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info("Monitoring started")
    
    def stop_monitoring(self):
        """監視を停止"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2)
        logger.info("Monitoring stopped")
    
    def _monitor_loop(self):
        """監視ループ"""
        while self.monitoring:
            try:
                self.check_system_load()
                time.sleep(self.check_interval)
            except Exception as e:
                logger.error(f"Monitoring error: {e}")
    
    def check_system_load(self) -> Dict[str, Any]:
        """
        システム負荷をチェック
        
        Returns
        -------
        Dict[str, Any]
            負荷情報
        """
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        memory_percent = memory.percent
        
        # 履歴に追加
        self.cpu_history.append(cpu_percent)
        self.memory_history.append(memory_percent)
        
        # 状態を判定
        status = "normal"
        if cpu_percent >= self.cpu_threshold or memory_percent >= self.memory_threshold:
            status = "critical"
        elif cpu_percent >= self.cpu_threshold * 0.8 or memory_percent >= self.memory_threshold * 0.8:
            status = "warning"
        
        # 負荷状態を更新
        self.load_state = {
            "cpu_usage": cpu_percent,
            "memory_usage": memory_percent,
            "status": status,
            "last_check": datetime.now().isoformat(),
        }
        
        return self.load_state
    
    def get_load_state(self) -> Dict[str, Any]:
        """
        現在の負荷状態を取得
        
        Returns
        -------
        Dict[str, Any]
            負荷状態
        """
        return self.load_state.copy()
    
    def get_load_statistics(self) -> Dict[str, Any]:
        """
        負荷統計を取得
        
        Returns
        -------
        Dict[str, Any]
            統計情報
        """
        if not self.cpu_history:
            return {
                "cpu": {"avg": 0.0, "max": 0.0, "min": 0.0},
                "memory": {"avg": 0.0, "max": 0.0, "min": 0.0},
            }
        
        cpu_list = list(self.cpu_history)
        memory_list = list(self.memory_history)
        
        return {
            "cpu": {
                "avg": sum(cpu_list) / len(cpu_list),
                "max": max(cpu_list),
                "min": min(cpu_list),
            },
            "memory": {
                "avg": sum(memory_list) / len(memory_list),
                "max": max(memory_list),
                "min": min(memory_list),
            },
        }
    
    def should_throttle(self) -> bool:
        """
        スロットルが必要かどうかを判定
        
        Returns
        -------
        bool
            スロットルが必要な場合True
        """
        state = self.get_load_state()
        return state["status"] in ["warning", "critical"]
    
    def get_throttle_factor(self) -> float:
        """
        スロットル係数を取得
        
        Returns
        -------
        float
            スロットル係数（0.0-1.0、低いほど負荷が高い）
        """
        state = self.get_load_state()
        
        if state["status"] == "normal":
            return 1.0
        elif state["status"] == "warning":
            # CPU/メモリの高い方に基づいて係数を計算
            max_usage = max(state["cpu_usage"], state["memory_usage"])
            threshold = self.cpu_threshold * 0.8
            factor = 1.0 - ((max_usage - threshold) / (self.cpu_threshold - threshold)) * 0.3
            return max(0.7, factor)
        else:  # critical
            max_usage = max(state["cpu_usage"], state["memory_usage"])
            threshold = self.cpu_threshold
            factor = 1.0 - ((max_usage - threshold) / (100 - threshold)) * 0.5
            return max(0.5, factor)
    
    def recommend_mini_count(self, current_count: int) -> int:
        """
        推奨Mini数を計算
        
        Parameters
        ----------
        current_count : int
            現在のMini数
        
        Returns
        -------
        int
            推奨Mini数
        """
        state = self.get_load_state()
        throttle_factor = self.get_throttle_factor()
        
        # 負荷が高い場合は減らす、低い場合は増やせる
        recommended = int(current_count * throttle_factor)
        
        # システムリソースから上限を計算
        # 一部環境では None を返すためフォールバックする。
        cpu_count = psutil.cpu_count(logical=False) or psutil.cpu_count() or 1
        max_recommended = cpu_count * 10  # 1コアあたり10体が上限
        
        return min(recommended, max_recommended)

    def _post_json(
        self,
        url: str,
        payload: Dict[str, Any],
        timeout: int = 5,
    ) -> Optional[Dict[str, Any]]:
        """
        POSTリクエストを共通化して保守性を向上する。
        """
        try:
            response = requests.post(url, json=payload, timeout=timeout)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.warning(f"POST failed ({url}): {e}")
        return None
    
    def get_bottleneck_analysis(self, analyzer_url: str = None) -> Dict[str, Any]:
        """
        ボトルネック解析を取得
        
        Parameters
        ----------
        analyzer_url : str, optional
            ボトルネック解析MiniのURL
        
        Returns
        -------
        Dict[str, Any]
            ボトルネック解析結果
        """
        if analyzer_url is None:
            analyzer_url = "http://127.0.0.1:8400"  # デフォルトポート
        
        response_json = self._post_json(
            f"{analyzer_url}/api/analyze",
            {
                "include_mini_metrics": True,
                "include_system_metrics": True,
                "include_io_metrics": True,
            },
            timeout=5,
        )
        if response_json is not None:
            return response_json
        
        return {
            "bottlenecks": [],
            "severity": "unknown",
            "recommendations": [],
            "metrics": {},
        }
    
    def get_improvement_suggestions(
        self,
        bottlenecks: List[Dict[str, Any]],
        improvement_url: str = None,
        current_config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """
        改善提案を取得
        
        Parameters
        ----------
        bottlenecks : List[Dict[str, Any]]
            ボトルネックリスト
        improvement_url : str, optional
            改善提案MiniのURL
        current_config : Dict[str, Any], optional
            現在の設定
        
        Returns
        -------
        Dict[str, Any]
            改善提案
        """
        if improvement_url is None:
            improvement_url = "http://127.0.0.1:8401"  # デフォルトポート
        
        response_json = self._post_json(
            f"{improvement_url}/api/improve",
            {
                "bottlenecks": bottlenecks,
                "current_config": current_config or {},
            },
            timeout=5,
        )
        if response_json is not None:
            return response_json
        
        return {
            "improvements": [],
            "priority": "low",
            "estimated_impact": "low",
            "auto_applicable": False,
        }
    
    def get_improvement_plan(
        self,
        bottlenecks: List[Dict[str, Any]],
        improvement_url: str = None,
        current_config: Dict[str, Any] = None,
        auto_apply: bool = False,
    ) -> Dict[str, Any]:
        """
        改善計画を取得
        
        Parameters
        ----------
        bottlenecks : List[Dict[str, Any]]
            ボトルネックリスト
        improvement_url : str, optional
            改善提案MiniのURL
        current_config : Dict[str, Any], optional
            現在の設定
        auto_apply : bool
            自動適用するかどうか
        
        Returns
        -------
        Dict[str, Any]
            改善計画
        """
        if improvement_url is None:
            improvement_url = "http://127.0.0.1:8401"
        
        response_json = self._post_json(
            f"{improvement_url}/api/plan",
            {
                "bottlenecks": bottlenecks,
                "current_config": current_config or {},
                "auto_apply": auto_apply,
            },
            timeout=5,
        )
        if response_json is not None:
            return response_json
        
        return {
            "improvements": {"improvements": []},
            "plan": {"steps": []},
        }
    
    def analyze_and_suggest(self, current_mini_count: int = None) -> Dict[str, Any]:
        """
        ボトルネックを解析して改善提案を取得（統合メソッド）
        
        Parameters
        ----------
        current_mini_count : int, optional
            現在のMini数
        
        Returns
        -------
        Dict[str, Any]
            解析結果と改善提案
        """
        # ボトルネック解析
        analysis = self.get_bottleneck_analysis()
        bottlenecks = analysis.get("bottlenecks", [])
        
        # 現在の設定を準備
        current_config = {}
        if current_mini_count is not None:
            current_config["mini_count"] = current_mini_count
        else:
            # Mini数を推定（実際の実装ではHub APIから取得）
            current_config["mini_count"] = self.recommend_mini_count(50)  # デフォルト値
        
        # 改善提案を取得
        improvements = self.get_improvement_suggestions(
            bottlenecks=bottlenecks,
            current_config=current_config,
        )
        
        # 改善計画を取得
        plan = self.get_improvement_plan(
            bottlenecks=bottlenecks,
            current_config=current_config,
            auto_apply=False,
        )
        
        return {
            "analysis": analysis,
            "improvements": improvements,
            "plan": plan,
            "timestamp": datetime.now().isoformat(),
        }
    
    def detect_and_optimize_llms(
        self,
        detector_url: str = None,
        optimizer_url: str = None,
        use_case: str = "general",
        priority: str = "performance",
    ) -> Dict[str, Any]:
        """
        LLMを検出して最適化レコメンドを取得（統合メソッド）
        
        Parameters
        ----------
        detector_url : str, optional
            LLM検出MiniのURL
        optimizer_url : str, optional
            LLM最適化MiniのURL
        use_case : str
            使用シナリオ（general, code, analysis, chat）
        priority : str
            優先度（performance, cost, quality）
        
        Returns
        -------
        Dict[str, Any]
            検出結果と最適化レコメンド
        """
        if detector_url is None:
            detector_url = "http://127.0.0.1:8402"
        if optimizer_url is None:
            optimizer_url = "http://127.0.0.1:8403"
        
        # LLM検出
        try:
            response = requests.post(
                f"{detector_url}/api/detect",
                json={
                    "scan_local": True,
                    "scan_ports": None,
                    "timeout": 2,
                },
                timeout=5
            )
            if response.status_code == 200:
                detection_result = response.json()
            else:
                detection_result = {"detected_llms": [], "count": 0}
        except Exception as e:
            logger.warning(f"Failed to detect LLMs: {e}")
            detection_result = {"detected_llms": [], "count": 0}
        
        detected_llms = detection_result.get("detected_llms", [])
        
        # 最適化レコメンド
        try:
            response = requests.post(
                f"{optimizer_url}/api/optimize",
                json={
                    "detected_llms": detected_llms,
                    "use_case": use_case,
                    "priority": priority,
                },
                timeout=5
            )
            if response.status_code == 200:
                optimization_result = response.json()
            else:
                optimization_result = {
                    "recommended_llm": None,
                    "alternative_llms": [],
                    "optimization_settings": {},
                }
        except Exception as e:
            logger.warning(f"Failed to get optimization recommendations: {e}")
            optimization_result = {
                "recommended_llm": None,
                "alternative_llms": [],
                "optimization_settings": {},
            }
        
        return {
            "detection": detection_result,
            "optimization": optimization_result,
            "timestamp": datetime.now().isoformat(),
        }
