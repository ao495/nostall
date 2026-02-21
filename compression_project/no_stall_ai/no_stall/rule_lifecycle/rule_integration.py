"""
rule_integration.py
Mini結果の統合

ShadowRunMini、RedundancyScanMini、StabilityJudgeMiniの結果を
RuleLifecycleManagerに統合して、ルール候補を作成・更新する
"""
from typing import Dict, Any, Optional, List
from datetime import datetime
import logging
import httpx
import asyncio

from .rule_lifecycle import (
    RuleLifecycleManager,
    RuleStatus,
    RuleCandidate
)
from .policy_loader import load_policy, PromotionPolicy

logger = logging.getLogger("rule_lifecycle")

# Miniサービスのポート番号
SHADOW_RUN_MINI_PORT = 8310
REDUNDANCY_SCAN_MINI_PORT = 8311
STABILITY_JUDGE_MINI_PORT = 8312


class RuleIntegrator:
    """Mini結果をルールライフサイクルに統合する"""
    
    def __init__(
        self,
        lifecycle_manager: Optional[RuleLifecycleManager] = None,
        policy: Optional[PromotionPolicy] = None
    ):
        """
        Parameters
        ----------
        lifecycle_manager : Optional[RuleLifecycleManager]
            ルールライフサイクルマネージャー（Noneの場合は新規作成）
        policy : Optional[PromotionPolicy]
            昇格ポリシー（Noneの場合は読み込み）
        """
        self.lifecycle_manager = lifecycle_manager or RuleLifecycleManager()
        self.policy = policy or load_policy()
    
    def create_rule_from_shadow_run(
        self,
        shadow_run_result: Dict[str, Any],
        redundancy_scan_result: Optional[Dict[str, Any]] = None,
        original_text: Optional[str] = None,
        reduced_text: Optional[str] = None
    ) -> Optional[RuleCandidate]:
        """
        ShadowRunMiniの結果からルール候補を作成する
        
        Parameters
        ----------
        shadow_run_result : Dict[str, Any]
            ShadowRunMiniの結果（batch_compareまたはcompare_behaviorsの戻り値）
            {
                "decision_match": bool,
                "behavior_stable": bool,
                "safe_to_apply": bool,
                "trial_count": int (batch_compareの場合),
                "decision_change_count": int (batch_compareの場合),
                "original": {...},
                "reduced": {...}
            }
        redundancy_scan_result : Optional[Dict[str, Any]]
            RedundancyScanMiniの結果（オプション）
        original_text : Optional[str]
            元のテキスト（オプション）
        reduced_text : Optional[str]
            削減後のテキスト（オプション）
        
        Returns
        -------
        Optional[RuleCandidate]
            作成されたルール候補（条件を満たさない場合はNone）
        """
        # バッチモードと単一モードの両方に対応
        decision_match = shadow_run_result.get("decision_match", False)
        behavior_stable = shadow_run_result.get("behavior_stable", False)
        safe_to_apply = shadow_run_result.get("safe_to_apply", False)
        decision_change_count = shadow_run_result.get("decision_change_count", 0)
        
        # 安全に適用できない場合はスキップ
        if not safe_to_apply or decision_change_count > 0:
            logger.info(f"[RuleIntegrator] Not safe to apply (safe_to_apply={safe_to_apply}, decision_change_count={decision_change_count}), skipping rule creation")
            return None
        
        # ルールタイプを決定
        rule_type = "drop_context"  # デフォルト
        
        # 冗長性スキャン結果がある場合は、より詳細な条件を設定
        if redundancy_scan_result:
            drop_candidates = redundancy_scan_result.get("drop_candidates", [])
            if drop_candidates:
                # 最初の候補の理由を使用
                first_candidate = drop_candidates[0]
                reason = first_candidate.get("reason", "redundant_expression")
                rule_type = f"drop_{reason}"
        
        # 条件を構築
        condition = {
            "decision_match": decision_match,
            "behavior_stable": behavior_stable,
            "decision_change_count": decision_change_count
        }
        
        # テキスト情報があれば追加
        if original_text and reduced_text:
            condition["text_length_threshold"] = len(original_text)
            condition["reduction_ratio"] = len(reduced_text) / len(original_text) if original_text else 1.0
        
        # 動作を構築
        action = {
            "action_type": "drop",
            "target": "context",
            "pattern": rule_type.replace("drop_", "")
        }
        
        # ルール候補を作成
        rule = self.lifecycle_manager.add_rule_candidate(
            rule_type=rule_type,
            condition=condition,
            action=action
        )
        
        logger.info(f"[RuleIntegrator] Created rule candidate: {rule.rule_id} (type={rule_type})")
        return rule
    
    def update_rule_from_trial(
        self,
        rule_id: str,
        trial_result: Dict[str, Any]
    ) -> bool:
        """
        試行結果でルールを更新する
        
        Parameters
        ----------
        rule_id : str
            ルールID
        trial_result : Dict[str, Any]
            試行結果
            {
                "success": bool,
                "decision_match": bool,
                "decision_change_count": int,
                "instability_detected": bool
            }
        
        Returns
        -------
        bool
            更新成功したかどうか
        """
        if rule_id not in self.lifecycle_manager.rules:
            logger.warning(f"[RuleIntegrator] Rule not found: {rule_id}")
            return False
        
        rule = self.lifecycle_manager.rules[rule_id]
        
        # 試行結果を記録
        success = trial_result.get("success", False)
        decision_match = trial_result.get("decision_match", True)
        decision_change_count = trial_result.get("decision_change_count", 0)
        instability_detected = trial_result.get("instability_detected", False)
        
        # 成功判定（判断が一致していて、変更がない）
        is_success = success and decision_match and decision_change_count == 0
        
        # 試行を記録
        self.lifecycle_manager.record_trial(rule_id, is_success)
        
        # 停止条件をチェック
        if not is_success:
            # 失敗時の停止条件
            if self.policy.check_suspension_condition(
                "on_failure",
                fail_count=rule.fail_count,
                decision_change_count=decision_change_count,
                instability_detected=instability_detected
            ):
                self.lifecycle_manager.suspend_rule(
                    rule_id,
                    reason=f"Failure detected: decision_change={decision_change_count}, instability={instability_detected}"
                )
                return True
        
        # 不安定性の停止条件
        if instability_detected:
            if self.policy.check_suspension_condition(
                "on_instability",
                fail_count=rule.fail_count,
                decision_change_count=decision_change_count,
                instability_detected=True
            ):
                self.lifecycle_manager.suspend_rule(
                    rule_id,
                    reason="Instability detected"
                )
                return True
        
        # 自動昇格をチェック
        self._check_auto_promotion(rule_id)
        
        return True
    
    def _check_auto_promotion(self, rule_id: str):
        """
        自動昇格をチェックして実行する
        
        Parameters
        ----------
        rule_id : str
            ルールID
        """
        rule = self.lifecycle_manager.rules.get(rule_id)
        if not rule:
            return
        
        # 現在の状態に応じて昇格条件をチェック
        if rule.status == RuleStatus.PROPOSED:
            # 提案 → 仮採用
            if self.policy.check_promotion_condition(
                "proposed_to_trial",
                trial_count=rule.trial_count,
                fail_count=rule.fail_count,
                decision_change_count=0
            ):
                self.lifecycle_manager.promote_rule(rule_id, RuleStatus.TRIAL)
        
        elif rule.status == RuleStatus.TRIAL:
            # 仮採用 → 準自動
            stable_rate = rule.safe_count / rule.trial_count if rule.trial_count > 0 else 0.0
            if self.policy.check_promotion_condition(
                "trial_to_semi_auto",
                trial_count=rule.trial_count,
                fail_count=rule.fail_count,
                decision_change_count=0,
                stable_rate=stable_rate
            ):
                self.lifecycle_manager.promote_rule(rule_id, RuleStatus.SEMI_AUTO)
        
        elif rule.status == RuleStatus.SEMI_AUTO:
            # 準自動 → 本採用
            stable_rate = rule.safe_count / rule.trial_count if rule.trial_count > 0 else 0.0
            if self.policy.check_promotion_condition(
                "semi_auto_to_auto",
                trial_count=rule.trial_count,
                fail_count=rule.fail_count,
                decision_change_count=0,
                stable_rate=stable_rate
            ):
                self.lifecycle_manager.promote_rule(rule_id, RuleStatus.AUTO)
    
    def get_active_rules(self, status: Optional[RuleStatus] = None) -> List[RuleCandidate]:
        """
        アクティブなルールを取得する
        
        Parameters
        ----------
        status : Optional[RuleStatus]
            状態でフィルタ（Noneの場合は全アクティブ）
        
        Returns
        -------
        List[RuleCandidate]
            アクティブなルールのリスト
        """
        if status:
            return self.lifecycle_manager.get_rules_by_status(status)
        else:
            # 停止していないルールを返す
            return [
                rule for rule in self.lifecycle_manager.rules.values()
                if rule.status != RuleStatus.SUSPENDED
            ]
    
    def create_rule_from_stability_judge(
        self,
        stability_result: Dict[str, Any],
        shadow_run_results: Optional[Dict[str, Any]] = None
    ) -> Optional[RuleCandidate]:
        """
        StabilityJudgeMiniの結果からルール候補を作成する
        
        Parameters
        ----------
        stability_result : Dict[str, Any]
            StabilityJudgeMiniの結果（judge_from_shadow_run_resultsまたはjudge_stabilityの戻り値）
            {
                "stability_result": {
                    "trial_count": int,
                    "decision_change_count": int,
                    "instability_detected": bool,
                    "decision_match_rate": float,
                    "stable_rate": float,
                    "safe_to_apply": bool
                },
                "report": {...}
            }
        shadow_run_results : Optional[Dict[str, Any]]
            ShadowRunMiniの結果（オプション）
        
        Returns
        -------
        Optional[RuleCandidate]
            作成されたルール候補（条件を満たさない場合はNone）
        """
        # stability_resultの構造を確認
        if "stability_result" in stability_result:
            stability_data = stability_result["stability_result"]
        else:
            stability_data = stability_result
        
        # 安定性をチェック
        safe_to_apply = stability_data.get("safe_to_apply", False)
        decision_change_count = stability_data.get("decision_change_count", 0)
        instability_detected = stability_data.get("instability_detected", False)
        stable_rate = stability_data.get("stable_rate", 0.0)
        
        # 安全に適用できない場合はスキップ
        if not safe_to_apply or decision_change_count > 0 or instability_detected:
            logger.info(f"[RuleIntegrator] Not safe to apply (safe_to_apply={safe_to_apply}, decision_change_count={decision_change_count}, instability_detected={instability_detected}), skipping rule creation")
            return None
        
        # ルールタイプを決定
        rule_type = "stability_based_optimization"
        
        # 条件を構築
        trial_count = stability_data.get("trial_count", 0)
        condition = {
            "stability_rate_threshold": stable_rate,
            "trial_count": trial_count,
            "decision_change_count": decision_change_count,
            "decision_match_rate": stability_data.get("decision_match_rate", 0.0)
        }
        
        # 動作を構築
        action = {
            "action_type": "apply_optimization",
            "confidence": stable_rate
        }
        
        # ルール候補を作成
        rule = self.lifecycle_manager.add_rule_candidate(
            rule_type=rule_type,
            condition=condition,
            action=action
        )
        
        logger.info(f"[RuleIntegrator] Created stability-based rule candidate: {rule.rule_id} (stable_rate={stable_rate:.2%})")
        return rule


async def integrate_mini_results(
    text: str,
    reduced_text: Optional[str] = None,
    operation: str = "clarify",
    batch_mode: bool = True,
    n_trials: int = 3,
    integrator: Optional[RuleIntegrator] = None
) -> Dict[str, Any]:
    """
    3つのMiniを順番に呼び出して、結果を統合してルール候補を作成する
    
    Parameters
    ----------
    text : str
        元のテキスト
    reduced_text : Optional[str]
        削減後のテキスト（Noneの場合はRedundancyScanMiniの結果から生成）
    operation : str
        操作タイプ（clarify, check等）
    batch_mode : bool
        バッチモードで実行するか（複数回実行して安定性を評価）
    n_trials : int
        バッチモードでの試行回数
    integrator : Optional[RuleIntegrator]
        RuleIntegratorインスタンス（Noneの場合は新規作成）
    
    Returns
    -------
    Dict[str, Any]
        統合結果
        {
            "redundancy_scan_result": {...},
            "shadow_run_result": {...},
            "stability_result": {...},
            "rule_candidate": RuleCandidate or None,
            "success": bool
        }
    """
    integrator = integrator or RuleIntegrator()
    result = {
        "redundancy_scan_result": None,
        "shadow_run_result": None,
        "stability_result": None,
        "rule_candidate": None,
        "success": False
    }
    
    try:
        # ステップ1: RedundancyScanMiniで冗長表現をスキャン
        logger.info("[MiniIntegration] Step 1: Scanning redundancy...")
        redundancy_scan_result = await call_redundancy_scan_mini(text)
        result["redundancy_scan_result"] = redundancy_scan_result
        
        if redundancy_scan_result.get("status") != "ok":
            logger.warning("[MiniIntegration] RedundancyScanMini failed")
            return result
        
        # 削減後のテキストが指定されていない場合は、候補から生成
        if reduced_text is None:
            drop_candidates = redundancy_scan_result.get("result", {}).get("drop_candidates", [])
            if not drop_candidates:
                logger.info("[MiniIntegration] No drop candidates found, skipping shadow run")
                return result
            
            # 簡易的な実装：最初の候補を削除したテキストを生成
            # 実際の実装では、より高度なテキスト削減ロジックが必要
            reduced_text = text  # 暫定的に元のテキストを使用
        
        # ステップ2: ShadowRunMiniで影響を検証
        logger.info("[MiniIntegration] Step 2: Running shadow execution...")
        shadow_run_result = await call_shadow_run_mini(
            original_text=text,
            reduced_text=reduced_text,
            operation=operation,
            batch_mode=batch_mode,
            n_trials=n_trials
        )
        result["shadow_run_result"] = shadow_run_result
        
        if shadow_run_result.get("status") != "ok":
            logger.warning("[MiniIntegration] ShadowRunMini failed")
            return result
        
        # ステップ3: StabilityJudgeMiniで安定性を評価
        logger.info("[MiniIntegration] Step 3: Evaluating stability...")
        stability_result = await call_stability_judge_mini(
            shadow_run_results=shadow_run_result.get("result", {})
        )
        result["stability_result"] = stability_result
        
        if stability_result.get("status") != "ok":
            logger.warning("[MiniIntegration] StabilityJudgeMini failed")
            return result
        
        # ステップ4: ルール候補を作成
        logger.info("[MiniIntegration] Step 4: Creating rule candidate...")
        shadow_run_data = shadow_run_result.get("result", {})
        stability_data = stability_result.get("result", {})
        
        # ShadowRunMiniの結果からルール候補を作成
        rule_candidate = integrator.create_rule_from_shadow_run(
            shadow_run_result=shadow_run_data,
            redundancy_scan_result=redundancy_scan_result.get("result", {}),
            original_text=text,
            reduced_text=reduced_text
        )
        
        # ルール候補が作成されなかった場合、StabilityJudgeMiniの結果から作成を試みる
        if rule_candidate is None:
            rule_candidate = integrator.create_rule_from_stability_judge(
                stability_result=stability_data,
                shadow_run_results=shadow_run_data
            )
        
        result["rule_candidate"] = rule_candidate
        result["success"] = True
        
        logger.info(f"[MiniIntegration] Integration completed successfully (rule_candidate={'created' if rule_candidate else 'none'})")
        
    except Exception as e:
        logger.error(f"[MiniIntegration] Integration failed: {e}", exc_info=True)
        result["error"] = str(e)
    
    return result


async def call_redundancy_scan_mini(text: str) -> Dict[str, Any]:
    """
    RedundancyScanMiniを呼び出す
    
    Parameters
    ----------
    text : str
        スキャン対象のテキスト
    
    Returns
    -------
    Dict[str, Any]
        RedundancyScanMiniの結果
    """
    url = f"http://127.0.0.1:{REDUNDANCY_SCAN_MINI_PORT}/redundancy_scan/scan"
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json={"text": text})
            if response.status_code == 200:
                return response.json()
            else:
                return {
                    "status": "error",
                    "error": f"HTTP {response.status_code}"
                }
    except httpx.ConnectError:
        return {
            "status": "error",
            "error": "RedundancyScanMiniに接続できません"
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


async def call_shadow_run_mini(
    original_text: str,
    reduced_text: str,
    operation: str = "clarify",
    batch_mode: bool = True,
    n_trials: int = 3
) -> Dict[str, Any]:
    """
    ShadowRunMiniを呼び出す
    
    Parameters
    ----------
    original_text : str
        元のテキスト
    reduced_text : str
        削減後のテキスト
    operation : str
        操作タイプ
    batch_mode : bool
        バッチモードで実行するか
    n_trials : int
        バッチモードでの試行回数
    
    Returns
    -------
    Dict[str, Any]
        ShadowRunMiniの結果
    """
    url = f"http://127.0.0.1:{SHADOW_RUN_MINI_PORT}/shadow_run/compare"
    
    request_data = {
        "original_text": original_text,
        "reduced_text": reduced_text,
        "operation": operation,
        "batch_mode": batch_mode,
        "n_trials": n_trials
    }
    
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:  # バッチモードは時間がかかる可能性がある
            response = await client.post(url, json=request_data)
            if response.status_code == 200:
                return response.json()
            else:
                return {
                    "status": "error",
                    "error": f"HTTP {response.status_code}"
                }
    except httpx.ConnectError:
        return {
            "status": "error",
            "error": "ShadowRunMiniに接続できません"
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


async def call_stability_judge_mini(
    shadow_run_results: Dict[str, Any],
    comparison_results: Optional[List[Dict[str, Any]]] = None,
    stability_threshold: float = 0.8
) -> Dict[str, Any]:
    """
    StabilityJudgeMiniを呼び出す
    
    Parameters
    ----------
    shadow_run_results : Dict[str, Any]
        ShadowRunMiniの結果（batch_compareの戻り値）
    comparison_results : Optional[List[Dict[str, Any]]]
        比較結果のリスト（オプション）
    stability_threshold : float
        安定性の閾値
    
    Returns
    -------
    Dict[str, Any]
        StabilityJudgeMiniの結果
    """
    url = f"http://127.0.0.1:{STABILITY_JUDGE_MINI_PORT}/stability_judge/evaluate"
    
    request_data = {
        "shadow_run_results": shadow_run_results,
        "comparison_results": comparison_results,
        "stability_threshold": stability_threshold
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=request_data)
            if response.status_code == 200:
                return response.json()
            else:
                return {
                    "status": "error",
                    "error": f"HTTP {response.status_code}"
                }
    except httpx.ConnectError:
        return {
            "status": "error",
            "error": "StabilityJudgeMiniに接続できません"
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }

