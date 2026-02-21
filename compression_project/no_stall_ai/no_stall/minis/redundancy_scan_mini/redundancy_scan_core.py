"""
redundancy_scan_core.py
RedundancyScanMini Core - 冗長表現の候補を出すコアロジック

削らない。候補だけ出す。
"""
import re
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

logger = logging.getLogger("redundancy_scan_core")


class DropCandidate:
    """削除候補"""
    def __init__(
        self,
        span: str,
        span_text: str,
        reason: str,
        confidence: float,
        context_before: Optional[str] = None,
        context_after: Optional[str] = None
    ):
        self.span = span  # 識別子（paragraph_3など）
        self.span_text = span_text  # 実際のテキスト
        self.reason = reason  # 削除理由
        self.confidence = confidence  # 信頼度（0.0-1.0）
        self.context_before = context_before
        self.context_after = context_after
    
    def to_dict(self) -> Dict[str, Any]:
        """辞書に変換"""
        return {
            "span": self.span,
            "span_text": self.span_text,
            "reason": self.reason,
            "confidence": self.confidence,
            "context_before": self.context_before,
            "context_after": self.context_after
        }


def detect_redundant_expressions(text: str) -> List[DropCandidate]:
    """
    繰り返し表現を検出する
    
    Parameters
    ----------
    text : str
        検索対象のテキスト
    
    Returns
    -------
    List[DropCandidate]
        検出された繰り返し表現の候補
    """
    candidates = []
    
    # 段落に分割
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
    
    # 同じ内容が繰り返されている段落を検出
    seen_paragraphs = {}
    for i, para in enumerate(paragraphs):
        # 簡易的な正規化（空白と記号を除去）
        normalized = re.sub(r'[^\w]', '', para.lower())
        
        if normalized in seen_paragraphs:
            # 既に見た段落と類似している
            original_idx = seen_paragraphs[normalized]
            candidates.append(DropCandidate(
                span=f"paragraph_{i}",
                span_text=para,
                reason="repeated_paragraph",
                confidence=0.8,
                context_before=paragraphs[i-1] if i > 0 else None,
                context_after=paragraphs[i+1] if i < len(paragraphs)-1 else None
            ))
        else:
            seen_paragraphs[normalized] = i
    
    return candidates


def detect_explanatory_text(text: str) -> List[DropCandidate]:
    """
    説明調の長文を検出する
    
    Parameters
    ----------
    text : str
        検索対象のテキスト
    
    Returns
    -------
    List[DropCandidate]
        検出された説明調テキストの候補
    """
    candidates = []
    
    # 説明調のパターン
    explanatory_patterns = [
        r'つまり[、。]',
        r'すなわち[、。]',
        r'要するに[、。]',
        r'言い換えれば[、。]',
        r'例えば[、。]',
        r'つまり[、。].{50,}',  # 長い説明文
    ]
    
    sentences = re.split(r'[。\n]', text)
    
    for i, sentence in enumerate(sentences):
        sentence = sentence.strip()
        if not sentence:
            continue
        
        for pattern in explanatory_patterns:
            if re.search(pattern, sentence):
                candidates.append(DropCandidate(
                    span=f"sentence_{i}",
                    span_text=sentence,
                    reason="explanatory_text",
                    confidence=0.6,
                    context_before=sentences[i-1] if i > 0 else None,
                    context_after=sentences[i+1] if i < len(sentences)-1 else None
                ))
                break  # 1つの文に複数のパターンがマッチしても1つだけ
    
    return candidates


def detect_unused_context(text: str) -> List[DropCandidate]:
    """
    ログ的に参照されていない文脈を検出する（簡易版）
    
    実際の実装では、過去の実行ログを分析して
    実際に使われていない部分を判定する必要がある
    
    Parameters
    ----------
    text : str
        検索対象のテキスト
    
    Returns
    -------
    List[DropCandidate]
        検出された未使用文脈の候補
    """
    candidates = []
    
    # 簡易的な実装：
    # 非常に長い段落（100文字以上）で、技術的な詳細が多い場合は
    # 削除候補として扱う
    
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
    
    for i, para in enumerate(paragraphs):
        if len(para) > 100:
            # コードブロックや詳細な説明が含まれている可能性
            # 実際の実装では、過去のログと比較して判定
            candidates.append(DropCandidate(
                span=f"paragraph_{i}",
                span_text=para[:200] + "..." if len(para) > 200 else para,
                reason="potentially_unused_context",
                confidence=0.5,  # 低めの信頼度
                context_before=paragraphs[i-1] if i > 0 else None,
                context_after=paragraphs[i+1] if i < len(paragraphs)-1 else None
            ))
    
    return candidates


def scan_redundancy(text: str) -> Dict[str, Any]:
    """
    冗長表現をスキャンして候補を出す
    
    Parameters
    ----------
    text : str
        検索対象のテキスト
    
    Returns
    -------
    Dict[str, Any]
        検出結果
        {
            "drop_candidates": List[DropCandidate],
            "scan_time": str,
            "total_candidates": int
        }
    """
    all_candidates = []
    
    # 各種検出を実行
    all_candidates.extend(detect_redundant_expressions(text))
    all_candidates.extend(detect_explanatory_text(text))
    all_candidates.extend(detect_unused_context(text))
    
    # 重複を除去（同じspanが複数回出てきた場合）
    seen_spans = set()
    unique_candidates = []
    for candidate in all_candidates:
        if candidate.span not in seen_spans:
            seen_spans.add(candidate.span)
            unique_candidates.append(candidate)
    
    # 信頼度でソート
    unique_candidates.sort(key=lambda x: x.confidence, reverse=True)
    
    return {
        "drop_candidates": [c.to_dict() for c in unique_candidates],
        "scan_time": datetime.now().isoformat(),
        "total_candidates": len(unique_candidates)
    }



