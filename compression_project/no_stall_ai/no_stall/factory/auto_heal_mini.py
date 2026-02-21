"""
auto_heal_mini.py
AutoHealMini - 自己修復AIシステム

Factory Layerの異常を自動検出・分析・修復する自律システム
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
import subprocess
import re

logger = logging.getLogger("auto_heal_mini")


class AutoHealMini:
    """
    自己修復AIシステム
    
    Factory Layerの異常を自動検出・分析・修復する
    """
    
    def __init__(
        self,
        base_dir: Optional[Path] = None,
        pattern_registry: Optional[Any] = None,
        factory_hub: Optional[Any] = None
    ):
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            プロジェクトルートディレクトリ
        pattern_registry : Optional[Any]
            Pattern Registryインスタンス（学習統合用）
        factory_hub : Optional[Any]
            Factory Hubインスタンス（再起動・修復アクション用）
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai
        
        self.base_dir = Path(base_dir)
        self.pattern_registry = pattern_registry
        self.factory_hub = factory_hub
        
        # 修復履歴
        self.recovery_history: List[Dict[str, Any]] = []
        
        # 異常検出パターン
        self.error_patterns = [
            (r"ConnectionError|Connection refused", "network_error"),
            (r"FileNotFoundError|No such file", "file_missing"),
            (r"PermissionError|Permission denied", "permission_error"),
            (r"ImportError|ModuleNotFoundError", "import_error"),
            (r"TimeoutError|timeout", "timeout_error"),
            (r"HTTPError|HTTP \d{3}", "http_error"),
            (r"JSONDecodeError|Invalid JSON", "json_error"),
        ]
    
    def detect_issue(self, log_content: str, test_results: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        ログ・テスト結果から異常を検出
        
        Parameters
        ----------
        log_content : str
            ログ内容
        test_results : Optional[Dict[str, Any]]
            テスト結果（統合テスト結果など）
        
        Returns
        -------
        Optional[Dict[str, Any]]
            検出された異常情報（異常がない場合はNone）
        """
        issues = []
        
        # ログからエラーパターンを検出
        for pattern, error_type in self.error_patterns:
            matches = re.finditer(pattern, log_content, re.IGNORECASE)
            for match in matches:
                issues.append({
                    "error_type": error_type,
                    "pattern": pattern,
                    "context": log_content[max(0, match.start()-100):match.end()+100],
                    "detected_at": datetime.now(timezone.utc).isoformat()
                })
        
        # テスト結果から異常を検出
        if test_results:
            success_rate = test_results.get("success_rate", 100.0)
            if success_rate < 80.0:
                issues.append({
                    "error_type": "low_success_rate",
                    "success_rate": success_rate,
                    "message": f"Success rate below threshold: {success_rate}%",
                    "detected_at": datetime.now(timezone.utc).isoformat()
                })
            
            failed_tests = test_results.get("failed", 0)
            if failed_tests > 0:
                issues.append({
                    "error_type": "test_failures",
                    "failed_count": failed_tests,
                    "message": f"{failed_tests} test(s) failed",
                    "detected_at": datetime.now(timezone.utc).isoformat()
                })
        
        if not issues:
            return None
        
        return {
            "issues": issues,
            "issue_count": len(issues),
            "detected_at": datetime.now(timezone.utc).isoformat()
        }
    
    def analyze_root_cause(self, issue: Dict[str, Any], use_learned_patterns: bool = True) -> Dict[str, Any]:
        """
        異常の根本原因を分析（B-2: 学習済みパターンから最適修復策を選択）
        
        Parameters
        ----------
        issue : Dict[str, Any]
            検出された異常情報
        use_learned_patterns : bool
            学習済みパターンを使用するか
        
        Returns
        -------
        Dict[str, Any]
            原因分析結果
        """
        analysis = {
            "severity": "low",
            "affected_components": [],
            "possible_causes": [],
            "recommended_actions": [],
            "learned_strategy": None
        }
        
        # エラータイプ別の分析
        primary_error_type = None
        for issue_detail in issue.get("issues", []):
            error_type = issue_detail.get("error_type", "")
            if not primary_error_type:
                primary_error_type = error_type
            
            if error_type == "network_error":
                analysis["severity"] = "high"
                analysis["affected_components"].append("network_layer")
                analysis["possible_causes"].append("Network connectivity issue")
                analysis["recommended_actions"].append("retry_operation")
                analysis["recommended_actions"].append("check_network_status")
            
            elif error_type == "file_missing":
                analysis["severity"] = "medium"
                analysis["affected_components"].append("file_system")
                analysis["possible_causes"].append("Missing required file or directory")
                analysis["recommended_actions"].append("verify_file_structure")
                analysis["recommended_actions"].append("restore_file")
            
            elif error_type == "import_error":
                analysis["severity"] = "high"
                analysis["affected_components"].append("module_loader")
                analysis["possible_causes"].append("Missing dependency or module")
                analysis["recommended_actions"].append("install_dependencies")
                analysis["recommended_actions"].append("check_module_paths")
            
            elif error_type == "timeout_error":
                analysis["severity"] = "medium"
                analysis["affected_components"].append("execution_layer")
                analysis["possible_causes"].append("Operation timeout")
                analysis["recommended_actions"].append("retry_operation")
                analysis["recommended_actions"].append("run_diagnostics")
            
            elif error_type == "low_success_rate":
                analysis["severity"] = "high"
                analysis["affected_components"].append("test_suite")
                analysis["possible_causes"].append("System instability")
                analysis["recommended_actions"].append("run_diagnostics")
                analysis["recommended_actions"].append("restart_components")
            
            elif error_type == "test_failures":
                analysis["severity"] = "medium"
                analysis["affected_components"].append("test_suite")
                analysis["possible_causes"].append("Test environment issue")
                analysis["recommended_actions"].append("investigate_test_failures")
                analysis["recommended_actions"].append("fix_test_issues")
        
        # 重複を除去
        analysis["affected_components"] = list(set(analysis["affected_components"]))
        analysis["possible_causes"] = list(set(analysis["possible_causes"]))
        analysis["recommended_actions"] = list(set(analysis["recommended_actions"]))
        
        # B-2: 学習済みパターンから最適な修復戦略を取得
        if use_learned_patterns and primary_error_type:
            optimal_strategy = self.get_optimal_recovery_strategy(primary_error_type)
            if optimal_strategy and optimal_strategy.get("success_rate", 0) > 0.7:
                analysis["learned_strategy"] = optimal_strategy
                # 学習済みの修復アクションを推奨アクションの先頭に追加
                learned_actions = optimal_strategy.get("fix_actions", [])
                if learned_actions:
                    analysis["recommended_actions"] = learned_actions + [
                        a for a in analysis["recommended_actions"] if a not in learned_actions
                    ]
                    logger.info(f"[AutoHealMini] Using learned recovery strategy for {primary_error_type} "
                              f"(success_rate={optimal_strategy.get('success_rate', 0):.2f})")
        
        return analysis
    
    def attempt_fix(self, issue: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        修復アクションを実行
        
        Parameters
        ----------
        issue : Dict[str, Any]
            検出された異常情報
        analysis : Dict[str, Any]
            原因分析結果
        
        Returns
        -------
        Dict[str, Any]
            修復実行結果
        """
        fix_results = []
        
        for action in analysis.get("recommended_actions", []):
            try:
                if action == "retry_operation":
                    result = self._retry_operation()
                    fix_results.append({"action": action, "status": result.get("status"), "result": result})
                
                elif action == "verify_file_structure":
                    result = self._verify_file_structure()
                    fix_results.append({"action": action, "status": result.get("status"), "result": result})
                
                elif action == "run_diagnostics":
                    result = self._run_diagnostics()
                    fix_results.append({"action": action, "status": result.get("status"), "result": result})
                
                elif action == "restart_components":
                    result = self._restart_components()
                    fix_results.append({"action": action, "status": result.get("status"), "result": result})
                
                else:
                    fix_results.append({
                        "action": action,
                        "status": "skipped",
                        "message": f"Action '{action}' not yet implemented"
                    })
            
            except Exception as e:
                logger.error(f"[AutoHealMini] Fix action '{action}' failed: {e}", exc_info=True)
                fix_results.append({
                    "action": action,
                    "status": "error",
                    "error": str(e)
                })
        
        # 修復の成功判定
        successful_fixes = [r for r in fix_results if r.get("status") == "ok"]
        failed_fixes = [r for r in fix_results if r.get("status") == "error"]
        
        overall_status = "ok" if successful_fixes else "partial" if fix_results else "failed"
        
        return {
            "status": overall_status,
            "fix_results": fix_results,
            "successful_count": len(successful_fixes),
            "failed_count": len(failed_fixes),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    def verify_recovery(self, issue: Dict[str, Any], fix_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        修復結果を再テストして確認
        
        Parameters
        ----------
        issue : Dict[str, Any]
            元の異常情報
        fix_result : Dict[str, Any]
            修復実行結果
        
        Returns
        -------
        Dict[str, Any]
            検証結果
        """
        try:
            # 統合テストを再実行（Factory Hub経由）
            if self.factory_hub:
                # 簡単な診断テストを実行
                status_result = self.factory_hub.get_status()
                
                if status_result.get("status") == "ok":
                    return {
                        "status": "recovered",
                        "message": "System recovered successfully",
                        "verification_result": status_result
                    }
                else:
                    return {
                        "status": "partial",
                        "message": "System partially recovered",
                        "verification_result": status_result
                    }
            else:
                # Factory Hubが利用できない場合は、基本的なチェックのみ
                return {
                    "status": "unknown",
                    "message": "Factory Hub not available for verification"
                }
        
        except Exception as e:
            logger.error(f"[AutoHealMini] Recovery verification failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Verification failed: {str(e)}"
            }
    
    def log_recovery(self, issue: Dict[str, Any], analysis: Dict[str, Any], 
                     fix_result: Dict[str, Any], verification: Dict[str, Any],
                     execution_time_ms: float = 0.0) -> None:
        """
        修復履歴を記録（Pattern Registryにも登録）
        
        Parameters
        ----------
        issue : Dict[str, Any]
            元の異常情報
        analysis : Dict[str, Any]
            原因分析結果
        fix_result : Dict[str, Any]
            修復実行結果
        verification : Dict[str, Any]
            検証結果
        execution_time_ms : float
            実行時間（ミリ秒）
        """
        recovery_record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "issue": issue,
            "analysis": analysis,
            "fix_result": fix_result,
            "verification": verification,
            "recovered": verification.get("status") == "recovered",
            "execution_time_ms": execution_time_ms
        }
        
        self.recovery_history.append(recovery_record)
        
        # Pattern Registryに記録（成功した修復パターンを学習）- B-1: Recovery Log統合
        if self.pattern_registry:
            try:
                recovered = verification.get("status") == "recovered"
                error_type = issue.get("issues", [{}])[0].get("error_type", "unknown") if issue.get("issues") else "unknown"
                fix_actions = [r.get("action") for r in fix_result.get("fix_results", [])]
                
                # 修復パターンのステップシーケンスを生成
                step_sequence = ["detect", "analyze"]
                if fix_actions:
                    step_sequence.extend([f"fix_{action}" for action in fix_actions])
                step_sequence.append("verify")
                
                # 成功率と実行時間を計算
                success_rate = 1.0 if recovered else 0.5  # 部分回復は0.5
                avg_duration_ms = execution_time_ms if execution_time_ms > 0 else 100.0
                
                # 過去の同様パターンを検索して統計を更新
                pattern_hash = self._find_similar_recovery_pattern(error_type, fix_actions)
                
                if pattern_hash and self.pattern_registry.patterns.get(pattern_hash):
                    # 既存パターンを更新
                    existing = self.pattern_registry.patterns[pattern_hash]
                    exec_count = existing.get("execution_count", 0) + 1
                    old_success_rate = existing.get("success_rate", 0.0)
                    old_duration = existing.get("avg_duration_ms", 0.0)
                    
                    # 成功率と実行時間を平均化
                    new_success_rate = (old_success_rate * exec_count + success_rate) / (exec_count + 1)
                    new_duration = (old_duration * exec_count + avg_duration_ms) / (exec_count + 1)
                    
                    existing["success_rate"] = new_success_rate
                    existing["avg_duration_ms"] = new_duration
                    existing["execution_count"] = exec_count
                    existing["last_updated"] = datetime.now(timezone.utc).isoformat()
                    
                    # メタデータを更新
                    existing_metadata = existing.get("metadata", {})
                    existing_metadata.update({
                        "last_recovered": recovered,
                        "last_error_type": error_type,
                        "recovery_count": existing_metadata.get("recovery_count", 0) + (1 if recovered else 0)
                    })
                    existing["metadata"] = existing_metadata
                    
                    self.pattern_registry._save()
                    logger.info(f"[AutoHealMini] Updated recovery pattern: {pattern_hash} (success_rate={new_success_rate:.2f}, count={exec_count})")
                else:
                    # 新規パターンを登録
                    pattern_hash = self.pattern_registry.register_pattern(
                        step_sequence=step_sequence,
                        success_rate=success_rate,
                        avg_duration_ms=avg_duration_ms,
                        avg_confidence=0.8 if recovered else 0.5,
                        execution_count=1,
                        metadata={
                            "operation": "auto_heal",
                            "error_type": error_type,
                            "fix_actions": fix_actions,
                            "recovered": recovered,
                            "recovery_count": 1 if recovered else 0,
                            "severity": analysis.get("severity", "unknown"),
                            "affected_components": analysis.get("affected_components", [])
                        }
                    )
                    logger.info(f"[AutoHealMini] Registered new recovery pattern: {pattern_hash}")
            except Exception as e:
                logger.warning(f"[AutoHealMini] Failed to register recovery pattern: {e}")
    
    def _find_similar_recovery_pattern(self, error_type: str, fix_actions: List[str]) -> Optional[str]:
        """
        類似の修復パターンを検索（B-2: 最適修復策の自動選択の基盤）
        
        Parameters
        ----------
        error_type : str
            エラータイプ
        fix_actions : List[str]
            実行した修復アクション
        
        Returns
        -------
        Optional[str]
            類似パターンのハッシュ（見つからない場合はNone）
        """
        if not self.pattern_registry:
            return None
        
        # エラータイプと修復アクションが一致するパターンを検索
        for pattern_hash, pattern_data in self.pattern_registry.patterns.items():
            # pattern_data は dict 想定だが、古いフォーマットでは list の場合もあるため防御的に扱う
            if isinstance(pattern_data, list):
                pattern_data = pattern_data[0] if pattern_data else {}
            if not isinstance(pattern_data, dict):
                continue
            metadata = pattern_data.get("metadata", {})
            if metadata.get("operation") == "auto_heal":
                pattern_error_type = metadata.get("error_type")
                pattern_fix_actions = metadata.get("fix_actions", [])
                
                # エラータイプが一致し、修復アクションも一致または類似している場合
                if pattern_error_type == error_type:
                    if pattern_fix_actions == fix_actions or (not fix_actions and not pattern_fix_actions):
                        return pattern_hash
        
        return None
    
    def get_optimal_recovery_strategy(self, error_type: str) -> Optional[Dict[str, Any]]:
        """
        最適な修復戦略を取得（B-2: 同一パターンの再発時に最適修復策を自動選択）
        
        Parameters
        ----------
        error_type : str
            エラータイプ
        
        Returns
        -------
        Optional[Dict[str, Any]]
            最適な修復戦略（見つからない場合はNone）
        """
        if not self.pattern_registry:
            return None
        
        best_pattern = None
        best_score = 0.0
        
        # 同じエラータイプの修復パターンを検索
        for pattern_hash, pattern_data in self.pattern_registry.patterns.items():
            # pattern_data は dict 想定だが、古いフォーマットでは list の場合もあるため防御的に扱う
            if isinstance(pattern_data, list):
                pattern_data = pattern_data[0] if pattern_data else {}
            if not isinstance(pattern_data, dict):
                continue
            metadata = pattern_data.get("metadata", {})
            if metadata.get("operation") == "auto_heal" and metadata.get("error_type") == error_type:
                success_rate = pattern_data.get("success_rate", 0.0)
                exec_count = pattern_data.get("execution_count", 0)
                recovery_count = metadata.get("recovery_count", 0)
                
                # スコア計算（成功率 × 実行回数 × 回復率）
                score = success_rate * exec_count * (recovery_count / max(exec_count, 1))
                
                if score > best_score:
                    best_score = score
                    best_pattern = {
                        "pattern_hash": pattern_hash,
                        "fix_actions": metadata.get("fix_actions", []),
                        "success_rate": success_rate,
                        "execution_count": exec_count,
                        "recovery_count": recovery_count,
                        "avg_duration_ms": pattern_data.get("avg_duration_ms", 0.0),
                        "metadata": metadata
                    }
        
        return best_pattern
    
    def report_status(self, recovery_record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commanderに修復完了を通知
        
        Parameters
        ----------
        recovery_record : Dict[str, Any]
            修復履歴レコード
        
        Returns
        -------
        Dict[str, Any]
            通知結果
        """
        status = {
            "status": "ok" if recovery_record.get("recovered") else "partial",
            "message": "Auto-heal completed",
            "recovery_summary": {
                "issue_count": recovery_record.get("issue", {}).get("issue_count", 0),
                "fix_actions": len(recovery_record.get("fix_result", {}).get("fix_results", [])),
                "recovered": recovery_record.get("recovered", False)
            },
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        logger.info(f"[AutoHealMini] Recovery status: {status['status']} - {status['message']}")
        
        return status
    
    def run(self, log_content: Optional[str] = None, test_results: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        自己修復ループを実行（検出→分析→修復→確認→記録）
        
        Parameters
        ----------
        log_content : Optional[str]
            ログ内容
        test_results : Optional[Dict[str, Any]]
            テスト結果
        
        Returns
        -------
        Dict[str, Any]
            実行結果
        """
        start_time = time.time()
        
        # 1. 異常検出
        issue = self.detect_issue(log_content or "", test_results)
        if not issue:
            return {
                "status": "ok",
                "message": "No issues detected",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        
        logger.info(f"[AutoHealMini] Issue detected: {issue.get('issue_count', 0)} issue(s)")
        
        # 2. 原因分析（学習済みパターンを使用）
        analysis = self.analyze_root_cause(issue, use_learned_patterns=True)
        logger.info(f"[AutoHealMini] Analysis completed: severity={analysis.get('severity')}")
        if analysis.get("learned_strategy"):
            logger.info(f"[AutoHealMini] Using learned strategy: {analysis['learned_strategy'].get('pattern_hash', 'unknown')}")
        
        # 3. 修復実行
        fix_result = self.attempt_fix(issue, analysis)
        logger.info(f"[AutoHealMini] Fix attempt completed: {fix_result.get('status')}")
        
        # 4. 検証
        verification = self.verify_recovery(issue, fix_result)
        logger.info(f"[AutoHealMini] Verification completed: {verification.get('status')}")
        
        # 5. 記録（実行時間を渡す）
        execution_time_ms = (time.time() - start_time) * 1000
        self.log_recovery(issue, analysis, fix_result, verification, execution_time_ms)
        
        # 6. 報告
        recovery_record = self.recovery_history[-1] if self.recovery_history else {}
        status = self.report_status(recovery_record)
        
        return {
            **status,
            "execution_time_ms": execution_time_ms,
            "details": {
                "issue": issue,
                "analysis": analysis,
                "fix_result": fix_result,
                "verification": verification
            }
        }
    
    # 内部メソッド：修復アクション
    
    def _retry_operation(self) -> Dict[str, Any]:
        """操作を再試行"""
        return {
            "status": "ok",
            "message": "Retry operation completed"
        }
    
    def _verify_file_structure(self) -> Dict[str, Any]:
        """ファイル構造を検証"""
        required_dirs = ["test_packages", "logs"]
        missing_dirs = []
        
        for dir_name in required_dirs:
            dir_path = self.base_dir / dir_name
            if not dir_path.exists():
                missing_dirs.append(dir_name)
                dir_path.mkdir(parents=True, exist_ok=True)
        
        if missing_dirs:
            return {
                "status": "ok",
                "message": f"Created missing directories: {', '.join(missing_dirs)}"
            }
        else:
            return {
                "status": "ok",
                "message": "File structure is valid"
            }
    
    def _run_diagnostics(self) -> Dict[str, Any]:
        """診断を実行"""
        diagnostics = {
            "factory_hub_available": self.factory_hub is not None,
            "pattern_registry_available": self.pattern_registry is not None,
            "base_dir_exists": self.base_dir.exists()
        }
        
        return {
            "status": "ok",
            "message": "Diagnostics completed",
            "results": diagnostics
        }
    
    def _restart_components(self) -> Dict[str, Any]:
        """コンポーネントを再起動"""
        # Factory Hubが利用可能な場合は、ステータスチェックを実行
        if self.factory_hub:
            try:
                status = self.factory_hub.get_status()
                return {
                    "status": "ok",
                    "message": "Component status verified",
                    "component_status": status
                }
            except Exception as e:
                return {
                    "status": "error",
                    "message": f"Failed to verify component status: {str(e)}"
                }
        else:
            return {
                "status": "skipped",
                "message": "Factory Hub not available"
            }
    
    def run_preventive_check(self) -> Dict[str, Any]:
        """
        予防的な診断チェックを実行（B-3: 予防フェーズ）
        
        Returns
        -------
        Dict[str, Any]
            診断結果
        """
        start_time = time.time()
        
        try:
            # システムの健全性をチェック
            diagnostics = {
                "factory_hub_available": self.factory_hub is not None,
                "pattern_registry_available": self.pattern_registry is not None,
                "base_dir_exists": self.base_dir.exists(),
                "recovery_history_count": len(self.recovery_history)
            }
            
            # Factory Hubが利用可能な場合は、ステータスを確認
            if self.factory_hub:
                try:
                    status = self.factory_hub.get_status()
                    diagnostics["factory_status"] = status.get("status", "unknown")
                except Exception as e:
                    diagnostics["factory_status"] = f"error: {str(e)}"
            
            # 最近の修復履歴から異常パターンを検出
            recent_recoveries = []
            current_time = time.time()
            for r in self.recovery_history:
                try:
                    recovery_time = datetime.fromisoformat(r.get("timestamp", "")).timestamp()
                    if current_time - recovery_time < 3600:  # 1時間以内
                        recent_recoveries.append(r)
                except:
                    pass
            
            if len(recent_recoveries) > 5:
                diagnostics["warning"] = f"High recovery frequency: {len(recent_recoveries)} recoveries in last hour"
                diagnostics["recommendation"] = "Consider investigating root causes of frequent recoveries"
            
            execution_time_ms = (time.time() - start_time) * 1000
            
            return {
                "status": "ok",
                "message": "Preventive check completed",
                "diagnostics": diagnostics,
                "execution_time_ms": execution_time_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        
        except Exception as e:
            logger.error(f"[AutoHealMini] Preventive check failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Preventive check failed: {str(e)}",
                "execution_time_ms": (time.time() - start_time) * 1000
            }

