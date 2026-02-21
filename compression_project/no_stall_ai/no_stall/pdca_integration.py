"""
pdca_integration.py
PDCA Architecture と Commander の統合

Execution → Evaluation → Improvement の最小ループを実装
"""
import logging
from typing import Dict, Any, Optional
from datetime import datetime
import uuid

from no_stall.pdca_architecture import (
    TaskRecord,
    ExecutionEngine,
    EvaluationEngine,
    ImprovementAgent,
)

logger = logging.getLogger("pdca_integration")

# グローバルインスタンス
_execution = None
_evaluation = None
_improvement = None


def _get_execution() -> ExecutionEngine:
    """実行エンジンを取得"""
    global _execution
    if _execution is None:
        _execution = ExecutionEngine()
    return _execution


def _get_evaluation() -> EvaluationEngine:
    """評価エンジンを取得"""
    global _evaluation
    if _evaluation is None:
        _evaluation = EvaluationEngine(enabled=True)  # Evaluationを有効化
    return _evaluation


def _get_improvement() -> ImprovementAgent:
    """改善エージェントを取得"""
    global _improvement
    if _improvement is None:
        _improvement = ImprovementAgent(enabled=True)  # Improvementを有効化
    return _improvement


def pdca_from_multi_route(
    request: Any,
    route_result: Any,
    winner: str,
    candidates: Dict[str, Any]
) -> None:
    """
    Multi-Commander Router の結果をPDCAに記録する
    
    Parameters
    ----------
    request : ZeroTokenRequest
        リクエスト
    route_result : ZeroTokenRouteResult
        ルーティング結果
    winner : str
        勝ったCommander
    candidates : Dict[str, Any]
        候補Commanderの詳細stats
    """
    # Commanderのloggerを使用（pdca_integrationのloggerが機能しない可能性があるため）
    import sys
    commander_logger = logging.getLogger("commander")
    commander_logger.info(f"[PDCA] pdca_from_multi_route called: winner={winner}")
    
    try:
        task_id = str(uuid.uuid4())
        commander_logger.info(f"[PDCA] Task ID generated: {task_id}")
        
        # route_result は ZeroTokenRouteResult
        # route属性がない場合は、target_miniやactionから構築
        route = []
        if hasattr(route_result, 'route') and route_result.route:
            route = route_result.route if isinstance(route_result.route, list) else [route_result.route]
        elif hasattr(route_result, 'target_mini') and route_result.target_mini:
            route = [route_result.target_mini]
        elif hasattr(route_result, 'action') and route_result.action:
            # actionから推測（例: "clarify" -> ["ClarifyMini"]）
            action = route_result.action
            if action and action != "fallback_natural":
                route = [f"{action.capitalize()}Mini"]
        
        commander_logger.info(f"[PDCA] Extracted route: {route}")
        
        # winnerのpersonalityを取得
        winner_candidate = candidates.get(winner, {})
        personality = winner_candidate.get("personality", "unknown")
        
        # route_resultを辞書に変換
        if hasattr(route_result, 'dict'):
            final_response = route_result.dict()
        elif hasattr(route_result, 'model_dump'):
            final_response = route_result.model_dump()
        else:
            final_response = {"action": getattr(route_result, 'action', None)}
        
        record = TaskRecord(
            task_id=task_id,
            timestamp=datetime.utcnow(),
            commander_id=winner,
            personality=personality,
            op=getattr(request, 'op', 'unknown'),
            route=route,
            winner=winner,
            residual=getattr(route_result, 'residual_score', 0.0) or 0.0,
            final_weight=winner_candidate.get("final_weight", 0.0),
            candidates=candidates,
            final_response=final_response,
            meta={"source": "multi_zero_token"},
        )
        
        # Phase 1: 実行ログだけ確実に残す
        commander_logger.info(f"[PDCA] Creating ExecutionEngine...")
        execution = _get_execution()
        commander_logger.info(f"[PDCA] ExecutionEngine created, calling record() for task {record.task_id}")
        execution.record(record)
        commander_logger.info(f"[PDCA] execution.record() completed successfully")
        
        # Phase 2: Evaluation（評価）
        evaluation = _get_evaluation()
        if evaluation.enabled:
            commander_logger.info(f"[PDCA] Starting evaluation for task {record.task_id}")
            eval_result = evaluation.evaluate(record)
            commander_logger.info(f"[PDCA] Evaluation completed: score={eval_result.get('score', 0.0):.3f}, anomaly={eval_result.get('anomaly', False)}")
            
            # Phase 3: Improvement（改善）
            improvement = _get_improvement()
            if improvement.enabled:
                commander_logger.info(f"[PDCA] Starting improvement for task {record.task_id}")
                improvement.apply(eval_result)
                commander_logger.info(f"[PDCA] Improvement completed")
    
    except Exception as e:
        commander_logger.error(f"[PDCA] execution logging failed: {e}", exc_info=True)
        import traceback
        commander_logger.error(f"[PDCA] Full traceback: {traceback.format_exc()}")

