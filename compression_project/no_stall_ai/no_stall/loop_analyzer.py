"""
loop_analyzer.py
Loop Analyzer - ループログの分析とパターン抽出

ループログを分析して、成功パターンを抽出し、警告を検出
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import logging

from .loop_logger import LoopLogger
from .pattern_registry import PatternRegistry

logger = logging.getLogger("loop_analyzer")


class LoopAnalyzer:
    """
    ループログの分析とパターン抽出クラス
    """
    
    def __init__(self, loop_logger: Optional[LoopLogger] = None, pattern_registry: Optional[PatternRegistry] = None):
        """
        Parameters
        ----------
        loop_logger : Optional[LoopLogger]
            Loop Logger インスタンス
        pattern_registry : Optional[PatternRegistry]
            Pattern Registry インスタンス
        """
        self.loop_logger = loop_logger or LoopLogger()
        self.pattern_registry = pattern_registry or PatternRegistry()
    
    def analyze_loops(
        self,
        limit: int = 100,
        auto_register_patterns: bool = True,
    ) -> Dict[str, Any]:
        """
        ループログを分析してパターンを抽出
        
        Parameters
        ----------
        limit : int
            分析するループ数
        auto_register_patterns : bool
            パターンを自動登録するか
        
        Returns
        -------
        Dict[str, Any]
            分析結果
        """
        loops = self.loop_logger.get_recent_loops(limit=limit)
        
        if not loops:
            return {
                "total_loops": 0,
                "patterns_found": 0,
                "warnings": [],
            }
        
        # パターンを集計
        pattern_stats = {}
        for loop in loops:
            step_sequence = loop.get("step_sequence", [])
            if not step_sequence:
                # step_sequence がない場合は steps から生成
                step_sequence = [step.get("mini", "unknown") for step in loop.get("steps", [])]
            
            if not step_sequence:
                continue
            
            pattern_key = "-".join(step_sequence)
            
            if pattern_key not in pattern_stats:
                pattern_stats[pattern_key] = {
                    "step_sequence": step_sequence,
                    "total": 0,
                    "success": 0,
                    "durations": [],
                    "confidences": [],
                }
            
            stats = pattern_stats[pattern_key]
            stats["total"] += 1
            
            if loop.get("status", loop.get("final_status")) == "done":
                stats["success"] += 1
            
            duration = loop.get("duration_ms", 0)
            if duration > 0:
                stats["durations"].append(duration)
            
            # ステップごとのconfidenceを集計
            for step in loop.get("steps", []):
                conf = step.get("confidence", 0.0)
                if conf > 0:
                    stats["confidences"].append(conf)
        
        # パターンを登録
        registered_patterns = []
        if auto_register_patterns:
            for pattern_key, stats in pattern_stats.items():
                if stats["total"] >= 2:  # 最低2回実行されたパターンのみ
                    success_rate = stats["success"] / stats["total"] if stats["total"] > 0 else 0.0
                    avg_duration = sum(stats["durations"]) / len(stats["durations"]) if stats["durations"] else 0.0
                    avg_confidence = sum(stats["confidences"]) / len(stats["confidences"]) if stats["confidences"] else 0.0
                    
                    pattern_hash = self.pattern_registry.register_pattern(
                        step_sequence=stats["step_sequence"],
                        success_rate=success_rate,
                        avg_duration_ms=avg_duration,
                        avg_confidence=avg_confidence,
                        execution_count=stats["total"],
                    )
                    registered_patterns.append(pattern_hash)
        
        return {
            "total_loops": len(loops),
            "patterns_found": len(pattern_stats),
            "registered_patterns": len(registered_patterns),
            "pattern_stats": pattern_stats,
        }
    
    def detect_warnings(
        self,
        loops: List[Dict[str, Any]],
        max_duration_ms: float = 5000.0,
        max_step_count: int = 10,
        min_confidence_threshold: float = 0.5,
    ) -> List[Dict[str, Any]]:
        """
        ループから警告を検出
        
        Parameters
        ----------
        loops : List[Dict[str, Any]]
            ループのリスト
        max_duration_ms : float
            最大実行時間（ミリ秒、超過で警告）
        max_step_count : int
            最大ステップ数（超過で警告）
        min_confidence_threshold : float
            最小Confidence閾値（下回ったら警告）
        
        Returns
        -------
        List[Dict[str, Any]]
            警告のリスト
        """
        warnings = []
        
        for loop in loops:
            loop_id = loop.get("loop_id", "unknown")
            warnings_for_loop = []
            
            # 実行時間チェック
            duration = loop.get("duration_ms", 0)
            if duration > max_duration_ms:
                warnings_for_loop.append({
                    "type": "long_duration",
                    "message": f"実行時間が長すぎます: {duration:.1f}ms (閾値: {max_duration_ms}ms)",
                    "value": duration,
                    "threshold": max_duration_ms,
                })
            
            # ステップ数チェック
            step_count = loop.get("step_count", loop.get("iterations", 0))
            if step_count > max_step_count:
                warnings_for_loop.append({
                    "type": "too_many_steps",
                    "message": f"ステップ数が多すぎます: {step_count} (閾値: {max_step_count})",
                    "value": step_count,
                    "threshold": max_step_count,
                })
            
            # Confidence チェック
            steps = loop.get("steps", [])
            low_confidence_steps = []
            for step in steps:
                conf = step.get("confidence", 1.0)
                if conf < min_confidence_threshold:
                    low_confidence_steps.append({
                        "mini": step.get("mini", "unknown"),
                        "confidence": conf,
                    })
            
            if low_confidence_steps:
                warnings_for_loop.append({
                    "type": "low_confidence",
                    "message": f"Confidence が低いステップがあります: {len(low_confidence_steps)}個",
                    "steps": low_confidence_steps,
                    "threshold": min_confidence_threshold,
                })
            
            # エラーチェック
            status = loop.get("status", loop.get("final_status", "unknown"))
            if status in ("error", "abort"):
                warnings_for_loop.append({
                    "type": "error_status",
                    "message": f"ループがエラーで終了しました: {status}",
                    "status": status,
                })
            
            if warnings_for_loop:
                warnings.append({
                    "loop_id": loop_id,
                    "warnings": warnings_for_loop,
                })
        
        return warnings




