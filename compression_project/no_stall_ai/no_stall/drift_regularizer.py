"""
drift_regularizer.py
Multi-Clarify Drift Regularizer - 意味の揺らぎを検知・数値化

LeJEPAのSigReg風の外付け版として、Clarify Miniを投影器として使い、
推論中の意味崩壊（Collapse）を検知する
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Tuple, Set, Optional, Any
from no_stall_ai.no_stall.context_injector import ContextBundle


@dataclass
class DriftProjection:
    """Clarify Miniからの投影結果"""
    mini_id: str
    projection_text: str
    intent_score: float
    constraint_score: float
    length_ratio: float
    projection_drift: float


@dataclass
class DriftReport:
    """ドリフトレポート"""
    drift_score: float  # 0.0〜1.0（1.0 = めちゃズレてる）
    projections: List[DriftProjection]
    base_intent: str
    base_constraints: List[str]


def extract_keywords(text: str) -> Set[str]:
    """
    テキストからキーワードを抽出
    
    Parameters
    ----------
    text : str
        入力テキスト
        
    Returns
    -------
    Set[str]
        キーワード集合
    """
    if not text:
        return set()
    
    # 全角/半角・大文字小文字を正規化
    normalized = text.lower()
    
    # 記号除去（日本語・英語の句読点など）
    normalized = re.sub(r'[。、，,\.!?;:：；！？\s]+', ' ', normalized)
    
    # ストップワード（最低限）
    stopwords = {
        'の', 'に', 'は', 'を', 'が', 'と', 'で', 'も', 'から', 'まで',
        'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been',
        'to', 'of', 'and', 'or', 'but', 'in', 'on', 'at', 'for', 'with'
    }
    
    # 単語分割（日本語と英語を考慮）
    # 簡易実装: スペースで分割 + 日本語の長い文字列も含める
    words = []
    for part in normalized.split():
        if len(part) > 1 and part not in stopwords:
            words.append(part)
    
    # 日本語の長い文字列も含める（2文字以上）
    japanese_chars = re.findall(r'[ぁ-んァ-ヶ一-龠々ー]+', normalized)
    for jp in japanese_chars:
        if len(jp) >= 2:
            words.append(jp)
    
    return set(words)


def compute_length_stability(length_ratio: float) -> float:
    """
    長さ比から安定度を計算
    
    Parameters
    ----------
    length_ratio : float
        長さ比（projection_text / intent_text）
        
    Returns
    -------
    float
        安定度スコア（0.0〜1.0）
    """
    # 0.5〜1.5の範囲なら高スコア、極端だと下がる
    if 0.5 <= length_ratio <= 1.5:
        return 1.0
    elif length_ratio < 0.5:
        # 短すぎる場合は線形に減点
        return max(0.0, length_ratio / 0.5)
    else:
        # 長すぎる場合も線形に減点
        return max(0.0, 1.0 - (length_ratio - 1.5) / 2.0)


def jaccard_similarity(set1: Set[str], set2: Set[str]) -> float:
    """
    Jaccard類似度を計算
    
    Parameters
    ----------
    set1 : Set[str]
        集合1
    set2 : Set[str]
        集合2
        
    Returns
    -------
    float
        Jaccard類似度（0.0〜1.0）
    """
    if not set1 and not set2:
        return 1.0
    if not set1 or not set2:
        return 0.0
    
    intersection = len(set1 & set2)
    union = len(set1 | set2)
    
    return intersection / union if union > 0 else 0.0


def compute_projection_drift(
    context_bundle: ContextBundle,
    projections: List[Tuple[str, str]]
) -> DriftReport:
    """
    Clarify Projectionからドリフトスコアを計算
    
    Parameters
    ----------
    context_bundle : ContextBundle
        元のコンテキストバンドル
    projections : List[Tuple[str, str]]
        (mini_id, projection_text) のリスト
        
    Returns
    -------
    DriftReport
        ドリフトレポート
    """
    base_intent = context_bundle.intent or ""
    base_constraints = context_bundle.constraints or []
    
    # ベースのキーワードを抽出
    intent_keywords = extract_keywords(base_intent)
    constraints_text = " ".join(base_constraints)
    constraints_keywords = extract_keywords(constraints_text)
    
    # 各projectionを評価
    drift_projections: List[DriftProjection] = []
    
    for mini_id, projection_text in projections:
        if not projection_text:
            # 空のprojectionはスキップ
            continue
        
        proj_keywords = extract_keywords(projection_text)
        
        # Intent一致度
        intent_score = jaccard_similarity(intent_keywords, proj_keywords)
        
        # Constraints一致度
        constraint_score = jaccard_similarity(constraints_keywords, proj_keywords)
        
        # 長さ比
        base_length = max(len(base_intent), 1)
        proj_length = len(projection_text)
        length_ratio = proj_length / base_length
        
        # 長さ安定度
        length_stability = compute_length_stability(length_ratio)
        
        # Projection drift計算
        # drift = 1.0 - (weighted average of scores)
        projection_drift = 1.0 - (
            0.5 * intent_score +
            0.3 * constraint_score +
            0.2 * length_stability
        )
        
        # 0.0〜1.0にクリップ
        projection_drift = max(0.0, min(1.0, projection_drift))
        
        drift_projections.append(DriftProjection(
            mini_id=mini_id,
            projection_text=projection_text,
            intent_score=intent_score,
            constraint_score=constraint_score,
            length_ratio=length_ratio,
            projection_drift=projection_drift
        ))
    
    # 全体のdrift_scoreはprojectionsの平均
    if drift_projections:
        drift_score = sum(p.projection_drift for p in drift_projections) / len(drift_projections)
    else:
        drift_score = 0.0  # projectionが無い場合は0.0
    
    return DriftReport(
        drift_score=drift_score,
        projections=drift_projections,
        base_intent=base_intent,
        base_constraints=base_constraints
    )














