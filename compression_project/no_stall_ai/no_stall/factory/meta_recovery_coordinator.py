"""
meta_recovery_coordinator.py
MetaRecoveryCoordinator - Commander協調復旧システム

複数Miniの状態を統合監視し、全体最適の復旧を実行
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone

logger = logging.getLogger("meta_recovery_coordinator")


class MetaRecoveryCoordinator:
    """
    Commander協調復旧システム（C-1）
    
    複数Miniの状態を統合監視し、AutoHealMiniと協調して
    全体最適の復旧を実行する
    """
    
    def __init__(
        self,
        factory_hub: Any,
        auto_heal_mini: Any,
        pattern_registry: Optional[Any] = None,
        elo_scorer: Optional[Any] = None
    ):
        """
        Parameters
        ----------
        factory_hub : Any
            Factory Hubインスタンス
        auto_heal_mini : Any
            AutoHealMiniインスタンス
        pattern_registry : Optional[Any]
            Pattern Registryインスタンス
        elo_scorer : Optional[Any]
            RecoveryELOScorerインスタンス
        """
        self.factory_hub = factory_hub
        self.auto_heal_mini = auto_heal_mini
        self.pattern_registry = pattern_registry
        self.elo_scorer = elo_scorer
        
        # Mini状態の履歴
        self.mini_status_history: List[Dict[str, Any]] = []
        
        # 修復指令の履歴
        self.recovery_commands: List[Dict[str, Any]] = []
    
    def monitor_all_minis(self) -> Dict[str, Any]:
        """
        すべてのMiniの状態を統合監視（C-1-1）
        
        Returns
        -------
        Dict[str, Any]
            統合監視結果
        """
        start_time = time.time()
        
        try:
            # Factory Hubから各Miniの状態を取得
            dashboard_data = self.factory_hub.get_dashboard_data()
            
            # Miniの状態を分析
            minis_status = dashboard_data.get("minis_status", {})
            overall_health = self._calculate_overall_health(minis_status)
            
            # 異常パターンの検出
            anomalies = self._detect_anomalies(minis_status)
            
            # 影響範囲の分析
            impact_analysis = self._analyze_impact(anomalies)
            
            monitoring_result = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "overall_health": overall_health,
                "minis_status": minis_status,
                "anomalies": anomalies,
                "impact_analysis": impact_analysis,
                "execution_time_ms": (time.time() - start_time) * 1000
            }
            
            # 履歴に記録
            self.mini_status_history.append(monitoring_result)
            
            logger.info(f"[MetaRecovery] Monitoring completed: health={overall_health.get('score', 0):.2f}, "
                       f"anomalies={len(anomalies)}")
            
            return monitoring_result
            
        except Exception as e:
            logger.error(f"[MetaRecovery] Monitoring failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Monitoring failed: {str(e)}",
                "execution_time_ms": (time.time() - start_time) * 1000
            }
    
    def coordinate_recovery(self, monitoring_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commanderが修復指令を配布（C-1-2）
        
        Parameters
        ----------
        monitoring_result : Dict[str, Any]
            統合監視結果
        
        Returns
        -------
        Dict[str, Any]
            修復指令の実行結果
        """
        start_time = time.time()
        
        try:
            anomalies = monitoring_result.get("anomalies", [])
            if not anomalies:
                return {
                    "status": "ok",
                    "message": "No anomalies detected",
                    "execution_time_ms": (time.time() - start_time) * 1000
                }
            
            # 優先順位の決定
            prioritized_anomalies = self._prioritize_anomalies(anomalies)
            
            # 修復指令の生成
            recovery_commands = []
            for anomaly in prioritized_anomalies:
                command = self._generate_recovery_command(anomaly)
                if command:
                    recovery_commands.append(command)
            
            # 修復指令の実行
            execution_results = []
            for command in recovery_commands:
                result = self._execute_recovery_command(command)
                execution_results.append(result)
            
            # 全体最適の復旧結果を評価
            overall_recovery = self._evaluate_overall_recovery(execution_results)
            
            recovery_result = {
                "status": "ok",
                "message": "Recovery coordination completed",
                "commands_issued": len(recovery_commands),
                "commands_executed": len(execution_results),
                "overall_recovery": overall_recovery,
                "execution_results": execution_results,
                "execution_time_ms": (time.time() - start_time) * 1000,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            # 履歴に記録
            self.recovery_commands.append(recovery_result)
            
            logger.info(f"[MetaRecovery] Recovery coordination completed: "
                       f"{len(recovery_commands)} commands issued")
            
            return recovery_result
            
        except Exception as e:
            logger.error(f"[MetaRecovery] Recovery coordination failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Recovery coordination failed: {str(e)}",
                "execution_time_ms": (time.time() - start_time) * 1000
            }
    
    def run_meta_recovery_cycle(self) -> Dict[str, Any]:
        """
        メタ復旧サイクルを実行（C-1-3: 全体最適の復旧）
        
        Returns
        -------
        Dict[str, Any]
            メタ復旧サイクルの実行結果
        """
        start_time = time.time()
        
        # 1. 統合監視
        monitoring_result = self.monitor_all_minis()
        
        # 2. 修復指令の配布
        recovery_result = self.coordinate_recovery(monitoring_result)
        
        # 3. 全体最適の評価
        overall_status = {
            "status": "ok",
            "monitoring": monitoring_result,
            "recovery": recovery_result,
            "execution_time_ms": (time.time() - start_time) * 1000,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        return overall_status
    
    # 内部メソッド
    
    def _calculate_overall_health(self, minis_status: Dict[str, bool]) -> Dict[str, Any]:
        """全体の健全性を計算"""
        total_minis = len(minis_status)
        healthy_minis = sum(1 for status in minis_status.values() if status)
        
        health_score = healthy_minis / total_minis if total_minis > 0 else 0.0
        
        return {
            "score": health_score,
            "healthy_count": healthy_minis,
            "total_count": total_minis,
            "status": "healthy" if health_score >= 0.8 else "degraded" if health_score >= 0.5 else "critical"
        }
    
    def _detect_anomalies(self, minis_status: Dict[str, bool]) -> List[Dict[str, Any]]:
        """異常パターンを検出"""
        anomalies = []
        
        for mini_name, is_healthy in minis_status.items():
            if not is_healthy:
                anomalies.append({
                    "mini_name": mini_name,
                    "severity": "high",
                    "type": "mini_unavailable",
                    "detected_at": datetime.now(timezone.utc).isoformat()
                })
        
        return anomalies
    
    def _analyze_impact(self, anomalies: List[Dict[str, Any]]) -> Dict[str, Any]:
        """影響範囲を分析"""
        if not anomalies:
            return {
                "impact_level": "none",
                "affected_minis": [],
                "estimated_downtime": 0
            }
        
        affected_minis = [a.get("mini_name") for a in anomalies]
        severity_count = {"high": 0, "medium": 0, "low": 0}
        
        for anomaly in anomalies:
            severity = anomaly.get("severity", "low")
            severity_count[severity] = severity_count.get(severity, 0) + 1
        
        # 影響レベルの判定
        if severity_count["high"] > 0:
            impact_level = "critical"
        elif severity_count["medium"] > 0:
            impact_level = "high"
        else:
            impact_level = "medium"
        
        return {
            "impact_level": impact_level,
            "affected_minis": affected_minis,
            "severity_breakdown": severity_count,
            "estimated_downtime": len(anomalies) * 30  # 仮の値（秒）
        }
    
    def _prioritize_anomalies(self, anomalies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """異常の優先順位を決定"""
        # 重要度順にソート（high > medium > low）
        severity_order = {"high": 3, "medium": 2, "low": 1}
        
        return sorted(
            anomalies,
            key=lambda a: severity_order.get(a.get("severity", "low"), 0),
            reverse=True
        )
    
    def _generate_recovery_command(self, anomaly: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """修復指令を生成"""
        mini_name = anomaly.get("mini_name")
        anomaly_type = anomaly.get("type")
        
        if not mini_name:
            return None
        
        # AutoHealMiniに修復を依頼
        command = {
            "target": mini_name,
            "action": "auto_heal",
            "anomaly": anomaly,
            "priority": "high" if anomaly.get("severity") == "high" else "medium",
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
        
        return command
    
    def _execute_recovery_command(self, command: Dict[str, Any]) -> Dict[str, Any]:
        """修復指令を実行"""
        try:
            # AutoHealMiniに修復を依頼
            if self.auto_heal_mini:
                # 異常情報からログコンテンツを生成
                anomaly = command.get("anomaly", {})
                log_content = f"ERROR: {anomaly.get('type', 'unknown')} detected for {anomaly.get('mini_name', 'unknown')}"
                
                result = self.auto_heal_mini.run(
                    log_content=log_content,
                    test_results=None
                )
                
                execution_result = {
                    "command": command,
                    "status": result.get("status", "unknown"),
                    "recovered": result.get("recovery_summary", {}).get("recovered", False),
                    "execution_time_ms": result.get("execution_time_ms", 0)
                }
                
                # ELOスコアを更新（C-2統合）
                if self.elo_scorer and execution_result["recovered"]:
                    try:
                        elo_update = self.elo_scorer.update_elo_after_recovery(
                            mini_name=mini_name,
                            recovery_success=execution_result["recovered"],
                            recovery_time_ms=execution_result["execution_time_ms"]
                        )
                        execution_result["elo_update"] = elo_update
                    except Exception as e:
                        logger.warning(f"[MetaRecovery] ELO update failed for {mini_name}: {e}")
                
                return execution_result
            else:
                return {
                    "command": command,
                    "status": "error",
                    "message": "AutoHealMini not available"
                }
        except Exception as e:
            logger.error(f"[MetaRecovery] Command execution failed: {e}", exc_info=True)
            return {
                "command": command,
                "status": "error",
                "message": str(e)
            }
    
    def _evaluate_overall_recovery(self, execution_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """全体最適の復旧結果を評価"""
        total_commands = len(execution_results)
        successful_recoveries = sum(1 for r in execution_results if r.get("recovered", False))
        
        recovery_rate = successful_recoveries / total_commands if total_commands > 0 else 0.0
        
        return {
            "recovery_rate": recovery_rate,
            "successful_count": successful_recoveries,
            "total_count": total_commands,
            "status": "success" if recovery_rate >= 0.8 else "partial" if recovery_rate >= 0.5 else "failed"
        }

