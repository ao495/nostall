"""
heal_core.py
AutoHeal Core - 完全自律修復エンジン

HubからMiniの状態を監視し、異常を検知して自動修復を行う。
"""
from __future__ import annotations

import os
import json
import shlex
import subprocess
import sys
import requests
import time
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from collections import defaultdict

try:
    from no_stall_ai.no_stall.nl_cli.path_error_assist_v01 import build_path_error_assist_v01
    from no_stall_ai.no_stall.registries.error_repair_registry import REPAIR_TEMPLATES
except Exception:  # pragma: no cover - supports direct source-tree execution
    from no_stall.nl_cli.path_error_assist_v01 import build_path_error_assist_v01
    from no_stall.registries.error_repair_registry import REPAIR_TEMPLATES

logger = logging.getLogger("auto_heal_mini")

SEARCH_RECOMMENDED_ACTIONS = {
    "open_top_candidate_and_trace_callers",
    "open_definition_and_trace_callers",
    "open_callsite_and_trace_definition",
    "open_top_candidate_and_review_context",
}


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

    def _search_summary_support(self, search_summary: Dict[str, Any] | None) -> float:
        """search_summary が十分に具体的なときだけ微小な補正値を返す。"""
        if not isinstance(search_summary, dict):
            return 0.0

        status = str(search_summary.get("status", "")).lower()
        if status != "success":
            return 0.0

        top_candidate_count = int(search_summary.get("top_candidate_count", 0) or 0)
        if top_candidate_count <= 0:
            return 0.0

        recommended_next_action = str(search_summary.get("recommended_next_action", "")).strip()
        if recommended_next_action not in SEARCH_RECOMMENDED_ACTIONS:
            return 0.0

        top_file_paths = search_summary.get("top_file_paths", [])
        if not isinstance(top_file_paths, list):
            return 0.0

        has_repo_path = any(
            isinstance(path, str)
            and path.replace("\\", "/").startswith(("no_stall/", "scripts/", "tests/"))
            for path in top_file_paths
        )
        if not has_repo_path:
            return 0.0

        return 0.05

    def _build_search_hint(self, search_summary: Dict[str, Any] | None) -> str | None:
        """復旧説明に添える短い search_hint を作る。"""
        if self._search_summary_support(search_summary) <= 0.0:
            return None

        top_file_paths = search_summary.get("top_file_paths", []) if isinstance(search_summary, dict) else []
        recommended_next_action = ""
        if isinstance(search_summary, dict):
            recommended_next_action = str(search_summary.get("recommended_next_action", "")).strip()

        top_paths_text = ", ".join(str(path) for path in top_file_paths[:3] if str(path).strip())
        if top_paths_text and recommended_next_action:
            return f"search_hint: top_paths={top_paths_text}; next_action={recommended_next_action}"
        if top_paths_text:
            return f"search_hint: top_paths={top_paths_text}"
        if recommended_next_action:
            return f"search_hint: next_action={recommended_next_action}"
        return None
    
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
            search_summary = context.get("search_summary")
            search_support_score = self._search_summary_support(search_summary)
            search_hint = self._build_search_hint(search_summary)

            recommendation_confidence = context.get("recommendation_confidence", 0.0)
            if isinstance(recommendation_confidence, (int, float)):
                recommendation_confidence = min(0.99, float(recommendation_confidence) + search_support_score)

            enriched_context = {
                "mini_name": mini_id,
                **context,
                "recommendation_confidence": recommendation_confidence,
            }
            if search_hint:
                enriched_context["search_hint"] = search_hint
                enriched_context["search_support_score"] = search_support_score

            payload = {
                "mini": mini_id,
                "error_code": context.get("error_code", "AutoHeal"),
                "action": action,
                "context": enriched_context,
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
                search_support_score = self._search_summary_support(context.get("search_summary"))
                if search_support_score > 0.0:
                    confidence = min(0.99, float(confidence) + search_support_score)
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


class AutoHealEngine:
    """Registry-based CLI repair engine for local developer failures."""

    def __init__(self, templates: Dict[str, Any] | None = None):
        self.templates = templates or REPAIR_TEMPLATES
        self.execution_log: list[dict[str, Any]] = []

    def build_context(
        self,
        error_type: str,
        error_output: str,
        *,
        cwd: str | Path | None = None,
        command: list[str] | None = None,
        input_path: str = "",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Collect the stable environment facts needed for strategy selection."""
        cwd_path = Path(cwd).resolve() if cwd is not None else Path.cwd().resolve()
        command_tokens = list(command or [])
        path_text = input_path or self._extract_input_path(command_tokens)
        python_executable = self._resolve_python_executable(cwd_path)
        return {
            "cwd": str(cwd_path),
            "python_executable": python_executable,
            "error_type": error_type,
            "error_output": error_output,
            "command": command_tokens,
            "input_path": path_text,
            "has_input_path": bool(path_text),
            "dry_run": bool(dry_run),
            "venv_exists": self.check_venv_exists(cwd_path),
            "venv_broken_likely": self.check_venv_health(cwd_path) == "broken",
            "requirements_exists": (cwd_path / "requirements.txt").exists(),
            "python_version": sys.version,
            "pip_list": self.get_pip_list(cwd_path),
            "git_status_before": self._git_status_porcelain(cwd_path),
        }

    def check_venv_exists(self, cwd: Path | None = None) -> bool:
        """Return whether a common local virtual environment exists."""
        base = cwd or Path.cwd()
        return (base / "venv").exists() or (base / ".venv").exists()

    def check_venv_health(self, cwd: Path | None = None) -> str:
        """Classify the active Python runtime and common venv layout as healthy/broken."""
        base = cwd or Path.cwd()
        venv_dirs = [base / ".venv", base / "venv"]
        existing_venv = next((path for path in venv_dirs if path.exists()), None)
        if existing_venv is not None:
            scripts_python = existing_venv / "Scripts" / "python.exe"
            bin_python = existing_venv / "bin" / "python"
            lib_dir = existing_venv / "Lib"
            posix_lib_dir = existing_venv / "lib"
            if not (scripts_python.exists() or bin_python.exists()):
                return "broken"
            if not (lib_dir.exists() or posix_lib_dir.exists()):
                return "broken"

        python_executable = self._resolve_python_executable(base)
        result = self.run_command(
            [python_executable, "-c", "import sys"],
            {"cwd": str(base), "python_executable": python_executable},
            timeout=5,
        )
        return "healthy" if result["success"] else "broken"

    def get_pip_list(self, cwd: Path | None = None) -> list[str]:
        base = cwd or Path.cwd()
        python_executable = self._resolve_python_executable(base)
        result = self.run_command(
            [python_executable, "-m", "pip", "list", "--format=freeze"],
            {"cwd": str(base), "python_executable": python_executable},
            timeout=10,
        )
        if not result["success"]:
            return []
        return [line.strip() for line in result["stdout"].splitlines() if line.strip()]

    def select_strategy(
        self,
        strategies: list[dict[str, Any]],
        context: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Select the first priority-ranked strategy whose preconditions match."""
        valid = [
            strategy
            for strategy in strategies
            if self.evaluate_precondition(strategy.get("precondition", {}), context)
        ]
        candidates = valid or list(strategies)
        if not candidates:
            return None
        return sorted(candidates, key=lambda row: int(row.get("priority", 999)))[0]

    def get_rejected_strategies(
        self,
        strategies: list[dict[str, Any]],
        context: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Return strategies whose preconditions did not match the context."""
        return [
            strategy
            for strategy in strategies
            if not self.evaluate_precondition(strategy.get("precondition", {}), context)
        ]

    def get_rejection_reason(
        self,
        precondition: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, dict[str, Any]]:
        """Explain the exact precondition mismatches for decision analysis."""
        reason: dict[str, dict[str, Any]] = {}
        for key, required_value in precondition.items():
            actual_value = context.get(key)
            if actual_value != required_value:
                reason[key] = {
                    "required": required_value,
                    "actual": actual_value,
                }
        return reason

    def evaluate_precondition(
        self,
        precondition: dict[str, Any],
        context: dict[str, Any],
    ) -> bool:
        for key, required_value in precondition.items():
            if context.get(key) != required_value:
                return False
        return True

    def execute_strategy(
        self,
        strategy: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        step_results: list[dict[str, Any]] = []
        for step in strategy.get("steps", []):
            result = self.run_step(step, context)
            step_results.append(
                {
                    "step_name": step.get("name", ""),
                    "cmd": self._display_command(step.get("cmd", step.get("action", ""))),
                    "success": result["success"],
                    "stdout": result.get("stdout", ""),
                    "stderr": result.get("stderr", ""),
                    "returncode": result.get("returncode"),
                    "data": result.get("data"),
                }
            )
            if not result["success"] and step.get("expect") == "success":
                break

        verify_result = self.verify_strategy(strategy, step_results, context)
        result = {
            "strategy_name": strategy.get("name", ""),
            "precondition_used": strategy.get("precondition", {}),
            "hypothesis": strategy.get("hypothesis", ""),
            "expected_effect": strategy.get("expected_effect", ""),
            "risk": strategy.get("risk", ""),
            "steps": step_results,
            "verify": verify_result,
            "details": verify_result["details"],
            "score": verify_result["score"],
            "confidence": verify_result["confidence"],
            "success": verify_result["score"] > 0.5,
        }
        return result

    def run_step(self, step: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        action = str(step.get("action", "")).strip()
        if action == "path_error_assist":
            return self._run_path_error_assist(context)
        command = step.get("cmd")
        if context.get("dry_run"):
            return {
                "success": True,
                "stdout": f"dry_run: {self._display_command(command)}",
                "stderr": "",
                "returncode": 0,
            }
        return self.run_command(command, context)

    def run_command(
        self,
        command: Any,
        context: dict[str, Any],
        *,
        timeout: int = 30,
    ) -> dict[str, Any]:
        if not command:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        if isinstance(command, str):
            command_tokens = shlex.split(command, posix=(os.name != "nt"))
        else:
            command_tokens = [str(token) for token in command]
        python_executable = str(context.get("python_executable") or "python")
        if command_tokens and command_tokens[0].lower() in {"python", "python.exe"}:
            command_tokens[0] = python_executable
        try:
            completed = subprocess.run(
                command_tokens,
                cwd=str(context.get("cwd") or Path.cwd()),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
            return {
                "success": completed.returncode == 0,
                "stdout": completed.stdout,
                "stderr": completed.stderr,
                "returncode": int(completed.returncode),
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "stdout": "", "stderr": "Command timeout", "returncode": -1}
        except Exception as exc:
            return {"success": False, "stdout": "", "stderr": str(exc), "returncode": -1}

    def verify_strategy(
        self,
        strategy: dict[str, Any],
        step_results: list[dict[str, Any]],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        verify_config = strategy.get("verify", {})
        primary = verify_config.get("primary")
        primary_result = self._run_primary_check(primary, step_results, context)
        error_resolved = 1.0 if primary_result["success"] else 0.0
        command_completed = 1.0 if all(row["success"] for row in step_results) else 0.0
        secondary_results = [
            (
                {
                    "success": True,
                    "stdout": f"dry_run: {self._display_command(cmd)}",
                    "stderr": "",
                    "returncode": 0,
                }
                if context.get("dry_run")
                else self.run_command(cmd, context)
            )
            for cmd in verify_config.get("secondary", [])
            if cmd
        ]
        secondary_pass_count = sum(1 for row in secondary_results if row["success"])
        blast_ok = self.check_blast_radius(verify_config, context)
        score = min(error_resolved, command_completed, blast_ok)
        secondary_ratio = (
            secondary_pass_count / len(secondary_results)
            if secondary_results else 0.0
        )
        confidence = score * (0.7 + 0.3 * secondary_ratio)
        return {
            "score": score,
            "confidence": confidence,
            "details": {
                "error_resolved": error_resolved,
                "command_completed": command_completed,
                "blast_ok": blast_ok,
                "secondary_pass": secondary_pass_count,
                "secondary_total": len(secondary_results),
                "primary_check_cmd": self._display_command(primary),
                "primary_check_success": primary_result["success"],
                "primary_stdout_tail": primary_result.get("stdout", "")[-300:],
                "primary_stderr_tail": primary_result.get("stderr", "")[-300:],
            },
        }

    def check_blast_radius(self, verify_config: dict[str, Any], context: dict[str, Any]) -> float:
        blast_check = str(verify_config.get("blast_check", "minimal"))
        if blast_check == "minimal":
            return 1.0
        if blast_check == "git_status_unchanged":
            before = context.get("git_status_before", "")
            after = self._git_status_porcelain(Path(context["cwd"]))
            return 1.0 if before == after else 0.5
        return 0.0

    def repair(
        self,
        error_type: str,
        error_output: str = "",
        *,
        cwd: str | Path | None = None,
        command: list[str] | None = None,
        input_path: str = "",
        dry_run: bool = False,
        fallback_enabled: bool = False,
        success_threshold: float = 0.8,
    ) -> dict[str, Any]:
        return self.repair_with_decision_log(
            error_type,
            error_output,
            cwd=cwd,
            command=command,
            input_path=input_path,
            dry_run=dry_run,
            fallback_enabled=fallback_enabled,
            success_threshold=success_threshold,
        )

    def repair_with_decision_log(
        self,
        error_type: str,
        error_output: str = "",
        *,
        cwd: str | Path | None = None,
        command: list[str] | None = None,
        input_path: str = "",
        dry_run: bool = False,
        fallback_enabled: bool = False,
        success_threshold: float = 0.8,
    ) -> dict[str, Any]:
        started_at = time.time()
        context = self.build_context(
            error_type,
            error_output,
            cwd=cwd,
            command=command,
            input_path=input_path,
            dry_run=dry_run,
        )
        template = self.templates.get(error_type)
        if not template:
            decision_log = {
                "error_type": error_type,
                "error_output": error_output[:200],
                "context_snapshot": self._decision_context_snapshot(context),
                "decision": {
                    "selected_strategy": "",
                    "priority": None,
                    "reason": {},
                    "alternatives_available": [],
                    "decision_failure": f"Unknown error type: {error_type}",
                },
                "execution": {"strategy_name": "", "steps": []},
                "verification": {"score": 0.0, "confidence": 0.0, "details": {}},
                "judgment": {
                    "decision_correct": False,
                    "alternative_would_succeed": "not_tested",
                    "risk_assessment": "unknown",
                },
            }
            result = {
                "success": False,
                "error": f"Unknown error type: {error_type}",
                "score": 0.0,
                "confidence": 0.0,
                "decision_log": decision_log,
            }
            self.execution_log.append(decision_log)
            return result
        strategy = self.select_strategy(template.get("strategies", []), context)
        if not strategy:
            decision_log = {
                "error_type": error_type,
                "error_output": error_output[:200],
                "context_snapshot": self._decision_context_snapshot(context),
                "decision": {
                    "selected_strategy": "",
                    "priority": None,
                    "reason": {},
                    "alternatives_available": [],
                    "decision_failure": "No valid strategy found",
                },
                "execution": {"strategy_name": "", "steps": []},
                "verification": {"score": 0.0, "confidence": 0.0, "details": {}},
                "judgment": {
                    "decision_correct": False,
                    "alternative_would_succeed": "not_tested",
                    "risk_assessment": "unknown",
                },
            }
            result = {
                "success": False,
                "error": "No valid strategy found",
                "score": 0.0,
                "confidence": 0.0,
                "decision_log": decision_log,
            }
            self.execution_log.append(decision_log)
            return result

        decision_log = self._build_decision_log(
            error_type=error_type,
            error_output=error_output,
            strategies=template.get("strategies", []),
            selected_strategy=strategy,
            context=context,
        )
        attempts: list[dict[str, Any]] = []
        for attempt_index, attempt_strategy in enumerate(
            self._strategy_attempt_order(template.get("strategies", []), strategy),
            1,
        ):
            result = self.execute_strategy(attempt_strategy, context)
            result["attempt_index"] = attempt_index
            result["error_type"] = error_type
            result["category"] = template.get("category", "")
            attempts.append(result)
            if result.get("score", 0.0) >= success_threshold:
                break
            if not fallback_enabled:
                break

        attempts_public = [dict(attempt) for attempt in attempts]
        result = dict(attempts[-1])
        result["all_attempts"] = attempts_public
        result["fallback_used"] = len(attempts) > 1
        result["success_threshold"] = success_threshold
        decision_log["execution"] = {
            "strategy_name": result.get("strategy_name", ""),
            "steps": result.get("steps", []),
            "attempts": attempts_public,
        }
        decision_log["verification"] = result.get("verify", {})
        decision_log["judgment"] = {
            "decision_correct": bool(result.get("success")),
            "alternative_would_succeed": "not_tested",
            "risk_assessment": strategy.get("risk", "unknown"),
        }
        result["decision_log"] = decision_log
        result["duration_sec"] = round(time.time() - started_at, 3)
        self.execution_log.append(decision_log)
        return result

    def log_decision(self, decision_log: dict[str, Any]) -> None:
        """Emit a decision log as JSON for external collection."""
        print(json.dumps(decision_log, ensure_ascii=False, indent=2, default=str))

    def log_repair_result(self, result: dict[str, Any]) -> None:
        """Print a compact, analysis-friendly repair summary."""
        details = result.get("details", {})
        print("[NoStall Repair]")
        print(f"strategy: {result.get('strategy_name', '')}")
        print(f"success: {result.get('success', False)}")
        print(f"score: {float(result.get('score', 0.0)):.2f}")
        print(f"confidence: {float(result.get('confidence', 0.0)):.2f}")
        print(f"error_resolved: {float(details.get('error_resolved', 0.0)):.2f}")
        print(f"command_completed: {float(details.get('command_completed', 0.0)):.2f}")
        print(f"blast_ok: {float(details.get('blast_ok', 0.0)):.2f}")
        print(f"primary_check: {details.get('primary_check_cmd', '')}")
        for index, step in enumerate(result.get("steps", []), 1):
            marker = "PASS" if step.get("success") else "FAIL"
            print(f"step_{index}: {step.get('step_name', '')} {marker}")
            if not step.get("success") and step.get("stderr"):
                print(f"step_{index}_stderr: {str(step['stderr'])[:200]}")

    def log_visual_repair_result(
        self,
        result: dict[str, Any],
        *,
        markdown_path: str = "",
    ) -> None:
        """Print a human-readable repair trace from the decision log."""
        decision_log = result.get("decision_log", {})
        context = decision_log.get("context_snapshot", {}) if isinstance(decision_log, dict) else {}
        decision = decision_log.get("decision", {}) if isinstance(decision_log, dict) else {}
        verification = decision_log.get("verification", {}) if isinstance(decision_log, dict) else {}
        details = verification.get("details", {}) if isinstance(verification, dict) else {}

        error_output = str(decision_log.get("error_output") or result.get("error_type") or "").strip()
        first_error_line = error_output.splitlines()[0] if error_output else result.get("error_type", "")

        print()
        print("🔍 Analyzing error...")
        print(f"   └─ {first_error_line}")
        print()
        print("📊 Building context...")
        for key in ["venv_exists", "venv_broken_likely", "requirements_exists", "python_executable"]:
            if key in context:
                print(f"   ├─ {key}: {self._visual_value(context.get(key))}")
        python_version = str(context.get("python_version", "")).splitlines()[0]
        if python_version:
            print(f"   └─ python_version: {python_version}")
        print()
        print("🎯 Strategy selection...")
        selected = decision.get("selected_strategy", "")
        priority = decision.get("priority", "")
        print(f"   └─ Selected: {selected} (priority {priority})")
        alternatives = decision.get("alternatives_available", [])
        if isinstance(alternatives, list) and alternatives:
            print("   Alternatives:")
            for alternative in alternatives:
                if not isinstance(alternative, dict):
                    continue
                status = (
                    "available, lower priority"
                    if alternative.get("precondition_met")
                    else "rejected"
                )
                print(
                    f"   ├─ {alternative.get('strategy', '')} "
                    f"(priority {alternative.get('priority', '')}): {status}"
                )
        print()
        print("⚙️  Execution...")
        attempts = result.get("all_attempts") or [result]
        total_attempts = len(attempts)
        threshold = float(result.get("success_threshold", 0.8))
        for attempt_index, attempt in enumerate(attempts, 1):
            print(f"   Attempt {attempt_index}/{total_attempts}: {attempt.get('strategy_name', selected)}")
            for index, step in enumerate(attempt.get("steps", []), 1):
                symbol = "✓" if step.get("success") else "✗"
                print(f"   ├─ Step {index}: {step.get('step_name', '')} {symbol}")
                if not step.get("success") and step.get("stderr"):
                    print(f"   │  └─ {str(step.get('stderr', '')).strip()[:160]}")
            print(
                f"   └─ Score: {float(attempt.get('score', 0.0)):.1f} | "
                f"Confidence: {float(attempt.get('confidence', 0.0)):.1f}"
            )
            if float(attempt.get("score", 0.0)) < threshold and attempt_index < total_attempts:
                print(f"   🔁 Fallback triggered (score {float(attempt.get('score', 0.0)):.1f} < {threshold:.1f})")
        print()
        if result.get("success"):
            if result.get("fallback_used"):
                print(f"✅ Recovery successful via fallback (attempt {total_attempts})")
            else:
                print("✅ Recovery successful")
        else:
            print("❌ Recovery failed")
        print()
        print("🧪 Verification...")
        print(f"   ├─ error_resolved: {self._visual_value(details.get('error_resolved'))}")
        print(f"   ├─ command_completed: {self._visual_value(details.get('command_completed'))}")
        print(f"   └─ blast_ok: {self._visual_value(details.get('blast_ok'))}")
        if markdown_path:
            print()
            print(f"📝 Full log: {markdown_path}")
        print()

    def write_markdown_report(
        self,
        result: dict[str, Any],
        *,
        log_dir: str | Path | None = None,
    ) -> Path:
        """Write a Markdown report and return the generated path."""
        decision_log = result.get("decision_log", {})
        context = decision_log.get("context_snapshot", {}) if isinstance(decision_log, dict) else {}
        error_type = str(result.get("error_type") or decision_log.get("error_type") or "repair")
        base_dir = Path(log_dir) if log_dir is not None else Path(context.get("cwd") or Path.cwd()) / ".nostall" / "logs"
        base_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = base_dir / f"repair_{error_type}_{stamp}.md"
        path.write_text(self.generate_markdown_report(result), encoding="utf-8")
        return path

    def generate_markdown_report(self, result: dict[str, Any]) -> str:
        """Generate a Markdown repair report from the decision log."""
        decision_log = result.get("decision_log", {})
        context = decision_log.get("context_snapshot", {}) if isinstance(decision_log, dict) else {}
        decision = decision_log.get("decision", {}) if isinstance(decision_log, dict) else {}
        judgment = decision_log.get("judgment", {}) if isinstance(decision_log, dict) else {}
        verification = decision_log.get("verification", {}) if isinstance(decision_log, dict) else {}
        details = verification.get("details", {}) if isinstance(verification, dict) else {}
        alternatives = decision.get("alternatives_available", [])
        result_label = "SUCCESS" if result.get("success") else "FAILED"

        lines = [
            "# NoStall Repair Log",
            f"**Date**: {datetime.now().isoformat(timespec='seconds')}",
            f"**Error Type**: {result.get('error_type', '')}",
            f"**Result**: {result_label}",
            f"**Duration**: {float(result.get('duration_sec', 0.0)):.3f}s",
            "",
            "## Error Detection",
            f"- **Pattern**: {decision_log.get('error_output') or result.get('error_type', '')}",
            "- **Context**:",
        ]
        for key in ["venv_exists", "venv_broken_likely", "requirements_exists", "python_executable"]:
            if key in context:
                lines.append(f"  - {key}: {context.get(key)}")
        if context.get("python_version"):
            lines.append(f"  - python_version: {str(context.get('python_version')).splitlines()[0]}")

        lines.extend(
            [
                "",
                "## Strategy Decision",
                f"- **Selected**: {decision.get('selected_strategy', '')} "
                f"(priority {decision.get('priority', '')})",
                f"- **Reason**: `{json.dumps(decision.get('reason', {}), ensure_ascii=False)}`",
                "- **Alternatives**:",
            ]
        )
        if isinstance(alternatives, list) and alternatives:
            for alternative in alternatives:
                if isinstance(alternative, dict):
                    lines.append(
                        f"  - {alternative.get('strategy', '')}: "
                        f"precondition_met={alternative.get('precondition_met')} "
                        f"selection_status="
                        f"{'available_lower_priority' if alternative.get('precondition_met') else 'rejected'} "
                        f"reason=`{json.dumps(alternative.get('reason_rejected', {}), ensure_ascii=False)}`"
                    )
        else:
            lines.append("  - none")

        lines.extend(
            [
                "",
            ]
        )
        attempts = result.get("all_attempts") or [result]
        for attempt_index, attempt in enumerate(attempts, 1):
            lines.extend(
                [
                    "",
                    f"## Attempt {attempt_index}: {attempt.get('strategy_name', '')}",
                    "### Steps",
                ]
            )
            for index, step in enumerate(attempt.get("steps", []), 1):
                symbol = "PASS" if step.get("success") else "FAILED"
                lines.extend(
                    [
                        f"{index}. **{step.get('step_name', '')}**",
                        f"   - Command: `{step.get('cmd', '')}`",
                        f"   - Result: {symbol}",
                    ]
                )
                if step.get("stderr"):
                    lines.append(f"   - Error: `{str(step.get('stderr', '')).strip()[:300]}`")
            lines.extend(
                [
                    "",
                    "### Attempt Verification",
                    f"- Score: {float(attempt.get('score', 0.0)):.2f} / 1.00",
                    f"- Confidence: {float(attempt.get('confidence', 0.0)):.2f} / 1.00",
                ]
            )

        lines.extend(
            [
                "",
                "### Verification",
                f"- Primary Check: `{details.get('primary_check_cmd', '')}`",
                f"- Primary Result: {'PASS' if details.get('primary_check_success') else 'FAILED'}",
                f"- Score: {float(result.get('score', 0.0)):.2f} / 1.00",
                f"- Confidence: {float(result.get('confidence', 0.0)):.2f} / 1.00",
                "",
                "### Judgment",
                f"- Decision Correct: {bool(judgment.get('decision_correct'))}",
                f"- Alternative Would Succeed: {judgment.get('alternative_would_succeed', 'not_tested')}",
                f"- Risk Assessment: {judgment.get('risk_assessment', 'unknown')}",
                "",
                "## Summary",
                f"- Final Success: {bool(result.get('success'))}",
                f"- Total Attempts: {len(attempts)}",
                f"- Fallback Used: {bool(result.get('fallback_used'))}",
                f"- Total Duration: {float(result.get('duration_sec', 0.0)):.3f}s",
            ]
        )
        return "\n".join(lines) + "\n"

    def _run_primary_check(
        self,
        primary: Any,
        step_results: list[dict[str, Any]],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        if primary == "path_assist_has_recommendation":
            data = self._latest_step_data(step_results)
            ok = bool(data.get("recommended_path")) and bool(data.get("safe_rerun_command"))
            return {
                "success": ok,
                "stdout": str(data),
                "stderr": "" if ok else "path assist has no recommendation",
                "returncode": 0 if ok else 1,
            }
        if primary == "manual_review_required":
            return {
                "success": False,
                "stdout": "",
                "stderr": "manual review required",
                "returncode": 1,
            }
        if context.get("dry_run"):
            return {
                "success": True,
                "stdout": f"dry_run: {self._display_command(primary)}",
                "stderr": "",
                "returncode": 0,
            }
        return self.run_command(primary, context)

    def _run_path_error_assist(self, context: dict[str, Any]) -> dict[str, Any]:
        command = list(context.get("command") or [])
        input_path = str(context.get("input_path") or self._extract_input_path(command)).strip()
        assist = build_path_error_assist_v01(
            cwd=Path(context["cwd"]),
            input_path=input_path,
            command=command,
        )
        ok = bool(assist.get("recommended_path"))
        return {
            "success": ok,
            "stdout": str(assist),
            "stderr": "" if ok else "no candidate path found",
            "returncode": 0 if ok else 1,
            "data": assist,
        }

    def _git_status_porcelain(self, cwd: Path) -> str:
        result = self.run_command(["git", "status", "--porcelain"], {"cwd": str(cwd)}, timeout=10)
        return result["stdout"] if result["success"] else ""

    def _build_decision_log(
        self,
        *,
        error_type: str,
        error_output: str,
        strategies: list[dict[str, Any]],
        selected_strategy: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        selected_name = selected_strategy.get("name", "")
        alternatives: list[dict[str, Any]] = []
        for strategy in strategies:
            strategy_name = strategy.get("name", "")
            if strategy_name == selected_name:
                continue
            precondition = strategy.get("precondition", {})
            precondition_met = self.evaluate_precondition(precondition, context)
            alternatives.append(
                {
                    "strategy": strategy_name,
                    "priority": strategy.get("priority"),
                    "precondition_met": precondition_met,
                    "reason_rejected": (
                        {}
                        if precondition_met
                        else self.get_rejection_reason(precondition, context)
                    ),
                }
            )
        return {
            "error_type": error_type,
            "error_output": error_output[:200],
            "context_snapshot": self._decision_context_snapshot(context),
            "decision": {
                "selected_strategy": selected_name,
                "priority": selected_strategy.get("priority"),
                "reason": selected_strategy.get("precondition", {}),
                "alternatives_available": alternatives,
            },
            "execution": {"strategy_name": "", "steps": []},
            "verification": {"score": 0.0, "confidence": 0.0, "details": {}},
            "judgment": {
                "decision_correct": False,
                "alternative_would_succeed": "not_tested",
                "risk_assessment": selected_strategy.get("risk", "unknown"),
            },
        }

    def _decision_context_snapshot(self, context: dict[str, Any]) -> dict[str, Any]:
        keys = [
            "cwd",
            "python_executable",
            "venv_exists",
            "venv_broken_likely",
            "requirements_exists",
            "has_input_path",
            "input_path",
            "dry_run",
            "python_version",
            "error_type",
        ]
        snapshot = {key: context.get(key) for key in keys if key in context}
        pip_list = context.get("pip_list", [])
        snapshot["pip_list_count"] = len(pip_list) if isinstance(pip_list, list) else 0
        return snapshot

    def _strategy_attempt_order(
        self,
        strategies: list[dict[str, Any]],
        selected_strategy: dict[str, Any],
    ) -> list[dict[str, Any]]:
        selected_name = selected_strategy.get("name", "")
        remaining = [
            strategy
            for strategy in sorted(strategies, key=lambda row: int(row.get("priority", 999)))
            if strategy.get("name", "") != selected_name
        ]
        return [selected_strategy, *remaining]

    def _resolve_python_executable(self, cwd: Path) -> str:
        for candidate in [
            cwd / ".venv" / "Scripts" / "python.exe",
            cwd / "venv" / "Scripts" / "python.exe",
            cwd / ".venv" / "bin" / "python",
            cwd / "venv" / "bin" / "python",
        ]:
            if candidate.exists():
                return str(candidate)
        return "python"

    def _extract_input_path(self, command: list[str]) -> str:
        for token in command:
            if not token or token.startswith("-"):
                continue
            if token in {"python", "python3", "py", "pytest", "-m"}:
                continue
            head = token.split("::", 1)[0]
            if head.endswith(".py") or "/" in head or "\\" in head:
                return head
        return ""

    def _latest_step_data(self, step_results: list[dict[str, Any]]) -> dict[str, Any]:
        for row in reversed(step_results):
            data = row.get("data")
            if isinstance(data, dict):
                return data
        return {}

    def _display_command(self, command: Any) -> str:
        if command is None:
            return ""
        if isinstance(command, str):
            return command
        if isinstance(command, list):
            return " ".join(str(part) for part in command)
        return str(command)

    def _visual_value(self, value: Any) -> str:
        if isinstance(value, bool):
            return "✓" if value else "✗"
        if isinstance(value, (int, float)) and value in {0, 0.0, 1, 1.0}:
            return "✓" if float(value) >= 1.0 else "✗"
        return str(value)

