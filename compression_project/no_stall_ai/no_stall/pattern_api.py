"""
pattern_api.py
Pattern Control API - パターン制御 API

外部アプリが NoStall のパターン学習を利用できるようにする
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
import logging

logger = logging.getLogger("pattern_api")

router = APIRouter(prefix="/pattern", tags=["pattern"])


class PatternResolveRequest(BaseModel):
    """パターン解決リクエスト"""
    task_type: str = Field(..., description="タスクタイプ")
    step_history: List[str] = Field(default_factory=list, description="現在のステップ履歴")
    target: Optional[str] = Field(None, description="ターゲット")


class PatternApplyRequest(BaseModel):
    """パターン適用リクエスト"""
    pattern_hash: str = Field(..., description="パターンハッシュ")
    current_step_index: int = Field(..., description="現在のステップインデックス")
    task_type: str = Field(..., description="タスクタイプ")


class PatternSuggestRequest(BaseModel):
    """パターン提案リクエスト"""
    task_type: str = Field(..., description="タスクタイプ")
    target: Optional[str] = Field(None, description="ターゲット")


class PatternTransferRequest(BaseModel):
    """パターン転移リクエスト"""
    source_task_type: str = Field(..., description="転移元タスクタイプ")
    target_task_type: str = Field(..., description="転移先タスクタイプ")
    step_history: List[str] = Field(default_factory=list, description="現在のステップ履歴")


class PatternReportRequest(BaseModel):
    """パターンレポートリクエスト"""
    pattern_hash: Optional[str] = Field(None, description="パターンハッシュ（None の場合は全パターン）")
    task_type: Optional[str] = Field(None, description="タスクタイプ（フィルタ用）")


@router.post("/resolve")
async def resolve_pattern(request: PatternResolveRequest) -> Dict[str, Any]:
    """
    最適なパターンを解決
    
    タスクタイプとステップ履歴から最適なパターンを検索
    """
    try:
        from .pattern_registry import PatternRegistry
        
        registry = PatternRegistry()
        
        # Good Pattern を検索
        good_patterns = registry.get_good_patterns()
        
        # ステップ履歴に基づいてマッチング
        best_pattern = None
        best_match_score = 0.0
        
        for pattern in good_patterns:
            pattern_sequence = pattern.get("step_sequence", [])
            if not pattern_sequence:
                continue
            
            # ステップ履歴がパターンの先頭と一致するかチェック
            if len(request.step_history) < len(pattern_sequence):
                if request.step_history == pattern_sequence[:len(request.step_history)]:
                    match_score = pattern.get("success_rate", 0.0) * pattern.get("avg_confidence", 0.0)
                    if match_score > best_match_score:
                        best_match_score = match_score
                        best_pattern = pattern
        
        if best_pattern:
            return {
                "status": "ok",
                "pattern_hash": best_pattern.get("pattern_hash"),
                "step_sequence": best_pattern.get("step_sequence", []),
                "success_rate": best_pattern.get("success_rate", 0.0),
                "avg_confidence": best_pattern.get("avg_confidence", 0.0),
                "match_score": best_match_score,
            }
        else:
            return {
                "status": "not_found",
                "message": "No matching pattern found",
            }
    except Exception as e:
        logger.error(f"[PatternAPI] Resolve failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/apply")
async def apply_pattern(request: PatternApplyRequest) -> Dict[str, Any]:
    """
    パターンを適用
    
    指定されたパターンを現在のステップに適用
    """
    try:
        from .pattern_registry import PatternRegistry
        
        registry = PatternRegistry()
        pattern = registry.find_pattern([request.pattern_hash])
        
        if not pattern:
            raise HTTPException(status_code=404, detail="Pattern not found")
        
        pattern_sequence = pattern.get("step_sequence", [])
        if request.current_step_index >= len(pattern_sequence):
            raise HTTPException(status_code=400, detail="Step index out of range")
        
        next_step = pattern_sequence[request.current_step_index]
        
        return {
            "status": "ok",
            "next_step": next_step,
            "pattern_hash": request.pattern_hash,
            "confidence": pattern.get("avg_confidence", 0.0),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[PatternAPI] Apply failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/suggest")
async def suggest_pattern(request: PatternSuggestRequest) -> Dict[str, Any]:
    """
    パターンを提案
    
    タスクタイプに基づいて最適なパターンを提案
    """
    try:
        from .pattern_registry import PatternRegistry
        
        registry = PatternRegistry()
        good_patterns = registry.get_good_patterns()
        
        # タスクタイプでフィルタ
        relevant_patterns = []
        for pattern in good_patterns:
            metadata = pattern.get("metadata", {})
            task_types = metadata.get("task_types", [])
            if request.task_type in task_types or "*" in task_types:
                relevant_patterns.append(pattern)
        
        # 成功率と信頼度でソート
        relevant_patterns.sort(
            key=lambda x: x.get("success_rate", 0.0) * x.get("avg_confidence", 0.0),
            reverse=True
        )
        
        suggestions = []
        for pattern in relevant_patterns[:5]:  # 上位5つ
            suggestions.append({
                "pattern_hash": pattern.get("pattern_hash"),
                "step_sequence": pattern.get("step_sequence", []),
                "success_rate": pattern.get("success_rate", 0.0),
                "avg_confidence": pattern.get("avg_confidence", 0.0),
                "avg_duration_ms": pattern.get("avg_duration_ms", 0.0),
            })
        
        return {
            "status": "ok",
            "suggestions": suggestions,
            "count": len(suggestions),
        }
    except Exception as e:
        logger.error(f"[PatternAPI] Suggest failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/transfer")
async def transfer_pattern(request: PatternTransferRequest) -> Dict[str, Any]:
    """
    パターンを転移
    
    転移元タスクタイプから転移先タスクタイプへパターンを転移
    """
    try:
        from .pattern_registry import PatternRegistry
        
        registry = PatternRegistry()
        
        # 転移可能なパターンを検索
        transferable = registry.find_transferable_patterns(
            target_task_type=request.target_task_type,
            current_step_history=request.step_history,
        )
        
        if not transferable:
            return {
                "status": "not_found",
                "message": "No transferable patterns found",
            }
        
        # 最適な転移パターンを選択
        best_transfer = transferable[0]
        
        return {
            "status": "ok",
            "source_pattern_hash": best_transfer.get("pattern_hash"),
            "target_task_type": request.target_task_type,
            "transfer_score": best_transfer.get("transfer_score", 0.0),
            "abstracted_sequence": best_transfer.get("abstracted_sequence", []),
        }
    except Exception as e:
        logger.error(f"[PatternAPI] Transfer failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/report")
async def report_pattern(request: PatternReportRequest) -> Dict[str, Any]:
    """
    パターンレポートを生成
    
    パターンの統計情報とライフサイクルを返す
    """
    try:
        from .pattern_registry import PatternRegistry
        from .pattern_evolution_logger import PatternEvolutionLogger
        
        registry = PatternRegistry()
        evolution_logger = PatternEvolutionLogger()
        
        if request.pattern_hash:
            # 特定のパターンのレポート
            pattern = registry.find_pattern([request.pattern_hash])
            if not pattern:
                raise HTTPException(status_code=404, detail="Pattern not found")
            
            lifecycle = evolution_logger.get_pattern_lifecycle(request.pattern_hash)
            
            return {
                "status": "ok",
                "pattern": pattern,
                "lifecycle": lifecycle,
            }
        else:
            # 全パターンのレポート
            good_patterns = registry.get_good_patterns()
            
            if request.task_type:
                # タスクタイプでフィルタ
                filtered_patterns = []
                for pattern in good_patterns:
                    metadata = pattern.get("metadata", {})
                    task_types = metadata.get("task_types", [])
                    if request.task_type in task_types or "*" in task_types:
                        filtered_patterns.append(pattern)
                patterns = filtered_patterns
            else:
                patterns = good_patterns
            
            # 統計情報を計算
            total_patterns = len(patterns)
            avg_success_rate = sum(p.get("success_rate", 0.0) for p in patterns) / total_patterns if total_patterns > 0 else 0.0
            avg_confidence = sum(p.get("avg_confidence", 0.0) for p in patterns) / total_patterns if total_patterns > 0 else 0.0
            
            return {
                "status": "ok",
                "total_patterns": total_patterns,
                "avg_success_rate": avg_success_rate,
                "avg_confidence": avg_confidence,
                "patterns": patterns[:50],  # 最大50件
            }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[PatternAPI] Report failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))




