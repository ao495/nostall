"""
flux_integration_core.py
Flux Integration Core - 回答統合システム（進化アルゴリズム）

AnswerPoolから選ばれた2つの回答を統合し、次のMiniに渡すコンテキストを生成
"""
from __future__ import annotations

import json
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone

logger = logging.getLogger("flux_integration_core")


class FluxIntegrationCore:
    """
    Flux Integration Core
    
    AnswerPoolから選ばれた2つの回答を統合し、
    次のMiniに渡すコンテキストを生成する
    """
    
    def __init__(self):
        """初期化"""
        self.pattern_registry = None
        self.evolution_log_center = None
        
        # Pattern Registryを初期化
        try:
            from .pattern_registry import PatternRegistry
            self.pattern_registry = PatternRegistry()
        except ImportError:
            logger.warning("[FluxIntegrationCore] Pattern Registry not available")
        
        # Evolution Log Centerを初期化
        try:
            from .evolution_log_center import get_evolution_log_center
            self.evolution_log_center = get_evolution_log_center()
        except ImportError:
            logger.warning("[FluxIntegrationCore] Evolution Log Center not available")
    
    def integrate_answers(
        self,
        answer1: Dict[str, Any],
        answer2: Dict[str, Any],
        original_context: Optional[Dict[str, Any]] = None,
        task_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        2つの回答を統合して次のMini用のコンテキストを生成
        
        Parameters
        ----------
        answer1 : Dict[str, Any]
            1つ目の回答（AnswerPoolから）
        answer2 : Dict[str, Any]
            2つ目の回答（AnswerPoolから）
        original_context : Dict[str, Any], optional
            元のコンテキスト
        task_type : str, optional
            タスクタイプ
        
        Returns
        -------
        Dict[str, Any]
            統合されたコンテキスト
        """
        try:
            # 1. 回答の内容を抽出
            answer1_data = self._extract_answer_content(answer1)
            answer2_data = self._extract_answer_content(answer2)
            
            # 2. 汚染検出（誤答の連鎖を防ぐ）
            contamination_score_1 = self._detect_contamination(answer1_data)
            contamination_score_2 = self._detect_contamination(answer2_data)
            
            # 汚染が高い場合は警告
            if contamination_score_1 > 0.7 or contamination_score_2 > 0.7:
                logger.warning(
                    f"[FluxIntegrationCore] High contamination detected: "
                    f"answer1={contamination_score_1:.2f}, answer2={contamination_score_2:.2f}"
                )
            
            # 3. 重要部分を抽出
            key_points_1 = self._extract_key_points(answer1_data, contamination_score_1)
            key_points_2 = self._extract_key_points(answer2_data, contamination_score_2)
            
            # 4. パターン統合（Good Patternを活用）
            integrated_pattern = self._integrate_patterns(
                answer1_data,
                answer2_data,
                key_points_1,
                key_points_2
            )
            
            # 5. 矛盾検出と解決
            contradictions = self._detect_contradictions(key_points_1, key_points_2)
            resolved_points = self._resolve_contradictions(
                key_points_1,
                key_points_2,
                contradictions
            )
            
            # 6. 要約生成
            summary = self._generate_summary(
                key_points_1,
                key_points_2,
                resolved_points,
                integrated_pattern
            )
            
            # 7. 次Mini用のコンテキスト生成
            next_context = self._build_next_context(
                summary,
                resolved_points,
                integrated_pattern,
                original_context,
                task_type
            )
            
            # 汚染スコアを計算（最大値）
            max_contamination = max(contamination_score_1, contamination_score_2)
            
            logger.info(
                f"[FluxIntegrationCore] Integrated answers: "
                f"key_points={len(resolved_points)}, "
                f"contradictions={len(contradictions)}, "
                f"pattern={integrated_pattern.get('pattern_hash', 'unknown')}, "
                f"pollution={max_contamination:.2f}"
            )
            
            # 進化ログに記録
            if self.evolution_log_center:
                try:
                    self.evolution_log_center.log_integration(
                        answer1=answer1,
                        answer2=answer2,
                        integrated_context=next_context,
                        pollution_score=max_contamination,
                        metadata={
                            "contradictions_count": len(contradictions),
                            "key_points_count": len(resolved_points),
                            "pattern_hash": integrated_pattern.get("pattern_hash", "unknown")
                        }
                    )
                except Exception as e:
                    logger.debug(f"[FluxIntegrationCore] Failed to log integration: {e}")
            
            return next_context
            
        except Exception as e:
            logger.error(f"[FluxIntegrationCore] Integration failed: {e}")
            # フォールバック: より信頼度の高い回答を優先
            confidence_1 = answer1.get("confidence", 0.5)
            confidence_2 = answer2.get("confidence", 0.5)
            
            if confidence_1 >= confidence_2:
                return self._build_fallback_context(answer1, original_context)
            else:
                return self._build_fallback_context(answer2, original_context)
    
    def _extract_answer_content(self, answer_entry: Dict[str, Any]) -> Dict[str, Any]:
        """
        回答エントリから内容を抽出
        
        Parameters
        ----------
        answer_entry : Dict[str, Any]
            回答エントリ
        
        Returns
        -------
        Dict[str, Any]
            抽出された内容
        """
        answer = answer_entry.get("answer", {})
        data = answer.get("data", {})
        
        return {
            "text": data.get("text", ""),
            "result": data.get("result", ""),
            "steps": data.get("steps", []),
            "metadata": answer_entry.get("metadata", {}),
            "mini_id": answer_entry.get("mini_id", ""),
            "service_type": answer_entry.get("service_type", ""),
            "confidence": answer_entry.get("confidence", 0.5)
        }
    
    def _detect_contamination(self, answer_data: Dict[str, Any]) -> float:
        """
        汚染スコアを検出（誤答の連鎖を防ぐ）
        
        Parameters
        ----------
        answer_data : Dict[str, Any]
            回答データ
        
        Returns
        -------
        float
            汚染スコア（0.0-1.0、高いほど汚染が高い）
        """
        contamination_indicators = [
            "error", "failed", "abort", "timeout",
            "矛盾", "不一致", "エラー", "失敗"
        ]
        
        text = answer_data.get("text", "").lower()
        result = answer_data.get("result", "").lower()
        
        contamination_count = sum(
            1 for indicator in contamination_indicators
            if indicator in text or indicator in result
        )
        
        # 汚染スコア（0.0-1.0）
        contamination_score = min(1.0, contamination_count / len(contamination_indicators))
        
        return contamination_score
    
    def _extract_key_points(
        self,
        answer_data: Dict[str, Any],
        contamination_score: float
    ) -> List[Dict[str, Any]]:
        """
        重要部分を抽出
        
        Parameters
        ----------
        answer_data : Dict[str, Any]
            回答データ
        contamination_score : float
            汚染スコア
        
        Returns
        -------
        List[Dict[str, Any]]
            重要ポイントのリスト
        """
        key_points = []
        
        # ステップから重要ポイントを抽出
        steps = answer_data.get("steps", [])
        for i, step in enumerate(steps):
            if isinstance(step, dict):
                key_points.append({
                    "step_index": i,
                    "content": step.get("content", ""),
                    "type": step.get("type", "unknown"),
                    "confidence": step.get("confidence", 1.0 - contamination_score)
                })
            elif isinstance(step, str):
                key_points.append({
                    "step_index": i,
                    "content": step,
                    "type": "text",
                    "confidence": 1.0 - contamination_score
                })
        
        # テキストから重要ポイントを抽出（簡易版）
        text = answer_data.get("text", "")
        if text and not key_points:
            # テキストを文単位で分割
            sentences = text.split("。")
            for i, sentence in enumerate(sentences[:5]):  # 最大5文
                if sentence.strip():
                    key_points.append({
                        "step_index": i,
                        "content": sentence.strip(),
                        "type": "sentence",
                        "confidence": 1.0 - contamination_score
                    })
        
        return key_points
    
    def _integrate_patterns(
        self,
        answer1_data: Dict[str, Any],
        answer2_data: Dict[str, Any],
        key_points_1: List[Dict[str, Any]],
        key_points_2: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        パターンを統合（Good Patternを活用）
        
        Parameters
        ----------
        answer1_data : Dict[str, Any]
            回答1のデータ
        answer2_data : Dict[str, Any]
            回答2のデータ
        key_points_1 : List[Dict[str, Any]]
            回答1の重要ポイント
        key_points_2 : List[Dict[str, Any]]
            回答2の重要ポイント
        
        Returns
        -------
        Dict[str, Any]
            統合されたパターン
        """
        if not self.pattern_registry:
            return {
                "pattern_hash": "unknown",
                "step_sequence": [],
                "success_rate": 0.5
            }
        
        # ステップシーケンスを統合
        steps_1 = answer1_data.get("steps", [])
        steps_2 = answer2_data.get("steps", [])
        
        # 共通ステップを抽出
        common_steps = []
        for step1 in steps_1:
            for step2 in steps_2:
                if isinstance(step1, dict) and isinstance(step2, dict):
                    if step1.get("type") == step2.get("type"):
                        common_steps.append(step1.get("type", ""))
                elif step1 == step2:
                    common_steps.append(str(step1))
        
        # Pattern RegistryからGood Patternを検索
        good_patterns = self.pattern_registry.get_good_patterns()
        
        # マッチするパターンを探す
        best_pattern = None
        best_match_score = 0.0
        
        for pattern in good_patterns:
            pattern_steps = pattern.get("step_sequence", [])
            if not pattern_steps:
                continue
            
            # マッチスコアを計算
            match_count = sum(1 for step in common_steps if step in pattern_steps)
            match_score = match_count / max(len(common_steps), len(pattern_steps))
            
            if match_score > best_match_score:
                best_match_score = match_score
                best_pattern = pattern
        
        if best_pattern:
            return {
                "pattern_hash": best_pattern.get("pattern_hash", "unknown"),
                "step_sequence": best_pattern.get("step_sequence", []),
                "success_rate": best_pattern.get("success_rate", 0.5),
                "match_score": best_match_score
            }
        else:
            return {
                "pattern_hash": "unknown",
                "step_sequence": common_steps,
                "success_rate": 0.5,
                "match_score": 0.0
            }
    
    def _detect_contradictions(
        self,
        key_points_1: List[Dict[str, Any]],
        key_points_2: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        矛盾を検出
        
        Parameters
        ----------
        key_points_1 : List[Dict[str, Any]]
            回答1の重要ポイント
        key_points_2 : List[Dict[str, Any]]
            回答2の重要ポイント
        
        Returns
        -------
        List[Dict[str, Any]]
            矛盾のリスト
        """
        contradictions = []
        
        # 簡易的な矛盾検出（キーワードベース）
        content_1 = " ".join([p.get("content", "") for p in key_points_1])
        content_2 = " ".join([p.get("content", "") for p in key_points_2])
        
        # 否定語の検出
        negation_words = ["ない", "しない", "できない", "違う", "異なる"]
        
        for word in negation_words:
            if word in content_1 and word not in content_2:
                contradictions.append({
                    "type": "negation",
                    "location": "answer1",
                    "word": word
                })
            elif word in content_2 and word not in content_1:
                contradictions.append({
                    "type": "negation",
                    "location": "answer2",
                    "word": word
                })
        
        return contradictions
    
    def _resolve_contradictions(
        self,
        key_points_1: List[Dict[str, Any]],
        key_points_2: List[Dict[str, Any]],
        contradictions: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        矛盾を解決
        
        Parameters
        ----------
        key_points_1 : List[Dict[str, Any]]
            回答1の重要ポイント
        key_points_2 : List[Dict[str, Any]]
            回答2の重要ポイント
        contradictions : List[Dict[str, Any]]
            矛盾のリスト
        
        Returns
        -------
        List[Dict[str, Any]]
            解決された重要ポイント
        """
        resolved_points = []
        
        # 信頼度の高いポイントを優先
        all_points = key_points_1 + key_points_2
        
        # 信頼度でソート
        all_points.sort(key=lambda p: p.get("confidence", 0.0), reverse=True)
        
        # 重複を除去（内容が似ているポイントを統合）
        seen_contents = set()
        for point in all_points:
            content = point.get("content", "")
            if content and content not in seen_contents:
                seen_contents.add(content)
                resolved_points.append(point)
        
        return resolved_points[:10]  # 最大10ポイント
    
    def _generate_summary(
        self,
        key_points_1: List[Dict[str, Any]],
        key_points_2: List[Dict[str, Any]],
        resolved_points: List[Dict[str, Any]],
        integrated_pattern: Dict[str, Any]
    ) -> str:
        """
        要約を生成
        
        Parameters
        ----------
        key_points_1 : List[Dict[str, Any]]
            回答1の重要ポイント
        key_points_2 : List[Dict[str, Any]]
            回答2の重要ポイント
        resolved_points : List[Dict[str, Any]]
            解決された重要ポイント
        integrated_pattern : Dict[str, Any]
            統合されたパターン
        
        Returns
        -------
        str
            要約テキスト
        """
        summary_parts = []
        
        # 統合されたパターンから要約を生成
        pattern_steps = integrated_pattern.get("step_sequence", [])
        if pattern_steps:
            summary_parts.append(f"推奨パターン: {' → '.join(pattern_steps)}")
        
        # 解決された重要ポイントから要約を生成
        for point in resolved_points[:5]:  # 上位5ポイント
            content = point.get("content", "")
            if content:
                summary_parts.append(f"- {content}")
        
        return "\n".join(summary_parts) if summary_parts else "統合された回答"
    
    def _build_next_context(
        self,
        summary: str,
        resolved_points: List[Dict[str, Any]],
        integrated_pattern: Dict[str, Any],
        original_context: Optional[Dict[str, Any]],
        task_type: Optional[str]
    ) -> Dict[str, Any]:
        """
        次Mini用のコンテキストを構築
        
        Parameters
        ----------
        summary : str
            要約テキスト
        resolved_points : List[Dict[str, Any]]
            解決された重要ポイント
        integrated_pattern : Dict[str, Any]
            統合されたパターン
        original_context : Dict[str, Any], optional
            元のコンテキスト
        task_type : str, optional
            タスクタイプ
        
        Returns
        -------
        Dict[str, Any]
            次Mini用のコンテキスト
        """
        next_context = {
            "integrated_summary": summary,
            "key_points": resolved_points,
            "pattern": integrated_pattern,
            "integration_timestamp": datetime.now(timezone.utc).isoformat(),
            "task_type": task_type or "unknown"
        }
        
        # 元のコンテキストをマージ
        if original_context:
            next_context["original_context"] = original_context
        
        return next_context
    
    def _build_fallback_context(
        self,
        answer_entry: Dict[str, Any],
        original_context: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        フォールバックコンテキストを構築
        
        Parameters
        ----------
        answer_entry : Dict[str, Any]
            回答エントリ
        original_context : Dict[str, Any], optional
            元のコンテキスト
        
        Returns
        -------
        Dict[str, Any]
            フォールバックコンテキスト
        """
        answer_data = self._extract_answer_content(answer_entry)
        
        return {
            "integrated_summary": answer_data.get("text", ""),
            "key_points": [{"content": answer_data.get("text", ""), "confidence": answer_data.get("confidence", 0.5)}],
            "pattern": {"pattern_hash": "fallback", "step_sequence": [], "success_rate": 0.5},
            "integration_timestamp": datetime.now(timezone.utc).isoformat(),
            "task_type": "unknown",
            "fallback": True
        }

