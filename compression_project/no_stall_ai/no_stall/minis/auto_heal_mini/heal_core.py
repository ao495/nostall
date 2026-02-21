"""
heal_core.py
AutoHeal Core - 完全自律修復エンジン

HubからMiniの状態を監視し、異常を検知して自動修復を行う。
"""
from __future__ import annotations

import requests
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from collections import defaultdict

logger = logging.getLogger("auto_heal_mini")


class AutoHealCore:
    """AutoHeal コア処理クラス"""
    
    def __init__(
        self,
        hub_url: str = "http://127.0.0.1:8100",
        analyzer_url: str = "http://127.0.0.1:8330",
        fix_mini_url: str = "http://127.0.0.1:8302",
    ):
        """
        Parameters
        ----------
        hub_url : str
            Hub API URL
        analyzer_url : str
            RecoveryAnalyzerMini URL
        fix_mini_url : str
            FixMini URL
        """
        self.hub_url = hub_url
        self.analyzer_url = analyzer_url
        self.fix_mini_url = fix_mini_url
        self.session = requests.Session()
        
        # 監視履歴（異常検知の閾値計算用）
        self.mini_history: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        
        # 閾値設定
        self.heartbeat_delay_threshold = 15.0  # 秒（heartbeatが15秒以上遅れている場合）
        self.response_time_threshold = 5.0  # 秒（応答時間が5秒以上の場合）
        self.load_score_threshold = 80.0  # 負荷スコアが80以上の場合
        
        # 連続異常検知の閾値（短時間に複数回検知された場合のみ復旧）
        self.consecutive_anomaly_threshold = 2  # 2回連続で異常が検知されたら復旧実行
    
    def check_mini_health(self) -> List[Dict[str, Any]]:
        """
        Hubから全Miniの健康状態を取得
        
        Returns
        -------
        List[Dict[str, Any]]
            異常が検知されたMiniのリスト
            [
                {
                    "mini_id": "mini_clarify_default",
                    "issue": "heartbeat_delay",
                    "severity": "high",
                    "context": {...}
                },
                ...
            ]
        """
        try:
            # HubからMini一覧を取得
            resp = self.session.get(
                f"{self.hub_url}/hub/minis/list",
                timeout=5
            )
            resp.raise_for_status()
            data = resp.json()
            
            minis = data.get("minis", [])
            anomalies = []
            
            current_time = time.time()
            
            for mini_info in minis:
                mini_id = mini_info.get("mini_id")
                if not mini_id:
                    continue
                
                # heartbeat遅延をチェック
                last_heartbeat = mini_info.get("last_heartbeat")
                if last_heartbeat:
                    delay = current_time - last_heartbeat
                    if delay > self.heartbeat_delay_threshold:
                        anomalies.append({
                            "mini_id": mini_id,
                            "issue": "heartbeat_delay",
                            "severity": "high" if delay > 30 else "medium",
                            "context": {
                                "delay_sec": delay,
                                "threshold": self.heartbeat_delay_threshold,
                                "last_heartbeat": last_heartbeat,
                            }
                        })
                        logger.warning(
                            f"[AutoHeal] Heartbeat delay detected: {mini_id}, "
                            f"delay={delay:.1f}s"
                        )
                
                # 負荷スコアをチェック（metadataから取得）
                metadata = mini_info.get("metadata", {})
                load_score = metadata.get("load_score", 0.0)
                if load_score > self.load_score_threshold:
                    anomalies.append({
                        "mini_id": mini_id,
                        "issue": "high_load",
                        "severity": "medium",
                        "context": {
                            "load_score": load_score,
                            "threshold": self.load_score_threshold,
                        }
                    })
                    logger.warning(
                        f"[AutoHeal] High load detected: {mini_id}, "
                        f"load_score={load_score:.1f}"
                    )
                
                # 応答時間をチェック（実際にhealth endpointを叩く）
                try:
                    health_url = metadata.get("endpoints", {}).get("health")
                    if health_url:
                        start_time = time.time()
                        health_resp = self.session.get(health_url, timeout=3)
                        response_time = time.time() - start_time
                        
                        if response_time > self.response_time_threshold:
                            anomalies.append({
                                "mini_id": mini_id,
                                "issue": "slow_response",
                                "severity": "medium",
                                "context": {
                                    "response_time": response_time,
                                    "threshold": self.response_time_threshold,
                                }
                            })
                            logger.warning(
                                f"[AutoHeal] Slow response detected: {mini_id}, "
                                f"response_time={response_time:.2f}s"
                            )
                        elif health_resp.status_code != 200:
                            # health checkが失敗
                            anomalies.append({
                                "mini_id": mini_id,
                                "issue": "health_check_failed",
                                "severity": "high",
                                "context": {
                                    "status_code": health_resp.status_code,
                                }
                            })
                            logger.warning(
                                f"[AutoHeal] Health check failed: {mini_id}, "
                                f"status_code={health_resp.status_code}"
                            )
                except requests.exceptions.RequestException as e:
                    # 接続エラー
                    anomalies.append({
                        "mini_id": mini_id,
                        "issue": "connection_error",
                        "severity": "high",
                        "context": {
                            "error": str(e),
                        }
                    })
                    logger.warning(
                        f"[AutoHeal] Connection error detected: {mini_id}, "
                        f"error={str(e)}"
                    )
            
            return anomalies
            
        except Exception as e:
            logger.error(f"[AutoHeal] Failed to check mini health: {e}")
            return []
    
    def get_recommended_action(
        self,
        mini_id: str,
        issue: str
    ) -> Optional[Dict[str, Any]]:
        """
        RecoveryAnalyzerMiniから最適な復旧アクションを取得
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        issue : str
            異常の種類（"heartbeat_delay", "connection_error"など）
        
        Returns
        -------
        Optional[Dict[str, Any]]
            推奨アクション、取得失敗時はNone
        """
        # issue を error_code に変換
        error_code_map = {
            "heartbeat_delay": "HeartbeatTimeout",
            "connection_error": "ConnectionRefused",
            "health_check_failed": "HealthCheckFailed",
            "slow_response": "SlowResponse",
            "high_load": "HighLoad",
        }
        error_code = error_code_map.get(issue, "UnknownError")
        
        try:
            payload = {
                "mini": mini_id,
                "error_code": error_code,
            }
            
            resp = self.session.post(
                f"{self.analyzer_url}/analyzer/recommend_action",
                json=payload,
                timeout=5
            )
            resp.raise_for_status()
            data = resp.json()
            
            if data.get("status") == "ok":
                return data.get("recommendation")
            return None
            
        except Exception as e:
            logger.debug(f"[AutoHeal] Failed to get recommendation: {e}")
            return None
    
    def execute_recovery(
        self,
        mini_id: str,
        action: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        FixMiniに復旧を依頼
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        action : str
            復旧アクション
        context : Dict[str, Any]
            追加コンテキスト
        
        Returns
        -------
        Dict[str, Any]
            実行結果
        """
        try:
            payload = {
                "mini": mini_id,
                "error_code": context.get("error_code", "AutoHeal"),
                "action": action,
                "context": {
                    "mini_name": mini_id,
                    **context
                },
                "detected_by": "AutoHealMini",
            }
            
            resp = self.session.post(
                f"{self.fix_mini_url}/api/recovery/execute",
                json=payload,
                timeout=15
            )
            resp.raise_for_status()
            return resp.json()
            
        except Exception as e:
            logger.error(f"[AutoHeal] Failed to execute recovery: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def heal_cycle(self) -> List[Dict[str, Any]]:
        """
        1回の治癒サイクルを実行
        
        Returns
        -------
        List[Dict[str, Any]]
            実行した復旧アクションのリスト
        """
        # 異常を検知
        anomalies = self.check_mini_health()
        
        if not anomalies:
            return []
        
        results = []
        
        # 各異常に対して復旧を実行
        for anomaly in anomalies:
            mini_id = anomaly["mini_id"]
            issue = anomaly["issue"]
            severity = anomaly.get("severity", "medium")
            context = anomaly.get("context", {})
            
            # 連続異常検知のチェック
            history = self.mini_history[mini_id]
            recent_anomalies = [
                h for h in history[-5:]  # 直近5回の履歴
                if h.get("issue") == issue
            ]
            
            if len(recent_anomalies) < self.consecutive_anomaly_threshold:
                # まだ閾値に達していない場合は履歴に記録してスキップ
                history.append({
                    "timestamp": time.time(),
                    "issue": issue,
                    "severity": severity,
                })
                logger.debug(
                    f"[AutoHeal] Anomaly detected but threshold not reached: "
                    f"{mini_id}, issue={issue}, count={len(recent_anomalies)+1}"
                )
                continue
            
            # RecoveryAnalyzerMiniから推奨アクションを取得
            recommendation = self.get_recommended_action(mini_id, issue)
            
            if recommendation:
                action = recommendation.get("action")
                confidence = recommendation.get("confidence", 0.0)
                logger.info(
                    f"[AutoHeal] Recommended action: {mini_id}, "
                    f"action={action}, confidence={confidence:.2f}"
                )
            else:
                # 推奨が得られない場合はデフォルトアクション
                action = "restart_mini_service"
                confidence = 0.5
                logger.warning(
                    f"[AutoHeal] Using default action: {mini_id}, action={action}"
                )
            
            # 復旧を実行
            result = self.execute_recovery(mini_id, action, {
                **context,
                "error_code": issue,
                "recommendation_confidence": confidence,
            })
            
            results.append({
                "mini_id": mini_id,
                "issue": issue,
                "action": action,
                "result": result,
                "timestamp": datetime.now().isoformat(),
            })
            
            # 履歴に記録
            history.append({
                "timestamp": time.time(),
                "issue": issue,
                "severity": severity,
                "action": action,
                "success": result.get("success", False),
            })
            
            # 履歴を保持（最新50件まで）
            if len(history) > 50:
                history[:] = history[-50:]
        
        return results



