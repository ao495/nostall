"""
rule_integration.py
Miniとの統合：検証結果からルール候補を生成
"""
from typing import Dict, Any, Optional, List
from pathlib import Path
from .rule_lifecycle import RuleLifecycleManager, RuleStatus, RuleCandidate
from .policy_loader import load_policy, PromotionPolicy
import logging
import httpx
import asyncio

logger = logging.getLogger("rule_integration")

# Miniサービスのポート番号
SHADOW_RUN_MINI_PORT = 8310
REDUNDANCY_SCAN_MINI_PORT = 8311
STABILITY_JUDGE_MINI_PORT = 8312


class RuleIntegrator:
    """Miniとの統合：検証結果からルール候補を生成"""
    
    def __init__(self, rules_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        rules_dir : Optional[Path]
            ルールファイルを保存するディレクトリ
        """
        from pathlib import Path
        self.lifecycle_manager = RuleLifecycleManager(rules_dir)
        self.policy = load_policy()
    
    def create_rule_from_shadow_run(
        self,
        shadow_run_result: Dict[str, Any],
        redundancy_scan_result: Optional[Dict[str, Any]] = None,
        original_text: Optional[str] = None,
        reduced_text: Optional[str] = None
    ) -> Optional[RuleCandidate]:
        """
        ShadowRunMiniの結果からルール候補を生成する
        
        Parameters
        ----------
        shadow_run_result : Dict[str, Any]
            ShadowRunMiniの比較結果
        redundancy_scan_result : Optional[Dict[str, Any]]
            RedundancyScanMiniの結果（オプション）
        original_text : Optional[str]
            元のテキスト（オプション）
        reduced_text : Optional[str]
            削減後のテキスト（オプション）
        
        Returns
        -------
        Optional[RuleCandidate]
            生成されたルール候補（失敗時はNone）
        """
        # 安全に適用できるかチェック
        if not shadow_run_result.get("safe_to_apply", False):
            logger.info("[RuleIntegrator] Not safe to apply, skipping rule creation")
            return None
        
        # RedundancyScanMiniの結果からルールタイプを決定
        rule_type = "drop_redundant_content"
        condition = {}
        action = {}
        
        if redundancy_scan_result:
            drop_candidates = redundancy_scan_result.get("drop_candidates", [])
            if drop_candidates:
                # 最初の候補を使用
                candidate = drop_candidates[0]
                reason = candidate.get("reason", "unknown")
                
                if reason == "repeated_paragraph":
                    rule_type = "drop_repeated_context"
                elif reason == "explanatory_text":
                    rule_type = "drop_explanatory_text"
                elif reason == "potentially_unused_context":
                    rule_type = "drop_unused_context"
                
                condition = {
                    "pattern": reason,
                    "confidence_threshold": candidate.get("confidence", 0.5)
                }
                
                action = {
                    "type": "drop",
                    "span": candidate.get("span"),
                    "reason": reason
                }
        
        # ルール候補を追加
        rule = self.lifecycle_manager.add_rule_candidate(
            rule_type=rule_type,
            condition=condition,
            action=action
        )
        
        # 初期試行結果を記録（ShadowRunの結果から）
        if shadow_run_result.get("safe_to_apply", False):
            self.lifecycle_manager.record_trial(rule.rule_id, success=True)
        
        logger.info(f"[RuleIntegrator] Created rule candidate: {rule.rule_id}")
        return rule
    
    def create_rule_from_stability_judge(
        self,
        stability_result: Dict[str, Any],
        shadow_run_results: Optional[Dict[str, Any]] = None
    ) -> Optional[RuleCandidate]:
        """
        StabilityJudgeMiniの結果からルール候補を生成する
        
        Parameters
        ----------
        stability_result : Dict[str, Any]
            StabilityJudgeMiniの評価結果
        shadow_run_results : Optional[Dict[str, Any]]
            ShadowRunMiniの結果（オプション）
        
        Returns
        -------
        Optional[RuleCandidate]
            生成されたルール候補（失敗時はNone）
        """
        # 安定性情報を取得
        stability_info = stability_result.get("stability_result", {})
        
        # 安全に適用できるかチェック
        if not stability_info.get("safe_to_apply", False):
            logger.info("[RuleIntegrator] Not safe to apply based on stability, skipping rule creation")
            return None
        
        # ルールタイプを決定（安定性ベースのルール）
        rule_type = "stability_based_reduction"
        
        condition = {
            "stable_rate_threshold": stability_info.get("stable_rate", 0.8),
            "trial_count": stability_info.get("trial_count", 0)
        }
        
        action = {
            "type": "apply_if_stable",
            "min_stable_rate": stability_info.get("stable_rate", 0.8)
        }
        
        # ルール候補を追加
        rule = self.lifecycle_manager.add_rule_candidate(
            rule_type=rule_type,
            condition=condition,
            action=action
        )
        
        # 初期試行結果を記録
        if stability_info.get("safe_to_apply", False):
            self.lifecycle_manager.record_trial(rule.rule_id, success=True)
        
        logger.info(f"[RuleIntegrator] Created rule candidate from stability: {rule.rule_id}")
        return rule
    
    def update_rule_from_trial(
        self,
        rule_id: str,
        trial_result: Dict[str, Any]
    ):
        """
        試行結果からルールを更新する
        
        Parameters
        ----------
        rule_id : str
            ルールID
        trial_result : Dict[str, Any]
            試行結果（ShadowRunMiniやStabilityJudgeMiniの結果）
        """
        success = trial_result.get("safe_to_apply", False)
        self.lifecycle_manager.record_trial(rule_id, success)
        
        # 失敗した場合は停止
        if not success:
            reason = trial_result.get("error", "Unknown error")
            self.lifecycle_manager.suspend_rule(rule_id, reason)
        
        # 自動昇格チェック
        promotable_rules = self.lifecycle_manager.check_auto_promotion()
        if rule_id in promotable_rules:
            # 現在の状態から次の状態に昇格
            rule = self.lifecycle_manager.rules.get(rule_id)
            if rule:
                status_order = [
                    RuleStatus.PROPOSED,
                    RuleStatus.TRIAL,
                    RuleStatus.SEMI_AUTO,
                    RuleStatus.AUTO
                ]
                current_idx = status_order.index(rule.status) if rule.status in status_order else -1
                if current_idx >= 0 and current_idx < len(status_order) - 1:
                    next_status = status_order[current_idx + 1]
                    self.lifecycle_manager.promote_rule(rule_id, next_status)
    
    def get_active_rules(self) -> Dict[str, Any]:
        """
        有効なルール（AUTO状態）を取得する
        
        Returns
        -------
        Dict[str, Any]
            ルールIDをキーとしたルールの辞書
        """
        auto_rules = self.lifecycle_manager.get_rules_by_status(RuleStatus.AUTO)
        semi_auto_rules = self.lifecycle_manager.get_rules_by_status(RuleStatus.SEMI_AUTO)
        
        all_active = {}
        for rule in auto_rules + semi_auto_rules:
            all_active[rule.rule_id] = rule.to_dict()
        
        return all_active


# ヘルパー関数：Miniサービスを呼び出す

async def call_redundancy_scan_mini(text: str) -> Dict[str, Any]:
    """
    RedundancyScanMiniを呼び出す
    
    Parameters
    ----------
    text : str
        スキャンするテキスト
    
    Returns
    -------
    Dict[str, Any]
        Miniサービスのレスポンス
    """
    url = f"http://127.0.0.1:{REDUNDANCY_SCAN_MINI_PORT}/redundancy_scan/scan"
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json={"text": text})
            response.raise_for_status()
            return {
                "status": "ok",
                "result": response.json()
            }
    except httpx.ConnectError:
        logger.warning(f"[MiniIntegration] RedundancyScanMini not available at {url}")
        return {
            "status": "error",
            "error": "Service not available"
        }
    except Exception as e:
        logger.error(f"[MiniIntegration] RedundancyScanMini error: {e}")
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
        操作タイプ（デフォルト: "clarify"）
    batch_mode : bool
        バッチモードを使用するか（デフォルト: True）
    n_trials : int
        試行回数（デフォルト: 3）
    
    Returns
    -------
    Dict[str, Any]
        Miniサービスのレスポンス
    """
    url = f"http://127.0.0.1:{SHADOW_RUN_MINI_PORT}/shadow_run/compare"
    
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:  # 5分タイムアウト
            payload = {
                "original_text": original_text,
                "reduced_text": reduced_text,
                "operation": operation,
                "batch_mode": batch_mode,
                "n_trials": n_trials
            }
            response = await client.post(url, json=payload)
            response.raise_for_status()
            return {
                "status": "ok",
                "result": response.json()
            }
    except httpx.ConnectError:
        logger.warning(f"[MiniIntegration] ShadowRunMini not available at {url}")
        return {
            "status": "error",
            "error": "Service not available"
        }
    except Exception as e:
        logger.error(f"[MiniIntegration] ShadowRunMini error: {e}")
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
        ShadowRunMiniの結果
    comparison_results : Optional[List[Dict[str, Any]]]
        比較結果のリスト（オプション）
    stability_threshold : float
        安定性の閾値（デフォルト: 0.8）
    
    Returns
    -------
    Dict[str, Any]
        Miniサービスのレスポンス
    """
    url = f"http://127.0.0.1:{STABILITY_JUDGE_MINI_PORT}/stability_judge/evaluate"
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            payload = {
                "shadow_run_results": shadow_run_results,
                "comparison_results": comparison_results,
                "stability_threshold": stability_threshold
            }
            response = await client.post(url, json=payload)
            response.raise_for_status()
            return {
                "status": "ok",
                "result": response.json()
            }
    except httpx.ConnectError:
        logger.warning(f"[MiniIntegration] StabilityJudgeMini not available at {url}")
        return {
            "status": "error",
            "error": "Service not available"
        }
    except Exception as e:
        logger.error(f"[MiniIntegration] StabilityJudgeMini error: {e}")
        return {
            "status": "error",
            "error": str(e)
        }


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
        削減後のテキスト（指定されない場合はRedundancyScanMiniの候補から生成）
    operation : str
        操作タイプ（デフォルト: "clarify"）
    batch_mode : bool
        バッチモードを使用するか（デフォルト: True）
    n_trials : int
        試行回数（デフォルト: 3）
    integrator : Optional[RuleIntegrator]
        RuleIntegratorインスタンス（指定されない場合は新規作成）
    
    Returns
    -------
    Dict[str, Any]
        統合結果（各Miniの結果とルール候補を含む）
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

